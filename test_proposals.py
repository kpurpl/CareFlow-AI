import unittest
from unittest.mock import patch
import copy
import app
import scheduler as sc

class ProposalTests(unittest.TestCase):
    def setUp(self):
        app.state=app.fresh()
        app.REVISION=0
        app.PENDING.clear()

    def approved(self):
        app.action({"action":"optimize"})
        app.action({"action":"approve_schedule"})

    def propose(self,question):
        result=app.chat(question)
        self.assertIn("proposal",result,result)
        return result["proposal"]

    def decide(self,p,decision="approve"):
        return app.decide({"id":p["id"],"decision":decision})

    def find_replaceable(self):
        for sid,pid in app.state["schedule"].items():
            context=copy.deepcopy(app.state)
            slot=next(s for s in context["slots"] if s["id"]==sid)
            context["schedule"].pop(sid)
            next(p for p in context["staff"] if p["id"]==pid)["unavailable"].append(slot["day"])
            if sc.replacements(context["staff"],context["slots"],context["schedule"],sid,pid):
                return sid, f"{sc.DAYS[slot['day']]} {slot['shift']} {slot['role']}"
        self.fail("Demo has no replaceable slot.")

    def test_optimized_draft_two_stage(self):
        p=self.propose("Generate an optimized weekly schedule")
        self.assertEqual(app.state["schedule"],{})
        self.assertIsNone(app.state["proposed"])
        self.decide(p)
        self.assertEqual(len(app.state["proposed"]),42)
        self.assertEqual(app.state["schedule"],{})
        app.action({"action":"approve_schedule"})
        self.assertEqual(len(app.state["schedule"]),42)
        self.assertEqual(sc.validate(app.state["staff"],app.state["slots"],app.state["schedule"]),[])

    def test_callout_fill(self):
        self.approved()
        sid,label=self.find_replaceable()
        p=self.propose("Report call-out for "+label)
        self.assertIn(sid,app.state["schedule"])
        self.decide(p)
        self.assertNotIn(sid,app.state["schedule"])
        p=self.propose("Fill "+label)
        self.assertNotIn(sid,app.state["schedule"])
        self.decide(p)
        self.assertIn(sid,app.state["schedule"])
        self.assertEqual(len(app.state["schedule"]),42)
        self.assertEqual(sc.validate(app.state["staff"],app.state["slots"],app.state["schedule"]),[])

    def test_decline_and_replay(self):
        p=self.propose("Generate an optimized weekly schedule")
        self.decide(p,"decline")
        self.assertIsNone(app.state["proposed"])
        with self.assertRaises(ValueError): self.decide(p)

    def test_stale_after_manual_action(self):
        p=self.propose("Generate an optimized weekly schedule")
        app.action({"action":"reset"})
        with self.assertRaises(ValueError): self.decide(p)
        self.assertIsNone(app.state["proposed"])

    def test_chat_cannot_approve(self):
        self.assertNotIn("proposal",app.chat("Approve the draft"))
        self.assertIsNone(app.state["proposed"])

    def test_bad_slot_rejected(self):
        self.assertNotIn("proposal",app.chat("Report call-out for Wednesday"))
    def test_no_replacement_for_covered(self):
        self.approved()
        self.assertNotIn("proposal",app.chat("Fill Wednesday Morning RN"))

    def test_expired(self):
        p=self.propose("Generate an optimized weekly schedule")
        app.PENDING[p["id"]]["expires"]=0
        with self.assertRaises(ValueError): self.decide(p)

    @patch("agent.fetch_json",return_value={"message":{"content":'{"action":"propose_draft"}'}})
    def test_model_routed_request(self,mock):
        p=self.propose("Could you prepare a fresh rota for this week?")
        mock.assert_called_once()
        self.assertEqual(p["kind"],"draft")
        self.assertIsNone(app.state["proposed"])

if __name__=="__main__": unittest.main()
