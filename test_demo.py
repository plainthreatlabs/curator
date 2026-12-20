"""The demo serves every page and keeps its clicks to itself. Run on its own (it loads Curator with the
demo's settings): python -B -m unittest test_demo"""
import os
import subprocess
import sys
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request

os.environ["DEMO_PORT"] = "18089"
os.environ["PLEX_URL"] = "http://real.example.com:32400"      # must be ignored
import demo  # noqa: E402

BASE = "http://127.0.0.1:18089"


def get(path):
    with urllib.request.urlopen(BASE + path, timeout=10) as r:
        return r.read().decode()


def post(path, **form):
    req = urllib.request.Request(BASE + path, urllib.parse.urlencode(form).encode())
    with urllib.request.urlopen(req, timeout=10) as r:
        return r.read().decode()


class Demo(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        demo.pk.start_server(demo.PORT, demo.Demo)

    def test_pages(self):
        self.assertEqual(demo.curator.NAME, "Plex")
        page = get("/")
        for part in ("7 of 508 titles are waiting", "looked at <b>508</b> titles", "it would move <b>2</b> into Kids",
                     "PG \u00b7 Animation, Adventure", "Now in Kids Movies", "Now in TV Shows", "for kids, from age 7",
                     "sorted by itself this week (", "One crash near the end", "In your Kids library, Curator has doubts", "Keep in Kids", "Captain Marmalade", "Rated G, but from the 1980s", "Not rated", "Parent tip", "Your recent decisions", 'href="/settings"'):
            self.assertIn(part, page)
        self.assertNotIn("leave-out", page)                 # Claude's few unsure titles get an answer each
        self.assertIn("xxxx-xxxx", get("/code"))
        self.assertIn("Decide now", get("/email"))
        self.assertIn("Curator, the week to Sunday 11 January", get("/email"))      # not today: the pictures must not change daily
        self.assertIn("Curator settings", get("/settings"))
        ages = get("/ages")
        for part in ("From age 4", "From age 7", "Tiny Tractors", "your choice", "Preview: this is what Curator would label",
                     "A child of 7 to 9", "age-4, age-7, age-10", "Older than the rating says (1)",
                     "Wren and the Winter Wolves", "Younger than the rating says (", "Wait until age labels are live"):
            self.assertIn(part, ages)
        self.assertNotIn("Ledger of Smoke", ages)                           # a not-kids title has no age group
        tips = get("/tips")
        for part in ("Parent tips", "The storm at sea about an hour in", "a fox chasing the friends",
                     "The lion roars right at the screen", "your tip", "Remove my tip", "at the top of its title's summary"):
            self.assertIn(part, tips)
        self.assertNotIn("Harbour Street", tips)                            # not for kids: no tip
        self.assertIn("No tip", get("/tips?q=tiny"))                       # a gentle one, found to write a tip for
        mail = get("/email")
        for part in ("New in Kids this week", "Moss and Acorn (2021)", "Parent tip: Gentle woodland stories"):
            self.assertIn(part, mail)
        self.assertNotIn("Ledger of Smoke", mail)                           # moved out, not in
        tools = get("/tools")
        for part in ("Run now", "Going live", "2026-01-11 02:15:00 run start", "Jan 1"):     # a made-up night, not today
            self.assertIn(part, tools)
        for step, part in (("server", "plex.example.com"), ("libraries", "Kids Movies"), ("arr", "radarr.example.com"),
                           ("folders", "/media/Movies/_Kids"), ("claude", "Who decides"), ("options", "Europe/London"),
                           ("advanced", "Wrong matches"), ("review", "Save")):
            page = get(f"/setup?step={step}")
            self.assertIn(part, page, step)
            self.assertIn('action="/setup/', page, step)
        self.assertNotIn("real.example.com", get("/setup?step=server"))

    def test_clicks_stay_in_the_demo(self):
        self.assertIn("6 of 508 titles are waiting", post("/decide", key="demo-2", label="kids"))
        self.assertIn("7 of 508 titles are waiting", post("/undo", key="demo-2"))
        found = get("/find")                                                # your labels, and a search
        for part in ("Pip and the Paper Boat", "The Quiet Orchard", "Your label: for kids", "Clear my label"):
            self.assertIn(part, found)
        self.assertIn("Balloon Day", get("/find?q=balloon"))
        self.assertIn("Labelled titles", post("/decide", key="demo-sure-8", label="not-kids", **{"from": "find", "q": "balloon"}))
        page = post("/age", key="demo-sure-4", group="7")                   # Tiny Tractors, moved up a group
        self.assertIn("3 in age-4, 4 in age-7", page)
        self.assertIn("4 in age-4, 3 in age-7", post("/age", key="demo-sure-4", group=""))
        self.assertIn("demo: nothing was labelled", "\n".join(demo.curator.LOG_LINES))
        page = post("/setup/libraries", MOVIES_LIBRARY="Movies", KIDS_MOVIES_LIBRARY="Movies", TV_LIBRARY="TV Shows",
                    KIDS_TV_LIBRARY="Kids TV")
        self.assertIn("different library", page)
        post("/tools/run", do="run")                                        # a button answers and contacts nothing
        for _ in range(40):
            if demo.curator._job["ended"]:
                break
            time.sleep(0.05)
        self.assertIn("demo: a run would start here", get("/tools"))
        self.assertIn("comes back in a few seconds", post("/tools/restart"))
        self.assertFalse(demo.curator._run_lock.locked())
        self.assertIn("Step 6", post("/setup/claude", judge="rules", middle="kids"))     # on to Options

    def test_your_rules_page_saves_and_tries_inside_the_demo(self):
        page = get("/rules")
        for part in ("Saved on this page.", "judge a G or PG from before 1985", "The children: ages 4 and 7.",
                     "Older films</button>", "Try them on one title", "were judged before your rules last changed",
                     "Changed by your new rules (1)", "The Hollow at Bramble Hill", "Before: for kids.",
                     "A kids rating, but not for your kids (2)", "The Scarecrow&#x27;s Lantern",
                     "No kids rating, but fine for your kids (2)", "Mabel&#x27;s Travelling Zoo"):
            self.assertIn(part, page)
        self.assertIn("Saved. Titles judged", post("/rules", rules="Only films about boats."))
        self.assertIn(">Only films about boats.</textarea>", get("/rules"))
        with open(os.path.join(demo.DATA, "policy.txt"), encoding="utf-8") as f:      # in the temporary folder only
            self.assertEqual(f.read(), "Only films about boats.\n")
        post("/rules/try", title="marble")
        for _ in range(40):
            if demo.curator._job["ended"] and demo.curator._tried["at"]:
                break
            time.sleep(0.05)
        page = get("/rules")
        self.assertIn("The Great Marble Race (2023)", page)
        self.assertIn("The demo asks no model", page)
        self.assertIn("demo: The Great Marble Race would be judged again here", "\n".join(demo.curator.LOG_LINES))
        self.assertIn("Judging again:", post("/rules/again"))
        self.assertIn("were judged before your rules last changed", post("/rules/again", stop="1"))

    def test_updates_page_shows_a_made_up_version_and_asks_nobody(self):
        self.assertNotIn("is available", get("/"))        # the banner starts dismissed, so the pictures stay plain
        page = get("/updates")
        self.assertIn(f"Version {demo.NEXT} is available", page)
        self.assertIn("An example fix.", page)
        demo.curator.UPDATES.state["tried"] = 0
        self.assertIn(f"Version {demo.NEXT} is available", post("/updates/check"))     # from the demo's own list
        self.assertEqual(demo.curator.UPDATES.state.get("error"), "")
        self.assertFalse(os.path.exists(os.path.join(demo.DATA, "update.json")))


if __name__ == "__main__":
    unittest.main()


class SimpleRulesDemo(unittest.TestCase):
    """JUDGE=rules shows the free Simple rules, where more titles wait. The demo loads Curator with its own
    settings, so this one runs beside the first, on its own port."""
    PORT = 18088

    @classmethod
    def setUpClass(cls):
        env = dict(os.environ, DEMO_PORT=str(cls.PORT), JUDGE="rules")
        cls.proc = subprocess.Popen([sys.executable, "-B", "demo.py"], env=env, cwd=os.path.dirname(os.path.abspath(__file__)),
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(100):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{cls.PORT}/health", timeout=2).close()
                return
            except (urllib.error.URLError, OSError):
                time.sleep(0.1)
        cls.tearDownClass()
        raise AssertionError("the Simple rules demo didn't start")

    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate()
        cls.proc.wait(timeout=10)

    def ask(self, path="/", **form):
        req = urllib.request.Request(f"http://127.0.0.1:{self.PORT}{path}", urllib.parse.urlencode(form).encode() if form else None)
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.read().decode()

    def test_one_button_for_the_long_list(self):
        page = self.ask()
        for part in ("10 of 508 titles are waiting", "The rules weren", "Until you choose: not for kids",
                     "yours to decide", "Leave all 8 out of Kids"):
            self.assertIn(part, page)
        self.assertIn("Yes, leave 8 out of Kids", self.ask("/leave-out", n="8"))
        page = self.ask("/leave-out", n="8", sure="1")
        for part in ("2 of 508 titles are waiting", "You left 8 titles out of Kids in one go", "Keep in Kids"):
            self.assertIn(part, page)
        self.assertIn("10 of 508 titles are waiting", self.ask("/leave-out", again="1"))
