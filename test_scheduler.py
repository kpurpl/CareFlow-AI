import unittest
from collections import Counter
import scheduler as sc
import app

class SchedulerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.staff=sc.demo_staff()
        cls.slots=sc.demo_slots()
        cls.schedule=sc.optimize(cls.staff,cls.slots)

    def test_complete_and_valid(self):
        self.assertEqual(len(self.schedule),42)
        self.assertEqual(sc.validate(self.staff,self.slots,self.schedule),[])

    def test_cap(self):
        self.assertTrue(all(n<=5 for n in Counter(self.schedule.values()).values()))

    def test_role_violation(self):
        self.assertTrue(sc.validate(self.staff,self.slots,{"0-Morning-RN":"S07"}))

    def test_rest_violation(self):
        self.assertTrue(sc.conflict({"day":0,"shift":"Night"},{"day":1,"shift":"Morning"}))

    def test_no_staff(self):
        self.assertEqual(sc.optimize([],self.slots),{})

    def test_callout_and_replacement(self):
        app.state=app.fresh()
        app.state["proposed"]=dict(self.schedule)
        app.action({"action":"approve_schedule"})
        found=False
        for sid,pid in self.schedule.items():
            staff=sc.demo_staff()
            slot=next(s for s in self.slots if s["id"]==sid)
            next(p for p in staff if p["id"]==pid)["unavailable"].append(slot["day"])
            short={k:v for k,v in self.schedule.items() if k!=sid}
            options=sc.replacements(staff,self.slots,short,sid,pid)
            if options:
                app.action({"action":"callout","slot":sid})
                self.assertNotIn(sid,app.state["schedule"])
                with self.assertRaises(ValueError):
                    app.action({"action":"replace","slot":sid,"person":pid})
                app.action({"action":"replace","slot":sid,"person":options[0]["id"]})
                self.assertEqual(sc.validate(app.state["staff"],self.slots,app.state["schedule"]),[])
                self.assertEqual(len(app.state["schedule"]),42)
                found=True
                break
        self.assertTrue(found)

if __name__=="__main__": unittest.main()
