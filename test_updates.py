"""Tests for the update check (updates.py). Nothing here reaches GitHub: each test hands in its own answer.
Run: python -B -m unittest test_updates"""
import http.client
import json
import os
import tempfile
import threading
import time
import unittest
import urllib.error

import updates


def release(version, body="Notes.", **extra):
    return {"tag_name": f"v{version}", "body": body, "published_at": "2026-02-01T09:00:00Z", "draft": False,
            "prerelease": False, "html_url": f"https://github.com/plainthreatlabs/app/releases/tag/v{version}", **extra}


ANSWER = [release("1.3.0", "**Changed**\n- New thing."), release("1.2.1"), release("1.2.0"), release("1.1.0")]


class Base(unittest.TestCase):
    def make(self, answer=ANSWER, env=None, data_dir=None, version="1.2.0"):
        self.lines = []
        self.dir = tempfile.mkdtemp() if data_dir is None else data_dir
        u = updates.Updates("App", "plainthreatlabs/app", version, self.dir, self.lines.append, env=env or {})
        self.calls = 0

        def fetch():
            self.calls += 1
            if isinstance(answer, Exception):
                raise answer
            return answer
        u.fetch = fetch
        return u


class Versions(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(updates.parse("1.2.3"), (1, 2, 3))
        self.assertEqual(updates.parse("v10.0.1"), (10, 0, 1))
        for bad in ("1.2", "1.2.3-rc1", "latest", "", None, "v1.2.3.4"):
            self.assertIsNone(updates.parse(bad), bad)

    def test_ago_needs_no_time_zone(self):
        now = 1_000_000
        self.assertEqual(updates.ago(now - 10, now), "just now")
        self.assertEqual(updates.ago(now - 600, now), "10 minutes ago")
        self.assertEqual(updates.ago(now - 5 * 3600, now), "5 hours ago")
        self.assertEqual(updates.ago(now - 3 * 86400, now), "3 days ago")
        self.assertEqual(updates.ago(None, now), "")


class Notes(unittest.TestCase):
    def test_markdown_of_a_changelog_section(self):
        html = updates.notes_html("One line.\n\n**Changed**\n- A `code` item that\n  carries on.\n- Two.\n\n## Head")
        self.assertIn("<p>One line.</p>", html)
        self.assertIn("<p><b>Changed</b></p>", html)
        self.assertIn("<ul><li>A <code>code</code> item that carries on.</li><li>Two.</li></ul>", html)
        self.assertIn("<h3>Head</h3>", html)

    def test_everything_is_escaped(self):
        html = updates.notes_html('<script>alert(1)</script>\n- <img src=x onerror=alert(1)>\n- "quoted"')
        self.assertNotIn("<script", html)
        self.assertNotIn("<img", html)
        self.assertIn("&lt;script&gt;", html)

    def test_only_https_links_become_links(self):
        html = updates.notes_html("[ok](https://example.com/a) [bad](javascript:alert(1)) [http](http://x.example)")
        self.assertIn('<a href="https://example.com/a" target="_blank" rel="noopener noreferrer">ok</a>', html)
        self.assertNotIn('href="javascript', html)
        self.assertNotIn('href="http://', html)

    def test_a_quote_cant_leave_the_link(self):
        html = updates.notes_html('[x](https://example.com/"onmouseover="alert(1))')
        self.assertNotIn('"onmouseover', html)


class Reading(Base):
    def test_only_published_releases_with_a_version(self):
        u = self.make([release("2.0.0", draft=True), release("1.9.0", prerelease=True), {"tag_name": "nightly"},
                       "junk", release("1.3.0"), release("1.2.0")])
        self.assertEqual(u.check(), "")
        self.assertEqual([r["version"] for r in u.releases()], ["1.3.0", "1.2.0"])

    def test_a_link_elsewhere_is_replaced_by_the_release_page(self):
        u = self.make([release("1.3.0", html_url="https://evil.example/x")])
        u.check()
        self.assertEqual(u.releases()[0]["url"], "https://github.com/plainthreatlabs/app/releases/tag/v1.3.0")

    def test_notes_are_capped(self):
        u = self.make([release("1.3.0", "x" * (updates.NOTES_MAX + 500))])
        u.check()
        self.assertEqual(len(u.releases()[0]["notes"]), updates.NOTES_MAX)

    def test_newer_is_only_what_is_newer_than_this_version(self):
        u = self.make()
        u.check()
        self.assertEqual([r["version"] for r in u.newer()], ["1.3.0", "1.2.1"])
        self.assertEqual(self.make(version="1.3.0").newer(), [])


class Checking(Base):
    def test_the_answer_is_kept_and_survives_a_restart(self):
        u = self.make()
        self.assertEqual(u.check(), "")
        with open(os.path.join(self.dir, updates.STATE_FILE), encoding="utf-8") as f:
            self.assertEqual(json.load(f)["releases"][0]["version"], "1.3.0")
        again = updates.Updates("App", "plainthreatlabs/app", "1.2.0", self.dir, print, env={})
        self.assertEqual(again.newer()[0]["version"], "1.3.0")
        self.assertFalse(again.due())       # checked a moment ago: the next look is a day away

    def test_a_new_version_is_logged_once(self):
        u = self.make()
        u.check()
        u.check()
        self.assertEqual(sum("1.3.0 is available" in line for line in self.lines), 1)

    def test_failures_say_what_to_do_and_retry_sooner(self):
        cases = ((urllib.error.URLError("no route"), "Couldn't reach GitHub"),
                 (urllib.error.HTTPError("u", 403, "rate", {}, None), "too many requests"),
                 (urllib.error.HTTPError("u", 500, "boom", {}, None), "HTTP 500"),
                 (ValueError("bad json"), "couldn't be read"),
                 (http.client.IncompleteRead(b"[{"), "couldn't be read"),
                 (http.client.BadStatusLine("junk"), "couldn't be read"),
                 (TimeoutError("slow"), "Couldn't reach GitHub"))
        for error, words in cases:
            u = self.make(error)
            before = time.time()
            self.assertIn(words, u.check())
            self.assertIn(words, u.state["error"])
            self.assertTrue(before + updates.RETRY - 5 <= u.state["next"] <= time.time() + updates.RETRY)
            self.assertIn(words, self.lines[-1])
            self.assertIn(updates.pk.esc(words), u.page())
            self.assertIn("Couldn't check yet", u.page())

    def test_a_failed_check_keeps_what_was_known(self):
        u = self.make()
        u.check()
        u.fetch = lambda: (_ for _ in ()).throw(urllib.error.URLError("down"))
        u.check()
        self.assertEqual(u.newer()[0]["version"], "1.3.0")

    def test_not_a_list_is_an_error(self):
        self.assertIn("couldn't be read", self.make({"message": "Not Found"}).check())

    def test_check_now_asks_at_most_once_in_a_short_while(self):
        u = self.make()
        u.check_now()
        u.check_now()
        self.assertEqual(self.calls, 1)
        u.state["tried"] = time.time() - updates.CHECK_NOW_GAP - 1
        u.check_now()
        self.assertEqual(self.calls, 2)

    def test_the_loop_checks_when_due_and_not_when_off(self):
        u = self.make()
        u._loop(sleep=lambda s: None, forever=False)
        self.assertEqual(self.calls, 1)
        u._loop(sleep=lambda s: None, forever=False)      # not due again for a day
        self.assertEqual(self.calls, 1)
        off = self.make(env={"UPDATE_CHECK": "off"})
        off._loop(sleep=lambda s: None, forever=False)
        self.assertEqual(self.calls, 0)

    def test_the_loop_survives_an_odd_failure(self):
        u = self.make(RuntimeError("odd"))
        u._loop(sleep=lambda s: None, forever=False)
        self.assertIn("update check failed: RuntimeError: odd", self.lines[-1])
        u.state["next"] = "soon"            # an odd value in the state stops one look, not the loop
        u._loop(sleep=lambda s: None, forever=False)
        self.assertIn("update check failed", self.lines[-1])

    def test_a_second_check_while_one_runs_neither_asks_nor_waits(self):
        u = self.make()
        asked, go = threading.Event(), threading.Event()

        def slow():
            self.calls += 1
            asked.set()
            go.wait(5)
            return ANSWER
        u.fetch = slow
        first = threading.Thread(target=u.check)
        first.start()
        self.assertTrue(asked.wait(5))
        started = time.time()
        u.check_now()                       # a second click while GitHub is slow: the last answer stands
        u.check()                           # the loop's look at the same moment
        u.set_auto(False)                   # the other buttons don't wait for GitHub
        self.assertLess(time.time() - started, 1)
        go.set()
        first.join(5)
        self.assertEqual(self.calls, 1)
        self.assertEqual(u.newer()[0]["version"], "1.3.0")
        self.assertFalse(u.auto())


class StateFile(Base):
    def write(self, state):
        self.dir = tempfile.mkdtemp()
        with open(os.path.join(self.dir, updates.STATE_FILE), "w", encoding="utf-8") as f:
            json.dump(state, f)
        u = updates.Updates("App", "plainthreatlabs/app", "1.2.0", self.dir, print, env={})
        u.fetch = lambda: ANSWER
        return u

    def test_wrong_types_are_dropped_and_every_page_still_works(self):
        u = self.write({"releases": 5, "dismissed": 3, "dismissed_at": "x", "next": "soon", "checked": "y",
                        "tried": [1], "error": {"a": 1}, "told": [], "auto": "no"})
        self.assertEqual(u.banner(), "")
        self.assertIn("Not checked yet", u.page())
        self.assertTrue(u.due() and u.auto())
        self.assertEqual(u.check(), "")

    def test_a_release_missing_its_parts_or_linking_elsewhere_is_dropped(self):
        good = {"version": "1.3.0", "date": "2026-02-01", "notes": "N.",
                "url": "https://github.com/plainthreatlabs/app/releases/tag/v1.3.0"}
        u = self.write({"releases": [{"version": "1.5.0"}, dict(good, version="1.4.0", url="https://evil.example/x"),
                                     dict(good, version="1.4.1", notes=None), good, "junk"],
                        "dismissed": "1.3.0", "dismissed_at": 1})
        self.assertEqual([r["version"] for r in u.newer()], ["1.3.0"])
        self.assertIn("1.3.0 is available", u.banner())
        self.assertIn("Version 1.3.0", u.page())
        self.assertNotIn("evil.example", u.page())

    def test_a_list_or_broken_file_is_an_empty_state(self):
        for content in ("[1, 2]", "{broken", ""):
            self.dir = tempfile.mkdtemp()
            with open(os.path.join(self.dir, updates.STATE_FILE), "w", encoding="utf-8") as f:
                f.write(content)
            u = updates.Updates("App", "plainthreatlabs/app", "1.2.0", self.dir, print, env={})
            self.assertEqual((u.state, u.banner()), ({}, ""))


class Switch(Base):
    def test_on_by_default_and_the_page_switches_it(self):
        u = self.make()
        self.assertTrue(u.auto())
        self.assertIn("Stop checking by itself", u.page())
        self.assertEqual(u.post("/updates/auto", {"auto": "off"}.get), "/updates")
        self.assertFalse(u.auto())
        self.assertFalse(u.due())
        self.assertIn("Check once a day by itself", u.page())
        u.post("/updates/auto", {"auto": "on"}.get)
        self.assertTrue(u.due())

    def test_the_environment_wins_and_hides_the_switch(self):
        u = self.make(env={"UPDATE_CHECK": "off"})
        u.set_auto(True)
        self.assertFalse(u.auto())
        page = u.page()
        self.assertNotIn('action="/updates/auto"', page)
        self.assertIn("UPDATE_CHECK=off", page)
        on = self.make(env={"UPDATE_CHECK": "on"})
        on.state["auto"] = False
        self.assertTrue(on.auto())

    def test_an_unknown_value_is_ignored_and_said(self):
        u = self.make(env={"UPDATE_CHECK": "sometimes"})
        self.assertEqual(u.fixed(), "")
        self.assertIn("isn't on or off", self.lines[0])

    def test_without_a_data_folder_it_works_until_a_restart(self):
        u = self.make(data_dir=os.path.join(tempfile.mkdtemp(), "missing"))
        self.assertEqual(u.check(), "")
        u.set_auto(False)
        self.assertFalse(u.auto())
        self.assertIn("no data folder", u.page())
        quiet = self.make(data_dir="")
        self.assertEqual(quiet.check(), "")


class Banner(Base):
    def test_no_banner_when_up_to_date_or_unknown(self):
        self.assertEqual(self.make().banner(), "")
        u = self.make(version="1.3.0")
        u.check()
        self.assertEqual(u.banner(), "")

    def test_banner_names_the_version_and_links_the_page(self):
        u = self.make()
        u.check()
        b = u.banner("/settings")
        self.assertIn("App 1.3.0 is available", b)
        self.assertIn('href="/updates"', b)
        self.assertIn('action="/updates/dismiss"', b)
        self.assertIn('name="back" value="/settings"', b)

    def test_dismiss_hides_it_for_a_while_and_a_newer_version_brings_it_back(self):
        u = self.make()
        u.check()
        self.assertEqual(u.post("/updates/dismiss", {"back": "/settings"}.get), "/settings")
        self.assertEqual(u.banner(), "")
        u.state["dismissed_at"] = time.time() - updates.SNOOZE - 1
        self.assertIn("1.3.0", u.banner())
        u.dismiss()
        u.fetch = lambda: [release("1.4.0")] + ANSWER
        u.check()
        self.assertIn("1.4.0", u.banner())

    def test_dismiss_only_goes_back_to_this_site(self):
        for bad in ("//evil.example", "https://evil.example", "/x?a=b", "javascript:alert(1)", "", "/a b"):
            self.assertEqual(updates.safe_back(bad), "/", bad)
        self.assertEqual(updates.safe_back("/settings"), "/settings")

    def test_other_paths_are_not_ours(self):
        self.assertIsNone(self.make().post("/save", {}.get))


class Page(Base):
    def test_not_checked_yet(self):
        page = self.make().page()
        self.assertIn("Not checked yet", page)
        self.assertIn('action="/updates/check"', page)
        self.assertNotIn("How to update", page)

    def test_newest(self):
        u = self.make(version="1.3.0")
        u.check()
        self.assertIn("This is the newest version", u.page())
        self.assertNotIn("What's new", u.page())

    def test_newer_versions_with_notes_and_the_steps(self):
        u = self.make()
        u.check()
        page = u.page()
        self.assertIn("Version 1.3.0 is available", page)
        self.assertIn("<b>Changed</b>", page)
        self.assertIn("Version 1.2.1", page)
        self.assertNotIn("Version 1.1.0", page)          # older than this one
        self.assertIn("docker compose pull", page)
        self.assertIn("Check for Updates", page)
        self.assertIn("ghcr.io/plainthreatlabs/app:latest", page)
        self.assertIn("change it to <code>1.3.0</code>", page)
        self.assertIn("docs/install-unraid.md#updating", page)
        self.assertIn("Nothing about your setup or library is sent", page)


if __name__ == "__main__":
    unittest.main()
