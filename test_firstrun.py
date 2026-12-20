"""Tests for the setup page, with the connection checks faked (no server needed). Run them like test_curator:

    python -B -m unittest -v test_firstrun
"""

import itertools
import json
import os
import re
import ssl
import stat
import tempfile
import threading
import unittest
import urllib.error

import firstrun as fr


# The real ones: Steps.setUp puts stand-ins in their place.
CHECK_FOLDER, PLEX_PIN, PLEX_TOKEN = fr.check_folder, fr.plex_pin, fr.plex_token

# The email settings, which are set outside the setup page; with all four, the weekly email can be sent.
MAIL = {"SMTP_HOST": "smtp.example.com", "SMTP_USER": "u", "SMTP_PASS": "p", "REPORT_TO": "parent@example.com"}


def http_error(code):
    return urllib.error.HTTPError("http://x", code, "", {}, None)


class Saved(unittest.TestCase):
    def test_round_trip_is_private_and_drops_empty_answers(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(fr.saved(d), {})
            fr.write(d, {"PLEX_URL": "http://plex.example.com:32400", "PLEX_TOKEN": "t"})
            self.assertEqual(fr.saved(d), {"PLEX_URL": "http://plex.example.com:32400", "PLEX_TOKEN": "t"})
            self.assertEqual(stat.S_IMODE(os.stat(os.path.join(d, fr.FILE)).st_mode), 0o600)
            self.assertTrue(fr.writable(d))

    def test_a_broken_file_is_no_settings(self):
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, fr.FILE), "w") as f:
                f.write("[1, 2")
            self.assertEqual(fr.saved(d), {})
            with open(os.path.join(d, fr.FILE), "w") as f:
                json.dump(["PLEX_URL"], f)
            self.assertEqual(fr.saved(d), {})


class Brand(unittest.TestCase):
    def test_the_logo_is_on_every_page(self):
        import xml.dom.minidom
        self.assertEqual(xml.dom.minidom.parseString(fr.LOGO).documentElement.tagName, "svg")
        for page in (fr.code_page(), fr.code_page(True), fr.done_page(), fr.done_page(True)):
            self.assertIn("h1::before", page)
            self.assertIn("data:image/svg+xml,%3Csvg", page)

    def test_the_done_page_names_preview_jsonl_only_when_something_would_be_sent(self):
        self.assertIn("would be sent to Claude", fr.done_page(judge="claude"))
        self.assertIn("would be sent to the model", fr.done_page(judge="llm"))
        self.assertNotIn("preview.jsonl", fr.done_page(judge="rules"))     # the rules send nothing, write no file


class Checks(unittest.TestCase):
    def test_addresses(self):
        self.assertEqual(fr.clean_url(" plex.example.com:32400/ ", "x"), "http://plex.example.com:32400")
        self.assertEqual(fr.clean_url("https://emby.example.com", "x"), "https://emby.example.com")
        for bad in ("", "ftp://x", "http://"):
            with self.assertRaises(fr.Problem):
                fr.clean_url(bad, "http://plex.example.com:32400")

    def test_reasons_say_what_to_change(self):
        self.assertIn("refused the key", fr.explain(http_error(401), "Plex", "http://p"))
        self.assertIn("doesn't look like", fr.explain(http_error(404), "Plex", "http://p"))
        self.assertIn("localhost", fr.explain(urllib.error.URLError("refused"), "Plex", "http://p"))
        self.assertIn("localhost", fr.explain(TimeoutError(), "Plex", "http://p"))
        self.assertIn("not the way", fr.explain(ValueError("not json"), "Plex", "http://p"))
        self.assertIn("&lt;b&gt;", fr.explain(ValueError(), "Plex", "http://<b>"))      # typed text is escaped

    def test_the_model_check(self):
        real = fr.fetch
        self.addCleanup(lambda: setattr(fr, "fetch", real))
        gemini, own = fr.SERVICES["gemini"][1], "http://ollama.example.com:11434/v1"
        asked = []
        fr.fetch = lambda url, headers, timeout=10: asked.append((url, headers)) or {"data": [{"id": "models/small"}, {"id": "big"}]}
        fr.check_llm(gemini, "small", "k")                    # listed as models/small, asked for as small
        fr.check_llm(own, "big")
        self.assertEqual(asked, [(gemini + "/models", {"Authorization": "Bearer k"}), (own + "/models", {})])
        with self.assertRaises(fr.Problem) as c:
            fr.check_llm(own, "<b>none", "k")
        self.assertIn("&lt;b&gt;none", str(c.exception))
        # OpenRouter lists its models for anyone, so the key is asked about as well
        router = fr.SERVICES["openrouter"][1]
        del asked[:]
        fr.check_llm(router, "big", "k")
        self.assertEqual([a[0] for a in asked], [router + "/models", router + "/key"])

        def refuse(code):
            def fetch(url, headers, timeout=10):
                raise http_error(code)
            return fetch
        # the Ollama tip is for an address of your own; Gemini answers a wrong key with 400
        for url, code, wrong_key, about_ollama in ((gemini, 401, True, False), (own, 401, True, True),
                                                   (gemini, 400, True, False), (own, 400, False, True)):
            fr.fetch = refuse(code)
            with self.assertRaises(fr.Problem) as c:
                fr.check_llm(url, "small", "k")
            self.assertEqual("refused the key" in str(c.exception), wrong_key, (url, code))
            self.assertEqual("Ollama" in str(c.exception), about_ollama)

    def test_calls_say_who_is_calling(self):
        """Groq turns away a client that only gives the Python library's name."""
        seen = []
        real = fr.urllib.request.urlopen
        self.addCleanup(lambda: setattr(fr.urllib.request, "urlopen", real))

        class Answer:
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def read(self):
                return b"{}"
        fr.urllib.request.urlopen = lambda req, timeout=None: seen.append((req.get_header("User-agent"), timeout)) or Answer()
        fr.fetch("http://x.example.com/models", {})
        self.assertEqual(seen, [(fr.AGENT, 10)])

    def test_a_certificate_that_is_not_trusted_says_so(self):
        cert = ssl.SSLCertVerificationError(1, "certificate verify failed")
        cert.verify_message = "self-signed <certificate>"
        got = fr.explain(urllib.error.URLError(cert), "Plex", "https://p")
        self.assertIn("doesn't trust its certificate (self-signed &lt;certificate&gt;)", got)
        self.assertIn("start the address with <code>http://</code>", got)       # Plex: its own certificate
        self.assertNotIn("CA_FILE", got)
        self.assertIn("docs/troubleshooting.md#curator-doesnt-trust-its-certificate", got)
        got = fr.explain(urllib.error.URLError(cert), "Jellyfin", "https://p")
        self.assertNotIn("plex.direct", got)
        self.assertIn("CA_FILE", got)
        self.assertIn("docs/troubleshooting.md#curator-doesnt-trust-its-certificate", got)
        self.assertNotIn("Couldn't reach", got)
        self.assertIn("it could not be checked", fr.explain(ssl.SSLCertVerificationError(1, "x"), "Plex", "https://p"))
        # plain HTTP behind an https:// address
        got = fr.explain(urllib.error.URLError(ssl.SSLError(1, "wrong version number")), "Plex", "https://p")
        self.assertIn("secure connection", got)
        self.assertIn("http://", got)

    def test_guessing_the_libraries(self):
        self.assertEqual(fr.guess(["Kids Movies", "Kids TV", "Movies", "Music", "TV Shows"]),
                         {"MOVIES_LIBRARY": "Movies", "KIDS_MOVIES_LIBRARY": "Kids Movies",
                          "TV_LIBRARY": "TV Shows", "KIDS_TV_LIBRARY": "Kids TV"})
        self.assertEqual(fr.guess(["Films", "Family Films", "Series"]),
                         {"MOVIES_LIBRARY": "Films", "KIDS_MOVIES_LIBRARY": "Family Films",
                          "TV_LIBRARY": "Series", "KIDS_TV_LIBRARY": ""})


