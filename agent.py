"""Local intent classifier and validated proposal builder for fictional staffing."""
import re
import json
from urllib.request import Request, urlopen
import scheduler

MODEL = "qwen3:4b-instruct"
OLLAMA_URL = "http://127.0.0.1:11434/api/chat"
CAREFLOW_URL = "http://127.0.0.1:8765/api/state"
ACTIONS = ["coverage", "staff", "open_shifts", "assigned", "replacements", "propose_draft", "propose_callout", "propose_fill", "unsupported"]

def fetch_json(url, data=None, timeout=10):
    request = Request(url, data=json.dumps(data).encode() if data is not None else None,
                      headers={"Content-Type":"application/json"} if data is not None else {})
    with urlopen(request, timeout=timeout) as response:
        return json.load(response)

def interpret(question):
    q = question.lower().strip()
    if re.search(r"\b(generate|create|optimize|build)\b.*\b(schedule|draft)\b", q) or q in ("optimize schedule","generate draft"):
        return {"action": "propose_draft"}
    if re.search(r"\b(report|record|simulate)\b.*\b(call[- ]?out|absence|sick)\b", q):
        return {"action": "propose_callout"}
    if re.search(r"\b(fill|cover)\b.*\b(morning|evening|night)\b", q) or re.search(r"\bpropose\b.*\breplacement\b", q):
        return {"action": "propose_fill"}
    if re.search(r"\b(coverage|percent covered)\b", q):
        return {"action": "coverage"}
    if re.search(r"\b(list|show)\b.*\b(staff|employees|roster)\b", q):
        return {"action": "staff"}
    if re.search(r"\b(open|uncovered|understaffed|unfilled) shifts?\b", q):
        return {"action": "open_shifts"}
    schema = {"type": "object", "properties": {
        "action": {"type": "string", "enum": ACTIONS}
    }, "required": ["action"], "additionalProperties": False}
    response = fetch_json(OLLAMA_URL, {
        "model": MODEL, "messages": [
            {"role": "system", "content": (
                "Classify hospital demo scheduling questions and requested proposals. "
                "coverage means overall weekly coverage; staff means list employees; "
                "open_shifts means list unfilled shifts; assigned means who is assigned "
                "to a particular shift; replacements means find possible replacement "
                "employees for an open shift; propose_draft means create an optimized schedule draft; propose_callout means report an employee absence for an assigned shift; propose_fill means propose filling a particular uncovered shift; unsupported means any other request. "
                "Never approve or apply changes. Classify only. Return JSON matching the schema."
            )},
            {"role": "user", "content": question}
        ],
        "format": schema, "stream": False, "think": False,
        "options": {"temperature": 0, "num_predict": 80}
    }, timeout=90)
    intent = json.loads(response["message"]["content"])
    return intent if intent.get("action") in ACTIONS else {"action": "unsupported"}

def explicit_slot(question):
    """Only use explicitly stated day, shift, and role, not model-invented values."""
    q = question.lower()
    day_patterns = [r"mon(?:day)?",r"tue(?:s(?:day)?)?",r"wed(?:nesday)?",
                    r"thu(?:rs(?:day)?)?",r"fri(?:day)?",r"sat(?:urday)?",r"sun(?:day)?"]
    days = [i for i,p in enumerate(day_patterns) if re.search(r"\b"+p+r"\b",q)]
    shifts = [s for s in scheduler.SHIFTS if re.search(r"\b"+s.lower()+r"\b",q)]
    roles = []
    if re.search(r"\b(?:rn|registered nurse)\b",q): roles.append("RN")
    if re.search(r"\b(?:cna|certified nursing assistant)\b",q): roles.append("CNA")
    if len(days)==len(shifts)==len(roles)==1:
        return f"{days[0]}-{shifts[0]}-{roles[0]}"
    return None

def ask_agent(question, state=None, intent=None):
    if not isinstance(question,str) or not question.strip() or len(question)>500:
        raise ValueError("Enter a question of 1–500 characters.")
    if state is None:
        state=fetch_json(CAREFLOW_URL,timeout=10)
    # Treat requests to change assignments as unsupported, even when other keywords appear.
    if re.search(r"\b(approve|assign|remove|cancel|delete|publish|generate|reset|book)\b",question.lower()):
        return "I can look up information, but I cannot change schedules. Use the manager controls for changes."
    action=(intent or interpret(question)).get("action")
    staff, slots, schedule = state["staff"], state["slots"], state["schedule"]
    people={p["id"]:p for p in staff}
    label=lambda s: f"{scheduler.DAYS[s['day']]} {s['shift']} ({s['role']})"
    if action=="coverage":
        covered,total=len(schedule),len(slots)
        pct=100*covered/total if total else 0
        return f"Overall approved weekly coverage: {pct:.1f}%\nCovered shifts: {covered}/{total}\nUncovered shifts: {total-covered}"
    if action=="staff":
        return "\n".join(f"{p['name']} — {p['role']}" for p in staff)
    if action=="open_shifts":
        missing=[label(s) for s in slots if s["id"] not in schedule]
        return "\n".join(missing) if missing else "All required demo shifts are covered."
    if action in ("assigned","replacements"):
        sid=explicit_slot(question)
        if not sid:
            return "Please specify one day, shift, and role (RN or CNA)."
        slot=next((s for s in slots if s["id"]==sid),None)
        if not slot:
            return "That shift is not part of this demo schedule."
        pid=schedule.get(sid)
        if action=="assigned":
            return f"{people[pid]['name']} is assigned to {label(slot)}." if pid in people else f"{label(slot)} is uncovered."
        if pid:
            return f"{label(slot)} is already assigned. Use the manager call-out workflow first if appropriate."
        candidates=scheduler.replacements(staff,slots,schedule,sid,state.get("callouts",{}).get(sid))
        return "\n".join(f"{p['name']} — {p['hours']} projected weekly hours" for p in candidates) if candidates else "No eligible replacements found. Escalate to the manager."
    return "I can report overall coverage, list staff and open shifts, check assignments, or find eligible replacements. I cannot change schedules."

