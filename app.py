"""Run a local demonstration server. No patient data, no external APIs."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from datetime import datetime
from threading import RLock
import json
import scheduler as sc
import copy
import secrets
import time
import agent
from urllib.error import URLError

ROOT=Path(__file__).parent
LOCK=RLock()

def fresh():
    staff,slots=sc.demo_staff(),sc.demo_slots()
    return dict(staff=staff,slots=slots,schedule={},proposed=None,callouts={},audit=[])

state=fresh()
REVISION=0
PENDING={}
PROPOSAL_TTL=300

def log(event):
    state["audit"].insert(0,dict(time=datetime.now().isoformat(timespec="seconds"),event=event))

def snapshot():
    return {**state,"coverage":len(state["schedule"]),"total":len(state["slots"])}

def action(data):
    global state, REVISION
    verb=data.get("action")
    if verb=="reset":
        state=fresh(); log("Demo reset")
    elif verb=="optimize":
        # A person who called out is unavailable for that day for the rest of this demo.
        state["proposed"]=sc.optimize(state["staff"],state["slots"])
        log("Generated draft schedule for manager review")
    elif verb=="approve_schedule":
        draft=state["proposed"]
        if draft is None: raise ValueError("No draft to approve.")
        if sc.validate(state["staff"],state["slots"],draft): raise ValueError("Draft no longer valid.")
        state["schedule"]=draft;state["proposed"]=None;log("Manager approved weekly schedule")
    elif verb=="callout":
        sid=data.get("slot")
        if sid not in state["schedule"]: raise ValueError("Select an assigned shift.")
        pid=state["schedule"].pop(sid)
        slot=next(s for s in state["slots"] if s["id"]==sid)
        p=next(p for p in state["staff"] if p["id"]==pid)
        if slot["day"] not in p["unavailable"]: p["unavailable"].append(slot["day"])
        state["callouts"][sid]=pid;state["proposed"]=None
        log(f"Call-out: {p['name']} • {sc.DAYS[slot['day']]} {slot['shift']}")
    elif verb=="replace":
        sid,pid=data.get("slot"),data.get("person")
        if sid not in [s["id"] for s in state["slots"]]: raise ValueError("Unknown shift")
        candidates=sc.replacements(state["staff"],state["slots"],state["schedule"],sid,state["callouts"].get(sid))
        if pid not in [p["id"] for p in candidates]: raise ValueError("Replacement is no longer eligible.")
        state["schedule"][sid]=pid;state["proposed"]=None
        log(f"Manager approved replacement: {next(p['name'] for p in candidates if p['id']==pid)} • {sid}")
    else: raise ValueError("Unknown action.")
    REVISION+=1
    return snapshot()

def chat(question):
    with LOCK:
        context=copy.deepcopy(state)
        rev=REVISION
    result=agent.plan_chat(question,context)
    proposal=result.pop("proposal",None)
    if proposal is not None:
        with LOCK:
            if REVISION!=rev:
                return {"answer":"Schedule changed while I was preparing the proposal. Please ask again."}
            now=time.monotonic()
            for key,item in list(PENDING.items()):
                if item["expires"]<=now or item["revision"]!=REVISION:
                    del PENDING[key]
            if len(PENDING)>=40:
                PENDING.pop(next(iter(PENDING)))
            token=secrets.token_urlsafe(18)
            PENDING[token]={"proposal":proposal,"revision":rev,"expires":now+PROPOSAL_TTL}
            result["proposal"]={"id":token,"kind":proposal["kind"],"summary":proposal["summary"]}
    return result

def decide(data):
    global REVISION
    token=data.get("id")
    decision=data.get("decision")
    if not isinstance(token,str) or decision not in ("approve","decline"):
        raise ValueError("Invalid proposal decision.")
    item=PENDING.pop(token,None)
    if item is None or item["expires"]<=time.monotonic() or item["revision"]!=REVISION:
        raise ValueError("Proposal expired, was already handled, or the schedule changed. Ask again.")
    p=item["proposal"]
    if decision=="decline":
        log("Manager declined AI proposal: "+p["kind"])
        return {"message":"Proposal declined. No staffing changes applied.","state":snapshot()}
    kind=p["kind"]
    if kind=="draft":
        if sc.validate(state["staff"],state["slots"],p["draft"]):
            raise ValueError("Draft failed validation.")
        state["proposed"]=p["draft"]
        log("AI-generated draft opened for manager review")
        REVISION+=1
        message="Draft opened. Review the schedule grid, then click Approve draft to finalize."
    elif kind=="callout":
        if state["schedule"].get(p["slot"])!=p["person"]:
            raise ValueError("Assignment changed. Ask again.")
        action({"action":"callout","slot":p["slot"]})
        log("Manager approved AI call-out proposal")
        message="Call-out recorded. The shift is now uncovered."
    elif kind=="fill":
        action({"action":"replace","slot":p["slot"],"person":p["person"]})
        log("Manager approved AI replacement proposal")
        message="Replacement approved and assigned."
    else:
        raise ValueError("Unknown proposal.")
    return {"message":message,"state":snapshot()}

class Handler(BaseHTTPRequestHandler):
    def json(self,obj,status=200):
        raw=json.dumps(obj).encode();self.send_response(status)
        self.send_header("Content-Type","application/json");self.send_header("Content-Length",str(len(raw)))
        self.send_header("Cache-Control","no-store");self.end_headers();self.wfile.write(raw)
    def do_GET(self):
        with LOCK:
            if self.path=="/api/state": return self.json(snapshot())
            if self.path.startswith("/api/replacements?"):
                from urllib.parse import urlparse,parse_qs
                sid=parse_qs(urlparse(self.path).query).get("slot",[""])[0]
                if sid not in [s["id"] for s in state["slots"]]: return self.json({"error":"Unknown shift"},400)
                return self.json(sc.replacements(state["staff"],state["slots"],state["schedule"],sid,state["callouts"].get(sid)))
            if self.path=="/":
                raw=(ROOT/"static/index.html").read_bytes();self.send_response(200)
                self.send_header("Content-Type","text/html; charset=utf-8");self.send_header("Content-Length",str(len(raw)));self.end_headers();self.wfile.write(raw)
            else: self.send_error(404)
    def do_POST(self):
        if self.path not in ("/api/action","/api/chat","/api/decision"): return self.send_error(404)
        if self.headers.get_content_type()!="application/json": return self.json({"error":"Expected JSON"},415)
        try:
            size=int(self.headers.get("Content-Length","0"))
            if not 0<size<=8192: raise ValueError("Invalid request length")
            data=json.loads(self.rfile.read(size))
            if not isinstance(data,dict): raise ValueError("Expected a JSON object")
            if self.path=="/api/chat":
                return self.json(chat(data.get("question")))
            with LOCK:
                if self.path=="/api/decision": return self.json(decide(data))
                return self.json(action(data))
        except URLError: return self.json({"error":"AI model unavailable. Check that Ollama is running and qwen3:4b-instruct is installed."},503)
        except (ValueError,KeyError,TypeError) as e: return self.json({"error":str(e)},400)
        except Exception: return self.json({"error":"Unable to complete this action."},500)

if __name__=="__main__":
    with ThreadingHTTPServer(("127.0.0.1",8765),Handler) as server:
        print("CareFlow demo: http://127.0.0.1:8765 (Ctrl+C to stop)")
        server.serve_forever()