class Steps(unittest.TestCase):
    LIBS = ["Kids Movies", "Kids TV", "Movies", "TV Shows"]

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        # A container with a time zone of its own, as the Unraid template asks for. Without one the Options step
        # insists on a choice (test_the_time_zone_has_to_be_chosen).
        self.w = fr.Wizard(self.dir.name, "claude-haiku-5-5", {"TZ": "Europe/Berlin"})
        names = ("check_server", "check_arr", "check_claude", "check_tmdb", "check_tautulli", "check_llm", "check_gateway",
                 "check_folder", "fetch", "plex_pin", "plex_token")
        real = [getattr(fr, n) for n in names]
        self.addCleanup(lambda: [setattr(fr, n, r) for n, r in zip(names, real)])
        fr.check_tmdb = lambda key: self.asked.append(("tmdb", key))
        fr.check_tautulli = lambda url, key: self.asked.append(("tautulli", url, key))
        self.asked = []
        fr.check_server = lambda kind, url, key: self.asked.append((kind, url, key)) or list(self.LIBS)
        fr.check_arr = lambda label, url, key: {"Radarr": ["/movies", "/movies-kids"], "Sonarr": ["/tv", "/tv/_Kids"]}[label]
        fr.check_claude = lambda key, model: self.asked.append((key, model))
        fr.check_llm = lambda url, model, key="": self.asked.append(("llm", url, model, key))
        fr.check_gateway = lambda url, key: self.asked.append(("gateway", url, key))
        fr.check_folder = lambda url, key, path: True
        fr.plex_pin = fr.plex_token = None      # nothing reaches plex.tv unless a test says what it answers

    def server(self, kind="jellyfin"):
        return self.w.server({"kind": kind, "url": f"{kind}.example.com:8096", "key": "k1"})

    def test_server_step(self):
        with self.assertRaises(fr.Problem):
            self.w.server({"kind": "kodi", "url": "http://x", "key": "k"})
        with self.assertRaises(fr.Problem):
            self.w.server({"kind": "plex", "url": "http://plex.example.com:32400", "key": ""})
        self.assertEqual(self.server(), "libraries")
        self.assertEqual(self.asked[-1], ("jellyfin", "http://jellyfin.example.com:8096", "k1"))
        self.assertEqual((self.w.v["JELLYFIN_API_KEY"], self.w.v["MEDIA_SERVER"], self.w.v["KIDS_TV_LIBRARY"]),
                         ("k1", "jellyfin", "Kids TV"))
        # the same server again with the key left empty keeps the saved key; another server drops the first one's
        self.w.server({"kind": "jellyfin", "url": "http://jellyfin.example.com:8096", "key": ""})
        self.assertEqual(self.asked[-1][2], "k1")
        self.w.server({"kind": "emby", "url": "http://emby.example.com:8096", "key": "k2"})
        self.assertNotIn("JELLYFIN_URL", self.w.v)
        self.assertEqual((self.w.v["EMBY_API_KEY"], self.w.v["MEDIA_SERVER"]), ("k2", "emby"))

    def test_a_server_without_libraries_is_a_problem(self):
        fr.check_server = lambda *a: []
        with self.assertRaises(fr.Problem):
            self.server()
        self.assertEqual(self.w.first_open(), "server")

    def test_libraries_must_be_four_different_ones(self):
        self.server()
        good = dict(zip((k for k, _ in fr.LIBS), ("Movies", "Kids Movies", "TV Shows", "Kids TV")))
        with self.assertRaises(fr.Problem):
            self.w.libraries_step({**good, "KIDS_TV_LIBRARY": "TV Shows"})
        with self.assertRaises(fr.Problem):
            self.w.libraries_step({**good, "TV_LIBRARY": "Music"})
        self.assertEqual(self.w.libraries_step(good), "arr")

    def test_skipping_radarr_and_sonarr_skips_the_folders(self):
        self.server()
        self.assertEqual(self.w.arr({}), "claude")
        self.assertEqual(self.w.roots, {})
        self.assertEqual(self.w.first_open(), "libraries")

    def test_skip_goes_on_and_tests_nothing(self):
        self.server("plex")
        with self.assertRaises(fr.Problem):
            self.w.skip("libraries")                                          # a step that needs an answer
        self.assertEqual(self.w.skip("arr"), "claude")
        self.assertEqual((self.w.roots, len(self.asked)), ({}, 1))            # only the server was asked anything
        self.assertEqual(self.w.skip("options"), "advanced")
        self.assertNotIn("TZ", self.w.v)                                      # left to Curator's own start
        self.assertEqual(self.w.skip("advanced"), "review")
        # what is shown is saved as shown: the logo check on preview, as Curator starts it when left out. Without
        # Radarr or Sonarr the match check and the moves do nothing, so they are neither shown nor saved.
        self.assertEqual(self.w.v["LOGO_CHECK"], "preview")
        self.assertNotIn("REPORT_WEEKDAY", self.w.v)                          # no email settings: the day does nothing
        self.assertFalse({"MATCH_FIX", "MAX_MOVES_PER_RUN", "MAX_MATCH_FIXES_PER_RUN"} & set(self.w.v))
        self.assertLessEqual(set(fr.SKIPS), self.w.done)
        for step in (s for s in fr.STEPS if s != "folders"):                  # no Radarr or Sonarr: no folders step
            self.assertEqual('name="skip"' in fr.render(self.w, step), step in fr.SKIPS, step)
        self.w.settings = True                                               # the Settings page has no use for it
        self.assertNotIn('name="skip"', fr.render(self.w, "options"))

    def test_skip_keeps_what_is_set_already(self):
        self.server("plex")
        self.w.arr({"radarr_url": "http://radarr.example.com:7878", "radarr_key": "rk"})
        self.assertEqual(self.w.skip("arr"), "folders")                       # Radarr stays, so its folders are still asked
        self.assertEqual(self.w.v["RADARR_KEY"], "rk")
        self.w.options({"tz": "Europe/Berlin", "password": "long enough", "password2": "long enough"})
        self.w.skip("options")
        self.assertEqual(self.w.v["TZ"], "Europe/Berlin")
        self.assertTrue(fr.pk.password_ok("long enough", self.w.v["PAGE_PASSWORD_HASH"]))
        self.assertNotIn("PAGE_PASSWORD", self.w.v)                         # only its hash is kept
        # a setting from the environment that the page wouldn't take isn't saved by a skip either
        w = fr.Wizard(self.dir.name, "m", {"MATCH_FIX": "sometimes", "RADARR_URL": "http://radarr.example.com:7878"})
        w.kind = "plex"
        with self.assertRaises(fr.Problem):
            w.skip("advanced")
        self.assertNotIn("advanced", w.done)

    def test_hints_follow_the_server(self):
        page = fr.render(self.w, "server")                                    # nothing picked yet: every server's hint,
        for k in fr.KINDS:                                                    # and the rule that leaves only the picked one
            self.assertIn(f'<div class="hint k k-{k}">', page)
            self.assertIn(f"[value={k}]:checked) .k:not(.k-{k}){{display:none}}", page)
        self.assertIn(fr.HELP["plex"]["key"], page)
        self.assertIn("https://", page.split('name="url"')[1].split("</label>")[0])
        self.server("jellyfin")
        libraries = fr.render(self.w, "libraries")
        self.assertIn(fr.HELP["jellyfin"]["library"] + '" target="_blank" rel="noopener noreferrer">Adding a library in Jellyfin', libraries)
        self.assertNotIn("support.plex.tv", libraries)
        self.assertIn("docs/age-groups.md#jellyfin", fr.render(self.w, "options"))
        self.assertIn("docs/child-accounts.md#jellyfin", fr.render(self.w, "review"))
        self.assertEqual((fr.helplink("jellyfin", "key", "x"), fr.helplink("kodi", "library", "x")), ("", ""))
        for pages in fr.HELP.values():
            for url in pages.values():
                self.assertTrue(url.startswith("https://"), url)

    def test_arr_and_folders(self):
        self.server()
        with self.assertRaises(fr.Problem):                                   # an address without a key
            self.w.arr({"radarr_url": "radarr.example.com:7878"})
        form = {"radarr_url": "radarr.example.com:7878", "radarr_key": "rk", "sonarr_url": "http://sonarr.example.com:8989",
                "sonarr_key": "sk"}
        self.assertEqual(self.w.arr(form), "folders")
        self.assertEqual((self.w.v["RADARR_URL"], self.w.v["SONARR_KEY"]), ("http://radarr.example.com:7878", "sk"))
        self.assertEqual(fr.suggest(["/movies", "/movies-kids"], "emby"), ("/movies", "/movies-kids"))
        self.assertEqual(fr.suggest(["/Movies"], "plex"), ("/Movies", "/Movies/_Kids"))    # not a root folder there
        self.assertEqual(fr.suggest(["/Movies"], "jellyfin"), ("/Movies", ""))
        with self.assertRaises(fr.Problem):                                   # no kids folder given
            self.w.folders({"MOVIES_ROOT": "/movies", "KIDS_MOVIES_ROOT": " ", "TV_ROOT": "/tv", "KIDS_TV_ROOT": "/tv-kids"})
        with self.assertRaises(fr.Problem):                                   # the same folder twice
            self.w.folders({"MOVIES_ROOT": "/movies", "KIDS_MOVIES_ROOT": "/movies", "TV_ROOT": "/tv", "KIDS_TV_ROOT": "/tv/_Kids"})
        nested = {"MOVIES_ROOT": "/movies", "KIDS_MOVIES_ROOT": "/movies-kids", "TV_ROOT": "/tv", "KIDS_TV_ROOT": "/tv/_Kids"}
        with self.assertRaises(fr.Problem):                                   # Jellyfin can't hide a nested kids folder
            self.w.folders(nested)
        self.w.server({"kind": "plex", "url": "http://plex.example.com:32400", "key": "t"})
        self.assertEqual(self.w.folders({**nested, "KIDS_TV_ROOT": " /tv/_Kids/ "}), "claude")    # Plex can
        self.assertEqual(self.w.v["KIDS_TV_ROOT"], "/tv/_Kids")
        # Sonarr dropped later: its settings and folders go, Radarr's stay
        self.w.arr({"radarr_url": "http://radarr.example.com:7878"})
        self.assertNotIn("SONARR_URL", self.w.v)
        self.assertNotIn("KIDS_TV_ROOT", self.w.v)
        self.assertEqual((self.w.v["RADARR_KEY"], self.w.v["KIDS_MOVIES_ROOT"]), ("rk", "/movies-kids"))

    def test_a_kids_folder_radarr_cant_see_is_refused(self):
        """A typo in the kids folder is caught on the page, not at the first live run; when Radarr or Sonarr can't
        be asked (None), the step goes on as before."""
        self.server("plex")
        self.w.arr({"radarr_url": "http://radarr.example.com:7878", "radarr_key": "rk"})
        asked = []
        fr.check_folder = lambda url, key, path: asked.append((url, key, path)) or {"/movies/_Kid": False}.get(path)
        with self.assertRaises(fr.Problem) as c:
            self.w.folders({"MOVIES_ROOT": "/movies", "KIDS_MOVIES_ROOT": "/movies/_Kid"})
        self.assertIn("Radarr can't see <code>/movies/_Kid</code>", str(c.exception))
        self.assertNotIn("folders", self.w.done)
        self.assertEqual(asked, [("http://radarr.example.com:7878", "rk", "/movies/_Kid")])
        self.assertEqual(self.w.folders({"MOVIES_ROOT": "/movies", "KIDS_MOVIES_ROOT": "/movies/_Kids"}), "claude")

    def test_check_folder_asks_for_the_parent(self):
        got = []

        def fetch(url, headers, timeout=10):
            got.append((url, headers))
            return {"parent": "/", "directories": [{"type": "folder", "name": "_Kids", "path": "/media/Movies/_Kids/"},
                                                   {"type": "file", "name": "Kids TV", "path": "/media/Movies/Kids TV"}]}
        fr.fetch = fetch
        self.assertIs(CHECK_FOLDER("http://r.example.com:7878", "rk", "/media/Movies/_Kids/"), True)
        self.assertEqual(got[-1], ("http://r.example.com:7878/api/v3/filesystem?includeFiles=false&path=/media/Movies/",
                                   {"X-Api-Key": "rk"}))
        self.assertIs(CHECK_FOLDER("http://r.example.com:7878", "rk", "/media/Movies/_kids"), False)   # case counts
        self.assertIs(CHECK_FOLDER("http://r.example.com:7878", "rk", "/media/Movies/Kids TV"), False)  # a file
        CHECK_FOLDER("http://r.example.com:7878", "rk", "/Kids Movies")                  # at the top: lists /
        self.assertTrue(got[-1][0].endswith("&path=/"))
        CHECK_FOLDER("http://r.example.com:7878", "rk", "/media/a&b=c/Kids")             # the path is quoted
        self.assertTrue(got[-1][0].endswith("&path=/media/a%26b%3Dc/"))

        def broken(url, headers, timeout=10):
            raise OSError("refused")
        fr.fetch = broken
        self.assertIsNone(CHECK_FOLDER("http://r.example.com:7878", "rk", "/media/Movies/_Kids"))
        fr.fetch = None         # neither is asked about: a Windows Radarr, and a folder its listing hides
        self.assertIsNone(CHECK_FOLDER("http://r.example.com:7878", "rk", "D:\\Media\\Kids"))
        self.assertIsNone(CHECK_FOLDER("http://r.example.com:7878", "rk", "/media/Movies/.kids"))

    def test_no_root_folder_is_explained(self):
        self.server()
        fr.check_arr = lambda *a: []
        with self.assertRaises(fr.Problem) as c:
            self.w.arr({"radarr_url": "http://radarr.example.com:7878", "radarr_key": "rk"})
        self.assertIn("Root Folders", str(c.exception))
        fr.check_arr = lambda *a: ["/movies"]                                 # one is enough
        self.assertEqual(self.w.arr({"radarr_url": "http://radarr.example.com:7878", "radarr_key": "rk"}), "folders")

    def test_claude_step(self):
        self.server()
        for bad in ("free", "0", "-2", "5000"):
            with self.assertRaises(fr.Problem):
                self.w.claude({"budget": bad})
        self.assertEqual(self.w.claude({"audience": "  ages 3\n and 6 ", "budget": "2.5"}), "options")
        self.assertEqual((self.w.v["AUDIENCE"], self.w.v["MONTHLY_BUDGET_USD"]), ("ages 3 and 6", "2.50"))
        self.assertNotIn("ANTHROPIC_API_KEY", self.w.v)                       # no key: nothing was tested
        self.w.claude({"key": " sk-test ", "budget": ""})
        self.assertEqual((self.asked[-1], self.w.v["ANTHROPIC_API_KEY"]), (("sk-test", "claude-haiku-5-5"), "sk-test"))

    def test_other_judges(self):
        self.server()
        with self.assertRaises(fr.Problem):
            self.w.claude({"judge": "oracle"})
        with self.assertRaises(fr.Problem):                                   # a model needs its name
            self.w.claude({"judge": "llm", "llm_url": "ollama.example.com:11434/v1"})
        got = self.w.claude({"judge": "llm", "llm_url": "ollama.example.com:11434/v1/", "llm_model": " llama3.2:3b ",
                             "audience": "ages 4", "budget": "nonsense"})    # the budget is Claude's, not checked here
        self.assertEqual(got, "options")
        self.assertEqual(self.asked[-1], ("llm", "http://ollama.example.com:11434/v1", "llama3.2:3b", ""))
        self.assertEqual((self.w.v["JUDGE"], self.w.v["LLM_MODEL"], self.w.v["AUDIENCE"]), ("llm", "llama3.2:3b", "ages 4"))
        self.assertNotIn("LLM_KEY", self.w.v)
        self.assertIn("llama3.2:3b", fr.render(self.w, "review"))
        self.assertEqual(self.w.claude({"judge": "rules", "middle": "kids"}), "options")
        self.assertEqual((self.w.v["JUDGE"], self.w.v["RULES_MIDDLE"]), ("rules", "kids"))
        self.assertIn("the rules", fr.render(self.w, "review"))
        with self.assertRaises(fr.Problem):
            self.w.claude({"judge": "rules", "middle": "sometimes"})
        page = fr.render(self.w, "claude")
        for part in ('name="judge"', 'value="rules" selected', 'name="llm_url"', 'name="middle"'):
            self.assertIn(part, page)

    def test_a_claude_address(self):
        self.server()
        page = fr.render(self.w, "claude")                                  # most people have none: one tick box,
        self.assertIn('name="gateway" value="1">', page)                    # unticked, and its boxes folded away
        self.assertIn(fr.GATEWAY_CSS, fr.CSS)
        gw = {"gateway": "1"}
        self.w.claude({**gw, "claude_url": " gw.example.com:8000/ ", "claude_url_key": " gk "})
        self.assertEqual(self.asked[-1], ("gateway", "http://gw.example.com:8000", "gk"))    # tested before it is saved
        self.assertEqual((self.w.v["CLAUDE_URL"], self.w.v["CLAUDE_URL_KEY"]), ("http://gw.example.com:8000", "gk"))
        self.assertIn("http://gw.example.com:8000 first, then the API", fr.render(self.w, "review"))
        page = fr.render(self.w, "claude")
        self.assertIn('value="http://gw.example.com:8000"', page)
        self.assertIn('name="gateway" value="1" checked', page)            # a saved address opens it ticked
        self.assertNotIn('value="gk"', page)                              # a key is never shown
        self.w.claude({**gw, "claude_url": "http://gw.example.com:8000"})    # the saved key, for the same address
        self.assertEqual(self.asked[-1], ("gateway", "http://gw.example.com:8000", "gk"))
        self.w.claude({**gw, "claude_url": "http://other.example.com:8000"})  # never sent to another address
        self.assertEqual(self.asked[-1], ("gateway", "http://other.example.com:8000", ""))
        with self.assertRaises(fr.Problem):
            self.w.claude({**gw, "claude_url": "ftp://x"})
        self.w.claude({**gw, "claude_url": ""})                               # emptied: the API only
        self.assertEqual((self.w.v["CLAUDE_URL"], self.w.v["CLAUDE_URL_KEY"]), ("", ""))
        self.w.claude({**gw, "claude_url": "http://gw.example.com:8000"})
        calls = len(self.asked)
        self.w.claude({"claude_url": "http://gw.example.com:8000"})          # unticked: removed, whatever the box holds
        self.assertEqual((self.w.v["CLAUDE_URL"], len(self.asked)), ("", calls))
        own = {"judge": "llm", "llm_url": "ollama.example.com:11434/v1", "llm_model": "llama3.2:3b", "llm_fallback": "1"}
        with self.assertRaises(fr.Problem):                                   # an address in an unticked box is no address
            self.w.claude({**own, "claude_url": "http://gw.example.com:8000"})
        self.w.claude({**own, **gw, "claude_url": "http://gw.example.com:8000"})   # an address alone lets Claude stand in
        self.assertEqual(self.w.v["LLM_FALLBACK"], "claude")

    def test_claude_can_stand_in_for_the_model(self):
        self.server()
        own = {"judge": "llm", "llm_url": "ollama.example.com:11434/v1", "llm_model": "llama3.2:3b"}
        with self.assertRaises(fr.Problem) as c:                              # ticked, but no Claude key anywhere
            self.w.claude({**own, "llm_fallback": "1"})
        self.assertIn("API key", str(c.exception))
        with self.assertRaises(fr.Problem):                                   # ticked: the budget is checked now
            self.w.claude({**own, "llm_fallback": "1", "key": "sk-test", "budget": "nonsense"})
        self.assertEqual(self.w.claude({**own, "llm_fallback": "1", "key": " sk-test ", "budget": "0.5"}), "options")
        self.assertEqual(self.asked[-1], ("sk-test", "claude-haiku-5-5"))    # the key was tested before it was saved
        self.assertEqual((self.w.v["LLM_FALLBACK"], self.w.v["ANTHROPIC_API_KEY"], self.w.v["MONTHLY_BUDGET_USD"]),
                         ("claude", "sk-test", "0.50"))
        self.assertIn("Claude, within $0.50 a month", fr.render(self.w, "review"))
        page = fr.render(self.w, "claude")
        self.assertIn('name="llm_fallback" value="1" checked', page)
        self.assertNotIn("sk-test", page)
        self.w.claude({**own, "llm_fallback": "1"})                           # the saved key is enough the next time
        self.assertEqual(self.w.v["LLM_FALLBACK"], "claude")
        self.w.claude(own)                                                    # unticked: off, the key stays saved
        self.assertEqual((self.w.v["LLM_FALLBACK"], self.w.v["ANTHROPIC_API_KEY"]), ("off", "sk-test"))
        self.assertIn("waits for the next run", fr.render(self.w, "review"))
        self.assertIn(".fb{display:none}", fr.CSS)                            # its key and budget show once it's ticked

    def test_a_new_setup_starts_on_the_free_choice(self):
        self.server()
        page = fr.render(self.w, "claude")
        self.assertIn('value="rules" selected', page)
        self.assertLess(page.index('value="rules"'), page.index('value="claude"'))     # and it is listed first
        self.assertIn('value="gemini" selected', page)        # under "a model", a free service is offered first
        # a key or an address that is set already says what the person meant
        self.assertEqual(fr.first_judge(fr.Wizard(self.dir.name, "m", env={"ANTHROPIC_API_KEY": "k"})), "claude")
        self.assertEqual(fr.first_judge(fr.Wizard(self.dir.name, "m", env={"LLM_URL": "http://o.example.com/v1"})), "llm")
        self.assertEqual(fr.first_judge(fr.Wizard(self.dir.name, "m", env={"JUDGE": "claude", "LLM_URL": "x"})), "claude")

    def test_a_free_service_needs_only_its_key(self):
        self.server()
        name, url, model, keys_at, _ = fr.SERVICES["gemini"]
        with self.assertRaises(fr.Problem):
            self.w.claude({"judge": "llm", "llm_service": "cloud9"})
        with self.assertRaises(fr.Problem) as c:                              # no key: say where one is made
            self.w.claude({"judge": "llm", "llm_service": "gemini"})
        self.assertIn(keys_at, str(c.exception))
        self.assertEqual(self.asked, [("jellyfin", "http://jellyfin.example.com:8096", "k1")])      # nothing was called
        # the address is the service's own, whatever the hidden address field holds
        self.assertEqual(self.w.claude({"judge": "llm", "llm_service": "gemini", "llm_url": "http://other.example.com/v1",
                                        "llm_key": " gem-key-1 "}), "options")
        self.assertEqual(self.asked[-1], ("llm", url, model, "gem-key-1"))
        self.assertEqual((self.w.v["LLM_URL"], self.w.v["LLM_MODEL"], self.w.v["LLM_KEY"]), (url, model, "gem-key-1"))
        page = fr.render(self.w, "claude")
        self.assertIn('value="gemini" selected', page)
        self.assertNotIn("gem-key-1", page)
        self.assertNotIn(f'value="{url}"', page)              # the address field is for a service of your own
        self.w.claude({"judge": "llm", "llm_service": "gemini", "llm_model": "gemini-other"})
        self.assertEqual(self.asked[-1], ("llm", url, "gemini-other", "gem-key-1"))  # the saved key, for the same service
        # a saved key is never sent to a service picked later
        with self.assertRaises(fr.Problem):
            self.w.claude({"judge": "llm", "llm_service": "groq"})
        self.w.claude({"judge": "llm", "llm_service": "own", "llm_url": "ollama.example.com:11434/v1", "llm_model": "llama3.2:3b"})
        self.assertEqual(self.asked[-1], ("llm", "http://ollama.example.com:11434/v1", "llama3.2:3b", ""))
        self.assertNotIn("LLM_KEY", self.w.v)
        self.assertIn('value="own" selected', fr.render(self.w, "claude"))

    def test_the_rules_are_tick_boxes(self):
        self.server()
        self.w.claude({"judge": "rules", "middle": "ask"})                    # a form without the boxes changes no list
        self.assertNotIn("RULES_KIDS_RATINGS", self.w.v)
        page = fr.render(self.w, "claude")
        for part in ('name="r_G" value="1" checked', 'name="r_PG" value="1">', 'name="g_Animation" value="1" checked'):
            self.assertIn(part, page)                                         # Curator's defaults are the ticked ones
        boxes = {"judge": "rules", "rules_boxes": "1"}
        for bad in ({"g_Family": "1"}, {"r_G": "1"}, {"r_G": "1", "g_Family": "1", "more_ratings": "x" * 31},
                    {"r_G": "1", "g_Family": "1", "more_genres": ",".join(map(str, range(21)))}):
            with self.assertRaises(fr.Problem):
                self.w.claude({**boxes, **bad})
        self.assertEqual(self.w.claude({**boxes, "r_G": "1", "r_PG": "1", "more_ratings": " U, FSK-0 ,U", "g_Animation": "1",
                                        "more_genres": "<i>Anime", "middle": "kids"}), "options")
        self.assertEqual((self.w.v["RULES_KIDS_RATINGS"], self.w.v["RULES_KIDS_GENRES"], self.w.v["RULES_MIDDLE"]),
                         ("G,PG,U,FSK-0", "Animation,<i>Anime", "kids"))
        page, review = fr.render(self.w, "claude"), fr.render(self.w, "review")
        for part in ('name="r_PG" value="1" checked', 'name="r_TV-Y" value="1">', 'name="g_Family" value="1">',
                     'value="U, FSK-0"', 'value="&lt;i&gt;Anime"'):
            self.assertIn(part, page)
        self.assertIn("G, PG, U, FSK-0; Animation, &lt;i&gt;Anime", review)
        self.assertNotIn("<i>", page + review)                # what was typed is text on the page, never markup

    def test_saving(self):
        with self.assertRaises(fr.Problem):
            self.w.save()
        self.server()
        self.w.libraries_step(dict(zip((k for k, _ in fr.LIBS), ("Movies", "Kids Movies", "TV Shows", "Kids TV"))))
        self.w.arr({})
        self.w.claude({"budget": "1"})
        self.w.save()
        got = fr.saved(self.dir.name)
        self.assertEqual(got["JELLYFIN_URL"], "http://jellyfin.example.com:8096")
        self.assertEqual((got["MEDIA_SERVER"], got["MOVIES_LIBRARY"], got["MONTHLY_BUDGET_USD"]), ("jellyfin", "Movies", "1.00"))
        self.assertNotIn("AUDIENCE", got)                                     # left empty

    def test_options_step(self):
        self.server("plex")
        for bad in ({"tz": "Mars/Olympus"}, {"run_at": "25:00"}, {"run_at": "soon"}, {"password": "nine-char", "password2": "nine-char"},
                    {"password": "long enough", "password2": "long enougH"},         # the two boxes differ
                    {"tautulli_url": "tautulli.example.com:8181"}):                 # an address without a key
            with self.assertRaises(fr.Problem):
                self.w.options(bad)
        self.assertEqual(self.w.options({}), "advanced")                              # everything left as it is
        self.assertEqual((self.w.v["TZ"], self.w.v["RUN_AT"], self.w.v["PARENT_NOTES"]), ("Europe/Berlin", "02:15", "0"))
        self.assertNotIn("PAGE_PASSWORD_HASH", self.w.v)
        self.w.options({"tz": "Europe/Berlin", "run_at": "3:05", "password": "long enough", "password2": "long enough", "notes": "1", "tmdb": " t1 ",
                        "tautulli_url": "tautulli.example.com:8181", "tautulli_key": "tk"})
        self.assertEqual((self.w.v["TZ"], self.w.v["RUN_AT"], self.w.v["PARENT_NOTES"]), ("Europe/Berlin", "03:05", "1"))
        saved_hash = self.w.v["PAGE_PASSWORD_HASH"]
        self.assertTrue(fr.pk.password_ok("long enough", saved_hash))
        self.assertEqual(self.asked[-2:], [("tmdb", "t1"), ("tautulli", "http://tautulli.example.com:8181", "tk")])
        # keys left empty are kept, and not tested again where nothing was typed
        self.w.options({"tautulli_url": "http://tautulli.example.com:8181"})
        self.assertEqual((self.w.v["PAGE_PASSWORD_HASH"], self.w.v["TMDB_KEY"], self.w.v["TAUTULLI_KEY"]), (saved_hash, "t1", "tk"))
        self.assertEqual(self.asked[-1], ("tautulli", "http://tautulli.example.com:8181", "tk"))
        # ticked away, or the address emptied
        self.w.options({"password_off": "1", "password": "abc", "tmdb_off": "1"})     # stray text in a box: still removed
        self.assertNotIn("PAGE_PASSWORD_HASH", self.w.v)
        self.assertEqual((self.w.v["TMDB_KEY"], self.w.v["TAUTULLI_URL"], self.w.v["TAUTULLI_KEY"]), ("", "", ""))

    def test_the_time_zone_has_to_be_chosen(self):
        """A container on UTC or with no TZ (the example Compose files) hasn't chosen one: the Options step starts
        empty, says why, has no Skip, and goes on only with a zone typed, UTC included."""
        for env in ({}, {"TZ": "Etc/UTC"}, {"TZ": "UTC"}):
            with self.subTest(env=env):
                self.w = fr.Wizard(self.dir.name, "m", env)
                self.server("plex")
                page = fr.render(self.w, "options")
                self.assertIn('name="tz" value=""', page)
                self.assertIn("clock is on UTC until you choose", page)
                self.assertNotIn('name="skip"', page)
                with self.assertRaises(fr.Problem):
                    self.w.skip("options")
                with self.assertRaises(fr.Problem) as c:
                    self.w.options({"run_at": "03:00"})
                self.assertIn("Choose your time zone", str(c.exception))
                self.assertNotIn("options", self.w.done)
                self.assertEqual(self.w.options({"tz": "UTC"}), "advanced")      # typed, UTC is an answer
                self.assertEqual(self.w.v["TZ"], "UTC")
                page = fr.render(self.w, "options")
                self.assertIn('name="tz" value="UTC"', page)
                self.assertNotIn("clock is on UTC", page)
                self.assertIn('name="skip"', page)                               # chosen once: Skip is back
                self.assertEqual(self.w.skip("options"), "advanced")
        flow = fr.Flow(lambda: fr.Wizard(self.dir.name, "m", {"TZ": "Etc/UTC"}))      # through the page as well
        flow.wizard().kind, flow.wizard().done = "plex", {"server", "libraries", "arr", "claude"}
        p = Page()
        flow.post(p, "/setup/options", {"skip": "1"})
        self.assertIn("Choose your time zone first", p.sent[1])
        self.w = fr.Wizard(self.dir.name, "m", {"TZ": "America/Chicago"})       # a zone of its own counts as chosen
        self.server("plex")
        self.assertIn('name="tz" value="America/Chicago"', fr.render(self.w, "options"))
        self.assertEqual(self.w.skip("options"), "advanced")

    def test_the_done_page_says_a_new_code_comes_without_a_password(self):
        """Without a page password, the restarted Curator asks for a new code from the log; the page after Save
        says so, and stays up long enough to be read. With one, it says nothing of the kind."""
        self.assertIn("page code:", fr.done_page(login=False))
        self.assertIn("page code:", fr.done_page(True, login=False))
        self.assertIn('content="20;url=/"', fr.done_page(login=False))
        for page in (fr.done_page(), fr.done_page(True)):
            self.assertNotIn("page code:", page)
            self.assertIn('content="8;url=/"', page)
        for password, said in (({}, True), ({"password": "long enough", "password2": "long enough"}, False)):
            self.w = fr.Wizard(self.dir.name, "m", {"TZ": "Europe/Berlin"})
            self.server()
            self.w.libraries_step(dict(zip((k for k, _ in fr.LIBS), ("Movies", "Kids Movies", "TV Shows", "Kids TV"))))
            self.w.arr({})
            self.w.claude({"budget": "1"})
            self.w.options(password)
            self.w.advanced({"LOGO_CHECK": "preview"})
            p = Page()
            fr.Flow(lambda: self.w).post(p, "/setup/review", {})
            self.assertIn("restarting in preview", p.sent[1])
            self.assertEqual("page code:" in p.sent[1], said, password)
            self.assertEqual("new code from the log at every start" in fr.render(self.w, "review"), said, password)

    def test_sign_in_with_plex(self):
        """Sign in with Plex gets a code and shows Plex's page for it; Test and continue then waits for the sign-in
        and uses the token it made, with the token box left empty."""
        flow = fr.Flow(lambda: self.w, code="ab12-cd34")
        cookie = f"curator_setup={flow.token}"
        pins, polls = [], []
        fr.plex_pin = lambda client: pins.append(client) or (7, "ABCD1234")
        fr.plex_token = lambda client, pin: polls.append((client, pin)) or None
        page = fr.render(self.w, "server")
        self.assertLess(page.index('class="primary"'), page.index('name="plex"'))    # Enter tests, not signs in
        self.assertIn('name="plex" value="start" formtarget="_blank" formnovalidate>Sign in with Plex instead', page)
        form = {"kind": "plex", "url": "plex.example.com:32400", "key": ""}
        p = Page(cookie=cookie)
        flow.post(p, "/setup/server", {**form, "plex": "start"})       # in a new tab, straight on to Plex
        link = (f"https://app.plex.tv/auth#?clientID={self.w.plex_client}&code=ABCD1234&"
                "context%5Bdevice%5D%5Bproduct%5D=Curator")
        self.assertEqual((p.sent[0], p.sent[2], pins),
                         (303, {"Location": link, "Referrer-Policy": "no-referrer"}, [self.w.plex_client]))
        shown = fr.render(self.w, "server")                    # the setup tab, if it is reloaded: the link again
        self.assertIn(link.replace("&", "&amp;") + '" target="_blank" rel="noopener noreferrer">open it again', shown)
        flow.post(p, "/setup/server", form)
        self.assertIn("Plex hasn't seen the sign-in yet", p.sent[1])
        self.assertEqual((polls, self.asked), ([(self.w.plex_client, 7)], []))
        fr.plex_token = lambda client, pin: "tok-from-plex-123"
        flow.post(p, "/setup/server", form)
        self.assertEqual(p.sent[0], 303)
        self.assertEqual(self.asked, [("plex", "http://plex.example.com:32400", "tok-from-plex-123")])
        self.assertEqual(self.w.v["PLEX_TOKEN"], "tok-from-plex-123")
        self.assertIn("Signed in to Plex", fr.render(self.w, "server"))
        fr.plex_token = None                    # signed in: plex.tv isn't asked again
        flow.post(p, "/setup/server", form)
        self.assertEqual(self.asked[-1][2], "tok-from-plex-123")

    def test_plex_tv_down_shows_why_in_the_new_tab(self):
        flow = fr.Flow(lambda: self.w, code="ab12-cd34")

        def down(client):
            raise fr.Problem("Couldn't reach plex.tv to sign in.")
        fr.plex_pin = down
        p = Page(cookie=f"curator_setup={flow.token}")
        flow.post(p, "/setup/server", {"kind": "plex", "url": "plex.example.com:32400", "key": "", "plex": "start"})
        self.assertEqual(p.sent[0], 200)
        self.assertIn("Couldn't reach plex.tv to sign in.", p.sent[1])
        self.assertIsNone(self.w.plex_pin)

    def test_a_typed_token_wins_over_a_plex_sign_in(self):
        fr.plex_pin = lambda client: (7, "ABCD1234")
        fr.plex_token = None
        self.w.plex_start()
        self.w.server({"kind": "plex", "url": "plex.example.com:32400", "key": "typed-token"})
        self.assertEqual(self.asked, [("plex", "http://plex.example.com:32400", "typed-token")])
        self.w.server({"kind": "jellyfin", "url": "jf.example.com:8096", "key": "k"})   # no Plex, no plex.tv

    def test_a_sign_in_that_ran_out_lets_the_saved_token_work_again(self):
        """On Settings: Sign in with Plex pressed and never finished. Once plex.tv has dropped the code, Test and
        continue says so once, then goes on with the saved token."""
        self.server("plex")
        fr.plex_pin = lambda client: (7, "ABCD1234")
        self.w.plex_start()

        def gone(client, pin):
            raise fr.Expired("The Plex sign-in ran out of time.")
        fr.plex_token = gone
        form = {"kind": "plex", "url": "plex.example.com:8096", "key": ""}
        with self.assertRaisesRegex(fr.Problem, "ran out of time"):
            self.w.server(form)
        fr.plex_token = None
        self.assertEqual(self.w.server(form), "libraries")
        self.assertEqual(self.asked[-1][2], "k1")

    def test_plex_tv_calls(self):
        got = []

        def answer(reply):
            def fetch(url, headers, timeout=10, data=None):
                got.append((url, headers, data))
                if isinstance(reply, Exception):
                    raise reply
                return reply
            fr.fetch = fetch
        answer({"id": 912, "code": "22H3abcd"})
        self.assertEqual(PLEX_PIN("c1"), (912, "22H3abcd"))
        self.assertEqual(got[-1], ("https://plex.tv/api/v2/pins?strong=true",
                                   {"X-Plex-Product": "Curator", "X-Plex-Client-Identifier": "c1"}, b""))   # a POST
        answer({"id": 912, "code": "<b>x</b>"})
        with self.assertRaisesRegex(fr.Problem, "doesn't understand"):
            PLEX_PIN("c1")
        answer(OSError("down"))
        with self.assertRaisesRegex(fr.Problem, "Couldn't reach plex.tv"):
            PLEX_PIN("c1")
        answer({"id": 912, "authToken": None})
        self.assertIsNone(PLEX_TOKEN("c1", 912))
        self.assertEqual(got[-1], ("https://plex.tv/api/v2/pins/912", {"X-Plex-Client-Identifier": "c1"}, None))
        answer({"id": 912, "authToken": "fake-token-from-plex"})
        self.assertEqual(PLEX_TOKEN("c1", 912), "fake-token-from-plex")
        answer({"authToken": "a b<script>"})
        self.assertIsNone(PLEX_TOKEN("c1", 912))
        answer([1])
        self.assertIsNone(PLEX_TOKEN("c1", 912))
        answer(urllib.error.HTTPError("u", 404, "gone", {}, None))
        with self.assertRaisesRegex(fr.Expired, "ran out of time"):
            PLEX_TOKEN("c1", 912)
        answer(OSError("down"))
        with self.assertRaisesRegex(fr.Problem, "Couldn't reach plex.tv"):
            PLEX_TOKEN("c1", 912)

    def test_the_browser_that_saves_stays_signed_in(self):
        """Without a page password, Save leaves the browser's token for the restarted Curator and gives the browser
        the cookie its pages take; the token is taken once, and not after ten minutes. With a password, nothing."""
        flow = fr.Flow(lambda: self.w, code="ab12-cd34")
        self.walk()
        self.w.options({"password_off": "1"})
        cookie = f"curator_setup={flow.token}"
        p = Page(cookie=cookie)
        flow.post(p, "/setup/review", {})
        kept = re.fullmatch(r"curator_settings=([^;]+); HttpOnly; SameSite=Strict; Path=/", p.sent[2]["Set-Cookie"])
        self.assertTrue(kept and len(kept[1]) >= 40 and kept[1] != flow.token)     # new: not this start's token
        self.assertIn("This browser stays signed in after the restart", p.sent[1])
        self.assertIn('content="8;url=/"', p.sent[1])
        path = os.path.join(self.dir.name, fr.HANDOFF)
        if os.name == "posix":
            self.assertEqual(os.stat(path).st_mode & 0o777, 0o600)
        token = fr.take_handoff(self.dir.name)
        self.assertEqual(token, kept[1])
        self.assertFalse(os.path.exists(path))
        self.assertIsNone(fr.take_handoff(self.dir.name))                      # once only
        after = fr.Flow(lambda: self.w, settings=True, code="ef56-ab78", token=token)
        self.assertTrue(after.allowed(Page(cookie=f"curator_settings={token}")))
        self.assertFalse(after.allowed(Page(cookie=f"curator_settings={flow.token}")))   # another browser's
        self.assertFalse(after.allowed(Page(cookie="curator_settings=" + "x" * 43)))
        if os.name == "posix":          # a file left loose beforehand ends up readable by Curator's user only
            with open(path, "w", encoding="utf-8") as f:
                f.write("{}")
            os.chmod(path, 0o644)
        self.assertNotEqual(fr.leave_handoff(self.dir.name), token)            # a new one each Save
        if os.name == "posix":
            self.assertEqual(os.stat(path).st_mode & 0o777, 0o600)
        real = fr.time.time
        fr.time.time = lambda: real() + fr.HANDOFF_SECONDS + 1
        try:
            self.assertIsNone(fr.take_handoff(self.dir.name))                  # left by a restart that never came
        finally:
            fr.time.time = real
        self.assertFalse(os.path.exists(path))
        for junk in ("", "[1]", '{"token": "short", "until": 9e99}', '{"token": 5, "until": 9e99}',
                     '{"token": "' + "x" * 43 + '", "until": "soon"}'):
            with open(path, "w", encoding="utf-8") as f:
                f.write(junk)
            self.assertIsNone(fr.take_handoff(self.dir.name), junk)
            self.assertFalse(os.path.exists(path))

    def test_with_a_password_nothing_is_handed_over(self):
        flow = fr.Flow(lambda: self.w, code="ab12-cd34")
        self.walk()                                                            # it sets a password
        p = Page(cookie=f"curator_setup={flow.token}")
        flow.post(p, "/setup/review", {})
        self.assertIn("restarting in preview", p.sent[1])
        self.assertNotIn("Set-Cookie", p.sent[2])
        self.assertFalse(os.path.exists(os.path.join(self.dir.name, fr.HANDOFF)))

    def test_a_handoff_that_cant_be_written_says_a_code_comes(self):
        flow = fr.Flow(lambda: self.w, code="ab12-cd34")
        self.walk()
        self.w.options({"password_off": "1"})
        real = fr.leave_handoff
        self.addCleanup(setattr, fr, "leave_handoff", real)

        def full(*a):
            raise OSError("no space")
        fr.leave_handoff = full
        p = Page(cookie=f"curator_setup={flow.token}")
        flow.post(p, "/setup/review", {})
        self.assertNotIn("Set-Cookie", p.sent[2])
        self.assertIn("after the restart it asks for a new code", p.sent[1])
        self.assertIn('content="20;url=/"', p.sent[1])

    def test_a_missing_kids_library_is_explained_on_the_page(self):
        """When no library looks like a kids one, the libraries step says how to make it on that server."""
        fr.check_server = lambda kind, url, key: ["Movies", "Music", "TV Shows"]
        self.server("plex")
        page = fr.render(self.w, "libraries")
        self.assertIn("looks like a kids library for movies or TV", page)
        self.assertIn(".plexignore", page)
        self.assertIn(fr.guide("layout", "The lines to put in it"), page)
        self.server("jellyfin")
        page = fr.render(self.w, "libraries")
        self.assertIn("beside your movies folder", page)
        self.assertNotIn(".plexignore", page)
        fr.check_server = lambda kind, url, key: ["Kids Movies", "Movies", "TV Shows"]
        self.server("emby")
        self.assertIn("looks like a kids library for TV.", fr.render(self.w, "libraries"))
        fr.check_server = lambda kind, url, key: list(self.LIBS)
        self.server("plex")
        self.assertNotIn("looks like a kids library", fr.render(self.w, "libraries"))

    def test_age_groups(self):
        self.server("jellyfin")
        self.w.options({})
        self.assertEqual(self.w.v["AGE_GROUPS"], "")                                  # none unless asked for
        self.assertNotIn('name="AGE_LABELS"', fr.render(self.w, "advanced"))
        for bad in ("four", "0", "18", "4;7", "1,2,3,4,5,6,7"):
            with self.assertRaises(fr.Problem):
                self.w.options({"age_groups": bad})
        self.w.options({"age_groups": " 10, 4 7,4 "})
        self.assertEqual(self.w.v["AGE_GROUPS"], "4,7,10")
        self.assertIn('value="4,7,10"', fr.render(self.w, "options"))
        page = fr.render(self.w, "advanced")
        self.assertIn('<option value="preview" selected>', page.split('name="AGE_LABELS"')[1].split("</select>")[0])
        good = {"MATCH_FIX": "preview", "LOGO_CHECK": "off"}
        with self.assertRaises(fr.Problem):
            self.w.advanced({**good, "AGE_LABELS": "now"})
        self.w.advanced({**good, "AGE_LABELS": "live"})
        self.assertEqual(self.w.v["AGE_LABELS"], "live")
        self.assertIn("4, 7, 10 (labels: live)", fr.render(self.w, "review"))

    def test_guide_links(self):
        """Every step links to its part of the setup guide, and the settings with a guide of their own link to
        it. The links open in a new tab and never hand this page to the other one."""
        self.w.env.update(MAIL)
        self.server("plex")
        self.w.arr({"radarr_url": "http://radarr.example.com:7878", "radarr_key": "k"})
        self.w.options({"age_groups": "4,7"})
        for step in fr.STEPS:
            page = fr.render(self.w, step)
            self.assertIn(fr.DOCS + "docs/setup-page.md#" + fr.GUIDES[step][1] + '" target="_blank" '
                          'rel="noopener noreferrer">Guide to this step</a>', page, step)
        options, advanced = fr.render(self.w, "options"), fr.render(self.w, "advanced")
        for page, keys in ((options, ("password", "notes", "ages", "tautulli")),
                           (advanced, ("MATCH_FIX", "LOGO_CHECK", "AGE_LABELS", "SWEEP_MINUTES", "email"))):
            for key in keys:
                self.assertIn(fr.guide(key).split('"')[3], page, key)
        self.assertIn(fr.guide("judge", "Compare the three"), fr.render(self.w, "claude"))
        self.assertIn(f"such as: <i>{fr.TIP_EXAMPLE}</i> You can read and change them all on Curator's Parent tips page",
                      options)              # the tick box shows what a tip is and where to read them
        self.assertIn(fr.guide("live", "What to do next"), fr.render(self.w, "review"))
        self.assertNotIn(".env", advanced)       # the email hint used to send everyone to a file some installs lack
        for key in fr.GUIDES:
            self.assertTrue(fr.guide(key).startswith(' <a class="doc" href="https://github.com/plainthreatlabs/curator/'), key)

    def test_guide_links_lead_somewhere(self):
        """Where the guides sit beside the code (the public copy), every link's file and heading exist."""
        here = os.path.dirname(os.path.abspath(fr.__file__))
        if not os.path.isdir(os.path.join(here, "docs")):
            self.skipTest("the guides are not beside the code here")
        for key, (page, anchor) in fr.GUIDES.items():
            with open(os.path.join(here, page), encoding="utf-8") as f:
                heads = [line.lstrip("#").strip().lower() for line in f if line.startswith("#")]
            slugs = ["".join(c for c in h if c.isalnum() or c in " -_").replace(" ", "-") for h in heads]
            if anchor:
                self.assertIn(anchor, slugs, f"{key}: {page}#{anchor}")

    def test_tautulli_is_for_plex_only(self):
        self.server("jellyfin")
        self.w.options({"tautulli_url": "http://tautulli.example.com:8181", "tautulli_key": "tk"})
        self.assertEqual(self.w.v["TAUTULLI_URL"], "")
        self.assertNotIn("Tautulli", fr.render(self.w, "options"))
        self.assertNotIn("WATCH_DAYS", fr.render(self.w, "advanced"))

    # Every field the Options and Advanced steps can show: (its step, what it needs to do anything). None is
    # everywhere; the rest as in fr.works. Said here apart from the code, so a new field fails
    # test_every_field_only_where_it_works until someone states where it works (README: "Which server does what",
    # "Who decides"), and a setup is never offered a setting that does nothing there.
    WHERE = {"password": ("options", None), "password2": ("options", None), "password_off": ("options", None),
             "tz": ("options", None), "run_at": ("options", None), "age_groups": ("options", None),
             "notes": ("options", "model"), "tmdb": ("options", "model"), "tmdb_off": ("options", "model"),
             "tautulli_url": ("options", "plex"), "tautulli_key": ("options", "plex"),
             "MATCH_FIX": ("advanced", "arr"), "LOGO_CHECK": ("advanced", "claude"), "AGE_LABELS": ("advanced", None),
             "MAX_CALLS_PER_RUN": ("advanced", "model"), "MAX_MOVES_PER_RUN": ("advanced", "arr"),
             "MAX_MATCH_FIXES_PER_RUN": ("advanced", "arr"), "MAX_LOGO_FIXES_PER_RUN": ("advanced", "claude"),
             "SWEEP_MINUTES": ("advanced", "plex"), "WATCH_DAYS": ("advanced", "plex"),
             "REPORT_WEEKDAY": ("advanced", "email")}
    # The review's line for a setting that only works somewhere: (text on the review, what it needs).
    REVIEW = (("parent tips", "model"), ("tmdb key", "model"), ("tautulli", "plex"), ("logo check", "claude"),
              ("match check", "arr"))

    def test_every_field_only_where_it_works(self):
        """Every server, every choice of who decides, with and without Radarr/Sonarr and the email settings: the
        Options and Advanced steps show exactly the fields that do something there, a field sent anyway is not
        saved, and the review lists only what works."""
        for kind, judge, arr, mail in itertools.product(fr.KINDS, ("rules", "llm", "claude"), (False, True), (False, True)):
            with self.subTest(kind=kind, judge=judge, arr=arr, mail=mail):
                w = fr.Wizard(self.dir.name, "m", {"TZ": "Europe/Berlin", **(MAIL if mail else {})})
                w.kind = kind
                w.v = {"JUDGE": judge, "AGE_GROUPS": "4,7", "TMDB_KEY": "t", "PAGE_PASSWORD_HASH": "h",
                       **({"RADARR_URL": "http://radarr.example.com:7878"} if arr else {})}
                ok = {None: True, "plex": kind == "plex", "model": judge != "rules", "claude": judge == "claude", "arr": arr,
                      "email": mail}
                for step in ("options", "advanced"):
                    shown = set(re.findall(r'<(?:input|select|textarea)\b[^>]*\bname="([^"]+)"', fr.render(w, step)))
                    self.assertEqual(shown - set(self.WHERE), set(), f"{step}: add these to WHERE, saying where they work")
                    self.assertEqual(shown, {f for f, (s, n) in self.WHERE.items() if s == step and ok[n]}, step)
                w.options({"notes": "1", "tmdb": "new", "tautulli_url": "http://tautulli.example.com:8181",
                           "tautulli_key": "tk"})
                self.assertEqual(w.v["PARENT_NOTES"], "1" if ok["model"] else "0")
                self.assertEqual(w.v["TMDB_KEY"], "new" if ok["model"] else "t")       # kept, not replaced unseen
                self.assertEqual(bool(w.v["TAUTULLI_URL"]), ok["plex"])
                w.advanced({f: "preview" if f in ("MATCH_FIX", "LOGO_CHECK", "AGE_LABELS") else "0" if f == "REPORT_WEEKDAY"
                            else "3" for f, (s, _) in self.WHERE.items() if s == "advanced"})
                for f, (s, n) in self.WHERE.items():
                    if s == "advanced" and f != "AGE_LABELS":
                        self.assertEqual(f in w.v, ok[n], f)
                review = fr.render(w, "review").lower()
                for text, n in self.REVIEW:
                    self.assertEqual(text in review, ok[n], text)

    def test_settings_say_what_an_off_feature_would_give(self):
        """The Settings page says under a feature that is off what it would do, and links its guide; the first
        setup's review doesn't (it is for checking answers), and a feature that is on gets no such line."""
        self.server("plex")
        self.w.v["JUDGE"] = "rules"
        pitch = "Give children of different ages their own list"
        self.assertNotIn(pitch, fr.render(self.w, "review"))
        self.w.settings = True
        page = fr.render(self.w, "review")
        self.assertLess(page.index(">Connections and schedule<"), page.index("Change: Nightly run"))
        self.assertLess(page.index("Change: Nightly run"), page.index(">What Curator does<"))
        self.assertLess(page.index(">What Curator does<"), page.index("Change: Who decides"))
        for text in (pitch, "Plex needs Plex Pass", "age comes from its rating", "docs/age-groups.md",
                     "a G-rated film with a frightening scene", "Most Watched collection in each library",
                     "moves each kids title into the kids folder through Radarr"):
            self.assertIn(text, page)
        self.assertNotIn("adds a short note", page)              # no parent tips line without a model
        # on, or not on this server: no line
        self.w.v.update(AGE_GROUPS="4,7", TAUTULLI_URL="http://tautulli.example.com:8181")
        page = fr.render(self.w, "review")
        self.assertNotIn(pitch, page)
        self.assertNotIn("Most Watched collection in each library", page)
        self.server("jellyfin")
        self.w.v.update(JUDGE="claude", AGE_GROUPS="")
        page = fr.render(self.w, "review")
        self.assertIn(pitch, page)
        self.assertNotIn("Plex Pass", page)
        self.assertNotIn("age comes from its rating", page)
        self.assertNotIn("a G-rated film with a frightening scene", page)
        self.assertIn("Claude adds a short note", page)
        self.w.v["PARENT_NOTES"] = "1"
        self.assertNotIn("adds a short note", fr.render(self.w, "review"))

    def test_wording_follows_who_decides(self):
        self.server("jellyfin")
        self.w.v["JUDGE"] = "llm"
        options, advanced = fr.render(self.w, "options"), fr.render(self.w, "advanced")
        self.assertIn("Your model writes a short tip", options)
        self.assertIn("keywords to what your model is told", options)
        self.assertIn("Titles sent to your model per night", advanced)
        self.w.v["JUDGE"] = "rules"
        self.w.skip("advanced")                                   # Skip saves what is shown, and only that
        self.assertFalse({"LOGO_CHECK", "MATCH_FIX", "MAX_CALLS_PER_RUN"} & set(self.w.v))
        self.assertNotIn("Extras", fr.render(self.w, "options"))  # nothing under it on Jellyfin with Simple

    def test_advanced_step(self):
        self.w.env.update(MAIL)                                       # the weekly email's day is asked only then
        self.server("plex")
        self.w.v["RADARR_URL"] = "http://radarr.example.com:7878"     # the match check needs Radarr or Sonarr
        good = {"MATCH_FIX": "preview", "LOGO_CHECK": "off"}
        for bad in ({}, {**good, "MAX_MOVES_PER_RUN": "many"}, {**good, "MAX_CALLS_PER_RUN": "0"},
                    {**good, "REPORT_WEEKDAY": "7"}, {**good, "SWEEP_MINUTES": "-5"}):
            with self.assertRaises(fr.Problem):
                self.w.advanced(bad)
        self.assertEqual(self.w.advanced({**good, "MAX_MOVES_PER_RUN": " 007 ", "REPORT_WEEKDAY": "0"}), "review")
        self.assertEqual([self.w.v[k] for k in ("MATCH_FIX", "LOGO_CHECK", "MAX_MOVES_PER_RUN", "MAX_CALLS_PER_RUN",
                                                "SWEEP_MINUTES", "REPORT_WEEKDAY")],
                         ["preview", "off", "7", "600", "30", "0"])
        # the checks start on preview unless the environment says otherwise

        w = fr.Wizard(self.dir.name, "m", {"LOGO_CHECK": "live", "MAX_MOVES_PER_RUN": "5",
                                        "RADARR_URL": "http://radarr.example.com:7878"})
        w.kind = "plex"
        page = fr.render(w, "advanced")
        self.assertIn('<option value="preview" selected>', page.split('name="MATCH_FIX"')[1].split("</select>")[0])
        self.assertIn('<option value="live" selected>', page.split('name="LOGO_CHECK"')[1].split("</select>")[0])
        self.assertIn('name="MAX_MOVES_PER_RUN" value="5"', page)
        # the two checks are asked on every server; the leak sweep is Plex-only, so neither shown nor saved elsewhere
        self.server("emby")
        self.w.v = {k: v for k, v in self.w.v.items() if k not in ("MATCH_FIX", "LOGO_CHECK", "SWEEP_MINUTES")}
        with self.assertRaises(fr.Problem):
            self.w.advanced({})
        self.w.advanced({"MATCH_FIX": "live", "LOGO_CHECK": "preview"})
        self.assertEqual([self.w.v[k] for k in ("MATCH_FIX", "LOGO_CHECK", "MAX_MATCH_FIXES_PER_RUN")], ["live", "preview", "10"])
        self.assertNotIn("SWEEP_MINUTES", self.w.v)
        page = fr.render(self.w, "advanced")
        self.assertIn('name="MATCH_FIX"', page)
        self.assertNotIn("SWEEP_MINUTES", page)

    def walk(self):
        self.server("plex")
        self.w.libraries_step(dict(zip((k for k, _ in fr.LIBS), ("Movies", "Kids Movies", "TV Shows", "Kids TV"))))
        self.w.arr({"radarr_url": "http://radarr.example.com:7878", "radarr_key": "rk"})
        self.w.folders({"MOVIES_ROOT": "/movies", "KIDS_MOVIES_ROOT": "/movies-kids"})
        self.w.claude({"budget": "1"})
        self.w.options({"password": "long enough", "password2": "long enough"})
        self.w.advanced({"MATCH_FIX": "preview", "LOGO_CHECK": "preview"})
        self.w.save()

    def test_settings_reopen_the_saved_answers(self):
        self.walk()
        w = fr.Wizard.reopen(self.dir.name, "m", {})
        self.assertTrue(w.settings and w.ready_to_save())
        self.assertEqual((w.kind, w.roots, w.first_open()), ("plex", {"radarr": ["/movies", "/movies-kids"]}, "review"))
        page = fr.render(w, "options")
        self.assertIn('action="/settings/options"', page)
        self.assertIn("Curator settings", page)
        self.assertNotIn("long enough", page)
        # a server that no longer answers: the page opens on that step
        fr.check_server = lambda *a: (_ for _ in ()).throw(fr.Problem("gone"))
        self.assertEqual(fr.Wizard.reopen(self.dir.name, "m", {}).first_open(), "server")
        # a Radarr that no longer answers: on its step, and nothing can be saved yet
        fr.check_server = lambda *a: list(self.LIBS)
        fr.check_arr = lambda *a: (_ for _ in ()).throw(fr.Problem("gone"))
        w = fr.Wizard.reopen(self.dir.name, "m", {})
        self.assertEqual((w.first_open(), w.roots, w.ready_to_save()), ("arr", {}, False))

    def test_pages_never_show_a_saved_key(self):
        self.server("plex")
        self.w.arr({"radarr_url": "http://radarr.example.com:7878", "radarr_key": "secret-radarr"})
        self.w.claude({"key": "secret-claude", "budget": "1"})
        self.w.options({"password": "secret-password", "password2": "secret-password", "tmdb": "secret-tmdb", "tautulli_url": "http://t.example.com",
                        "tautulli_key": "secret-tautulli"})
        self.w.v["PLEX_TOKEN"] = "secret-server"
        self.w.env = {"PAGE_PASSWORD": "secret-env"}
        for step in fr.STEPS:
            page = fr.render(self.w, step, error="x <code>y</code>", form={"url": '"><script>', "tz": '"><script>'})
            for secret in ("secret-radarr", "secret-claude", "secret-server", "secret-password", "secret-tmdb",
                           "secret-tautulli", "secret-env"):
                self.assertNotIn(secret, page, step)
            self.assertNotIn('"><script>', page, step)