def plan_chat(question, state):
    """Return a reply and optional server-internal proposal; never mutate state."""
    if not isinstance(question,str) or not question.strip() or len(question)>500:
        raise ValueError("Enter a question of 1–500 characters.")
    q=question.lower()
    def reply(text, proposal=None):
        return {"answer":text,"proposal":proposal}
    if re.search(r"\b(approve|cancel|delete|publish|reset|book|reject)\b",q):
        return reply("Use the on-screen review buttons to approve or decline changes. Chat cannot approve or reset the schedule.")
    intent=interpret(question)
    action=intent.get("action")
    if action not in ("propose_draft","propose_callout","propose_fill"):
        return reply(ask_agent(question,state,intent))

    staff,slots,schedule=state["staff"],state["slots"],state["schedule"]
    if action=="propose_draft":
        # Only one whole-week draft; the engine does not support custom policies.
        if explicit_slot(question) or re.search(r"\b(only|except|without|ignore|override|overtime|force|must)\b",q):
            return reply("I can propose a whole-week draft using the existing demo rules, not custom constraints. Ask: Generate an optimized weekly schedule.")
        draft=scheduler.optimize(staff,slots)
        changes=sum(schedule.get(s["id"])!=draft.get(s["id"]) for s in slots)
        summary=f"Optimized weekly draft: {len(draft)}/{len(slots)} slots covered; {len(slots)-len(draft)} uncovered; {changes} assignments differ from the approved schedule."
        return reply("I prepared a draft using the demo scheduling constraints. Review it in the grid before approving the final weekly schedule.",
                     {"kind":"draft","summary":summary,"draft":draft})
    if state.get("proposed") is not None:
        return reply("An unapproved weekly draft is open. Review and approve it before requesting individual shift changes.")
    sid=explicit_slot(question)
    if not sid:
        return reply("Please specify exactly one day, shift, and role (RN or CNA).")
    slot=next((s for s in slots if s["id"]==sid),None)
    if slot is None: return reply("That shift does not exist.")
    label=f"{scheduler.DAYS[slot['day']]} {slot['shift']} ({slot['role']})"
    if action=="propose_callout":
        pid=schedule.get(sid)
        if not pid: return reply(f"{label} is already uncovered.")
        person=next(p for p in staff if p["id"]==pid)
        named=[p for p in staff if p["name"].lower() in q]
        if named and (len(named)!=1 or named[0]["id"]!=pid):
            return reply(f"{label} is assigned to {person['name']}. Please verify the requested employee.")
        summary=f"Mark {person['name']} unavailable on {scheduler.DAYS[slot['day']]}; remove their {label} assignment. Coverage would become {len(schedule)-1}/{len(slots)}."
        return reply("Please confirm this simulated call-out. It will leave one shift uncovered until an eligible replacement is approved.",
                     {"kind":"callout","summary":summary,"slot":sid,"person":pid})
    if sid in schedule:
        return reply(f"{label} is already covered. Report a call-out first if needed.")
    candidates=scheduler.replacements(staff,slots,schedule,sid,state.get("callouts",{}).get(sid))
    if not candidates:
        return reply("No eligible replacement found under the demo rules. Escalate to the manager.")
    named=[p for p in staff if p["name"].lower() in q]
    if len(named)>1: return reply("Please request one replacement at a time.")
    if named:
        chosen=next((p for p in candidates if p["id"]==named[0]["id"]),None)
        if chosen is None: return reply("The requested employee is not eligible under the demo rules.")
    else:
        chosen=candidates[0]
    summary=f"Assign {chosen['name']} to {label}. Projected weekly hours: {chosen['hours']}. Coverage would become {len(schedule)+1}/{len(slots)}."
    return reply("Here is an eligible replacement checked against qualifications, availability, rest, and weekly limits.",
                 {"kind":"fill","summary":summary,"slot":sid,"person":chosen["id"]})

if __name__=="__main__":
    print("CareFlow AI Assistant (read-only). Type exit to stop.")
    while True:
        question=input("\nYou: ")
        if question.strip().lower()=="exit": break
        try: print("\nCareFlow AI:",ask_agent(question))
        except Exception as error: print("Unable to answer:",error)
