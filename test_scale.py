"""Scale: what a big library costs. 5,000 made-up titles on a stand-in server, nothing on the network.

Checks the costs that grow with a library against fixed budgets: calls to the media server (one list per library,
never one per title), label writes (none when nothing changed), Claude calls (never more than MAX_CALLS_PER_RUN a
night), peak memory, and the size and time of the Review page. Each budget is about four times what 1.11.0 used,
so a failure means something grew, not that the runner was slow. Timings on shared runners are noisy, so time is
only checked for growing faster than the library does.
Run: python -B -m unittest test_scale  (inside the image, as CI does)
"""
import collections
import contextlib
import importlib
import io
import os
import shutil
import tempfile
import time
import tracemalloc
import types
import unittest

import test_curator as tc

N = 5000
LIBRARIES = ("Movies", "Kids Movies", "TV Shows", "Kids TV")
BASE = {"JELLYFIN_URL": "http://j", "JELLYFIN_API_KEY": "k", "MATCH_FIX": "off", "LOGO_CHECK": "off", "MODE": "live"}


class Counting(tc.LabelServer):
    """Counts every call the run makes to the server, by name, so a new per-title call shows up too."""

    def __init__(self, titles):
        super().__init__(titles)
        self.n = collections.Counter()

    def __getattribute__(self, name):
        value = object.__getattribute__(self, name)
        if callable(value) and not name.startswith("_"):
            object.__getattribute__(self, "n")[name] += 1
        return value


class CheapClaude:
    """Answers every title at a small, made-up token count, so only the nightly limit stops it."""

    def __init__(self):
        self.calls, self.messages = 0, self

    def parse(self, **kw):
        self.calls += 1
        v = tc.curator.VERDICT(verdict="not-kids", confidence="high", reason="made up", parent_note="")
        return types.SimpleNamespace(usage=types.SimpleNamespace(input_tokens=500, output_tokens=50),
                                     stop_reason="end_turn", parsed_output=v)


def library(n):
    """n made-up titles spread over the four libraries, with a mix of ratings and genres."""
    ratings, genres = ("G", "PG", "PG-13", "R", "TV-Y", "TV-14"), (("Animation",), ("Crime",), ("Drama",), ("Family",))
    out = {name: [] for name in LIBRARIES}
    for i in range(n):
        out[LIBRARIES[i % 4]].append(tc.a_title(str(i), f"Made Up Title {i}", ratings[i % 6], genres[i % 4]))
    return out


class Scale(unittest.TestCase):
    def setUp(self):
        # Its own data folder, so the other test files' state doesn't count here and theirs isn't touched.
        self.data = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.data, True)
        old = os.environ["DATA_DIR"]
        os.environ["DATA_DIR"] = self.data
        self.addCleanup(lambda: (os.environ.__setitem__("DATA_DIR", old), importlib.reload(tc.curator)))

    def start(self, n, **env):
        """A first start: empty data folder, n titles on the server."""
        for name in os.listdir(self.data):
            path = os.path.join(self.data, name)
            shutil.rmtree(path) if os.path.isdir(path) else os.remove(path)
        c = tc.reloaded(**BASE, **env)
        c.SERVER = Counting(library(n))
        return c

    def run_quietly(self, c):
        t = time.perf_counter()
        with contextlib.redirect_stdout(io.StringIO()):
            c.run_once()
        return time.perf_counter() - t

    def test_server_calls_and_memory(self):
        c = self.start(N, JUDGE="rules")
        tracemalloc.start()
        self.addCleanup(tracemalloc.stop)
        self.run_quietly(c)
        peak = tracemalloc.get_traced_memory()[1]
        # One list of libraries and one list per library; a label write per title at most (1.11.0: 5,000).
        self.assertEqual(c.SERVER.n["libraries"], 1)
        self.assertEqual(c.SERVER.n["titles"], len(LIBRARIES))
        self.assertLessEqual(c.SERVER.n["set_labels"], N)
        self.assertEqual(set(c.SERVER.n) - {"libraries", "titles", "set_labels"}, set())
        self.assertLess(peak, 30_000_000)                        # 1.11.0: 6.7 MB

    def test_a_second_run_with_nothing_new_writes_nothing(self):
        c = self.start(N, JUDGE="rules")
        self.run_quietly(c)
        c.SERVER.n.clear()
        before = len(c.SERVER.writes)
        self.run_quietly(c)
        self.assertEqual(len(c.SERVER.writes), before)
        self.assertEqual(dict(c.SERVER.n), {"libraries": 1, "titles": len(LIBRARIES)})

    def test_claude_is_asked_at_most_the_nightly_limit(self):
        claude = CheapClaude()
        c = self.start(N, ANTHROPIC_API_KEY="k", MONTHLY_BUDGET_USD="100")
        c.ClaudeClient = lambda: claude
        self.run_quietly(c)
        self.assertEqual(claude.calls, c.MAX_CALLS_PER_RUN)      # 600 by default, far fewer than 5,000 titles
        self.run_quietly(c)
        self.assertEqual(claude.calls, 2 * c.MAX_CALLS_PER_RUN)  # the next night carries on where it stopped

    def test_the_review_page(self):
        c = self.start(N, JUDGE="rules")
        self.run_quietly(c)
        t = time.perf_counter()
        page = c.render_page()
        took = time.perf_counter() - t
        self.assertIn("Undecided", page)
        self.assertLess(len(page), 6_000_000)                    # 1.11.0: 1.6 MB, all undecided titles on one page
        self.assertLess(took, 10)                                # 1.11.0: 0.4 s

    def test_run_time_grows_with_the_library_not_faster(self):
        small = min(self.run_quietly(self.start(N // 5, JUDGE="rules")) for _ in range(2))
        big = self.run_quietly(self.start(N, JUDGE="rules"))
        # Five times the titles took five times as long in 1.11.0; a loop over all titles per title would take 25.
        self.assertLess(big / small, 12, f"{N // 5} titles: {small:.2f} s, {N}: {big:.2f} s")


if __name__ == "__main__":
    unittest.main()