class Names(unittest.TestCase):
    def test_which_names_the_pages_answer_to(self):
        for host in ("192.0.2.20:8080", "127.0.0.1", "[::1]:8080", "localhost:8080", "nas:8080", "tower.local",
                     "curator.lan:8080", "media.home.arpa", "Tower.LOCAL."):
            self.assertTrue(fr.host_ok(host), host)
        for host in ("", None, "curator.attacker.example", "192.0.2.20.attacker.example:8080", "evil.example:8080",
                     "local.attacker.example", "[bad"):
            self.assertFalse(fr.host_ok(host), host)
        also = fr.page_hosts({"PAGE_URL": "https://kids.example.org/curator", "PAGE_HOSTS": " Media.Example.net , "})
        self.assertEqual(also, {"kids.example.org", "media.example.net"})
        self.assertTrue(fr.host_ok("kids.example.org", also))
        self.assertTrue(fr.host_ok("media.example.net:8443", also))
        self.assertFalse(fr.host_ok("other.example.org", also))
        self.assertEqual(fr.page_hosts({}), frozenset())

    def test_a_form_with_a_bad_length_is_refused(self):
        for length, code in (("abc", 400), ("-1", 413), ("70000", 413)):
            p = Page()
            p.headers["Content-Length"] = length
            self.assertIsNone(fr.read_form(p))
            self.assertEqual(p.sent[0], code, length)


