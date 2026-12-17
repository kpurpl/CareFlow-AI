import unittest
from unittest.mock import patch
import app
import agent
import scheduler

class ChatTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.state=app.fresh()
        cls.state["schedule"]=scheduler.optimize(cls.state["staff"], cls.state["slots"])

    def test_coverage(self):
        self.assertIn("42/42",agent.ask_agent("What is our current schedule coverage?",self.state))
    def test_staff(self):
        self.assertEqual(len(agent.ask_agent("List staff",self.state).splitlines()),12)
    def test_open(self):
        self.assertIn("All required",agent.ask_agent("Any uncovered shifts?",self.state))
    @patch("agent.fetch_json",return_value={"message":{"content":'{"action":"assigned"}'}})
    def test_assignment(self,mock):
        sid="2-Morning-RN"
        name=next(p["name"] for p in self.state["staff"] if p["id"]==self.state["schedule"][sid])
        self.assertIn(name,agent.ask_agent("Who is assigned to Wednesday morning RN?",self.state))
        mock.assert_called_once()
    @patch("agent.fetch_json",return_value={"message":{"content":'{"action":"replacements"}'}})
    def test_read_only(self,mock):
        result=agent.ask_agent("Approve replacements for Wednesday morning RN",self.state)
        self.assertIn("cannot change",result)
        mock.assert_not_called()
    @patch("agent.fetch_json",return_value={"message":{"content":'{"action":"assigned"}'}})
    def test_clarification(self,mock):
        self.assertIn("specify",agent.ask_agent("Who is assigned?",self.state))

if __name__=="__main__": unittest.main()
