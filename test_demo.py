"""The demo serves every page and keeps its clicks to itself. Run on its own (it loads Curator with the
demo's settings): python -B -m unittest test_demo"""
import os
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
        for part in ("7 titles are waiting", "In your Kids library, Curator has doubts", "Keep in Kids", "Captain Marmalade", "Rated G, but from the 1980s", "Not rated", "Parent tip", "Your recent decisions", 'href="/settings"'):
            self.assertIn(part, page)
        self.assertIn("xxxx-xxxx", get("/code"))
        self.assertIn("Decide now", get("/email"))
        self.assertIn("Curator, the week to Sunday 11 January", get("/email"))      # not today: the pictures must not change daily
        self.assertIn("Curator settings", get("/settings"))
        ages = get("/ages")
        for part in ("From age 4", "From age 7", "Tiny Tractors", "your choice", "Preview: this is what Curator would label"):
            self.assertIn(part, ages)
        self.assertNotIn("Ledger of Smoke", ages)                           # a not-kids title has no age group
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
        self.assertIn("6 titles are waiting", post("/decide", key="demo-2", label="kids"))
        self.assertIn("7 titles are waiting", post("/undo", key="demo-2"))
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