class Page:
    """Stands in for a request handler."""

    def __init__(self, path="/", cookie=""):
        self.path, self.headers, self.sent = path, {"Cookie": cookie}, None

    def reply(self, code, body, ctype="", headers=()):
        self.sent = (code, body, dict(headers))


class TheFlow(Steps):
    def test_setup_needs_the_code_and_every_step(self):
        flow = fr.Flow(lambda: self.w, code="ab12-cd34")
        p = Page()
        flow.get(p)
        self.assertIn("Enter the setup code", p.sent[1])
        p = Page()
        flow.post(p, "/setup/server", {"kind": "plex", "url": "http://plex.example.com:32400", "key": "t"})
        self.assertEqual((p.sent[0], p.sent[2]["Location"], self.asked), (303, "/", []))    # not run without the code
        p = Page()
        flow.post(p, "/setup/code", {"code": " AB12-CD34 "})
        cookie = p.sent[2]["Set-Cookie"].split(";")[0]
        self.assertIn("HttpOnly", p.sent[2]["Set-Cookie"])
        p = Page(cookie=cookie)
        flow.post(p, "/setup/review", {})
        self.assertIn("Finish the earlier steps", p.sent[1])
        self.assertFalse(flow.finished.is_set())
        p = Page(cookie=cookie)
        flow.post(p, "/setup/server", {"kind": "plex", "url": "http://plex.example.com:32400", "key": "t"})
        self.assertEqual(p.sent[2]["Location"], "/?step=libraries")
        p = Page("/?step=advanced", cookie)                  # a step that isn't open yet shows the next open one
        flow.get(p)
        self.assertIn("Step 2 of 7", p.sent[1])

    def test_skip_is_a_button_on_the_optional_steps_only(self):
        flow = fr.Flow(lambda: self.w)
        p = Page()
        flow.post(p, "/setup/arr", {"skip": "1"})
        self.assertIn("Start with the media server", p.sent[1])
        self.server("plex")
        p = Page()
        flow.post(p, "/setup/arr", {"skip": "1", "radarr_url": "typed but not sent anywhere"})
        self.assertEqual((p.sent[2]["Location"], len(self.asked)), ("/?step=claude", 1))
        p = Page()
        flow.post(p, "/setup/libraries", {"skip": "1"})
        self.assertIn("needs an answer", p.sent[1])
        self.assertNotIn("libraries", self.w.done)

    def test_settings_change_one_answer_and_save(self):
        self.walk()
        guard = threading.Lock()
        flow = fr.Flow(lambda: fr.Wizard.reopen(self.dir.name, "m", {}), settings=True, guard=guard)
        p = Page("/settings")
        flow.get(p)
        self.assertIn("Save and restart Curator", p.sent[1])                # opens on the overview, no code needed
        p = Page()
        flow.post(p, "/settings/options", {"run_at": "25:00", "password": "a new one!", "password2": "a new one!"})
        self.assertIn("Type the password again", p.sent[1])                # the boxes come back empty: it says so
        p = Page()
        flow.post(p, "/settings/options", {"run_at": "04:30", "tz": "UTC"})
        self.assertEqual(p.sent[2]["Location"], "/settings?step=review")    # straight back to the overview
        guard.acquire()                                                     # a nightly run is under way
        flow.guard = type("Busy", (), {"acquire": lambda self, timeout=None: False})()
        p = Page()
        flow.post(p, "/settings/review", {})
        self.assertIn("nightly run", p.sent[1])
        self.assertEqual(fr.saved(self.dir.name)["RUN_AT"], "02:15")
        guard.release()
        flow.guard = real = guard
        p = Page()
        flow.post(p, "/settings/review", {})
        self.assertIn("restarting with the new settings", p.sent[1])
        self.assertTrue(flow.finished.is_set() and real.locked())           # held until the restart
        got = fr.saved(self.dir.name)
        self.assertEqual((got["RUN_AT"], got["RADARR_KEY"]), ("04:30", "rk"))
        self.assertTrue(fr.pk.password_ok("long enough", got["PAGE_PASSWORD_HASH"]))
        self.assertNotIn("long enough", open(os.path.join(self.dir.name, fr.FILE), encoding="utf-8").read())

    def test_wrong_codes_are_slowed_down(self):
        flow = fr.Flow(lambda: self.w, code="ab12-cd34")
        self.assertIs(flow.try_code("0000-0000"), False)
        self.assertIsNone(flow.try_code("ab12-cd34"))            # turned away unread, right or wrong
        flow.closed_until = 0
        for _ in range(4):
            self.assertIs(flow.try_code("0000-0000"), False)
            wait = flow.closed_until - fr.time.monotonic()
            flow.closed_until = 0
        self.assertGreater(wait, 25)                             # five wrong in a row: half a minute
        self.assertIs(flow.try_code(" AB12-CD34 "), True)
        self.assertEqual(flow.wrong, 0)
        p = Page()
        flow.enter(p, {"code": "nope"}, page=True)
        self.assertIn("isn't the code", p.sent[1])
        p = Page()
        flow.enter(p, {"code": "ab12-cd34"})
        self.assertEqual(p.sent[0], 429)
        self.assertNotIn("Set-Cookie", p.sent[2])

    def test_a_broken_cookie_is_no_way_in(self):
        flow = fr.Flow(lambda: self.w, code="ab12-cd34")
        # the code itself is no cookie: only the long token a right code hands out, so the cookie is no way
        # round the slowed-down code form
        for cookie in ("", "curator_setup=", "curator_setup=ab12-cd35", 'curator_setup="', "other=ab12-cd34",
                       "curator_setup=ab12-cd34", f"other={flow.token}"):
            self.assertFalse(flow.allowed(Page(cookie=cookie)), cookie)
        self.assertGreaterEqual(len(flow.token), 40)
        self.assertTrue(flow.allowed(Page(cookie=f"curator_setup={flow.token}")))

    def test_a_password_saved_as_typed_is_turned_into_a_hash(self):
        fr.write(self.dir.name, {"PLEX_URL": "http://plex.example.com:32400", "PAGE_PASSWORD": "long enough"})
        got = fr.saved(self.dir.name)
        self.assertNotIn("PAGE_PASSWORD", got)
        self.assertTrue(fr.pk.password_ok("long enough", got["PAGE_PASSWORD_HASH"]))
        on_disk = fr.saved(self.dir.name)                                     # written back: read again, the same
        self.assertEqual(on_disk, got)
        self.assertNotIn("long enough", open(os.path.join(self.dir.name, fr.FILE), encoding="utf-8").read())

    def test_settings_without_a_password_ask_for_a_code(self):
        self.walk()
        said = []
        flow = fr.Flow(lambda: self.fail("opened without the code"), settings=True, code="ab12-cd34",
                       on_code=lambda: said.append(1))
        p = Page("/settings")
        flow.get(p)
        self.assertIn("Enter the settings code", p.sent[1])
        self.assertEqual(said, [1])
        p = Page()
        flow.post(p, "/settings/options", {"password_off": "1"})
        self.assertEqual(p.sent[2]["Location"], "/settings")


if __name__ == "__main__":
    unittest.main()
