"""Curator's pages with made-up titles: a look before you install, and the source of the pictures in docs/.

    docker run --rm -p 127.0.0.1:8080:8080 ghcr.io/plainthreatlabs/curator python demo.py

Then open http://localhost:8080. Nothing is contacted: no media server, no Radarr or Sonarr, no model. The
titles and addresses are invented, every test on the setup page passes, and clicks change only a temporary
folder that is gone when the demo stops.

    /         the Review page          /setup    the setup page, filled in
    /code     the setup-code page      /settings the Settings page
    /email    the weekly email         /tools    the Tools page
    /updates  the Updates page, with a made-up newer version (its banner starts dismissed)
    /ages     the Age groups page: one kids library split by age, what each child's account gets, and the
              titles whose age is not the one their rating gives
    /find     the Library page: the titles labelled by hand; search for any title to label it
    /rules    the Family rules page: the family's rules in a text box, a try on one title, what the rules caught
    /tips     the Parent tips page: every kids title's tip, one of them changed by the family

The demo shows Claude deciding. With JUDGE=rules in the environment (docker run -e JUDGE=rules ...) it shows
the free Simple rules instead: more titles wait on the Review page, and one button there settles them.
"""
import datetime as dt
import json
import os
import re
import sys
import tempfile
import time

DATA = tempfile.mkdtemp(prefix="curator-demo-")
SETUP_DATA = tempfile.mkdtemp(prefix="curator-demo-setup-")
for name in list(os.environ):        # the demo never uses real settings, whatever the container was given
    if name.split("_")[0] in ("PLEX", "JELLYFIN", "EMBY", "RADARR", "SONARR", "TAUTULLI", "TMDB", "ANTHROPIC", "CLAUDE",
                              "LLM", "SMTP", "MEDIA", "MOVIES", "TV", "KIDS", "PAGE", "MODE", "MOVES", "POLICY",
                              "UPDATE"):
        del os.environ[name]
os.environ.update(DATA_DIR=DATA, PAGE_URL="http://curator.example.com:8080", POLICY_FILE=os.path.join(DATA, "none"))
PORT = int(os.environ.get("DEMO_PORT", "8080"))

import firstrun  # noqa: E402

LIBRARIES = ["Movies", "Kids Movies", "TV Shows", "Kids TV", "Music"]
ANSWERS = {      # the setup page's answers; example.com addresses, no real keys
    "server": {"kind": "plex", "url": "http://plex.example.com:32400", "key": "demo"},
    "libraries": {"MOVIES_LIBRARY": "Movies", "KIDS_MOVIES_LIBRARY": "Kids Movies", "TV_LIBRARY": "TV Shows",
                  "KIDS_TV_LIBRARY": "Kids TV"},
    "arr": {"radarr_url": "http://radarr.example.com:7878", "radarr_key": "demo",
            "sonarr_url": "http://sonarr.example.com:8989", "sonarr_key": "demo"},
    "folders": {"MOVIES_ROOT": "/media/Movies", "KIDS_MOVIES_ROOT": "/media/Movies/_Kids", "TV_ROOT": "/media/TV",
                "KIDS_TV_ROOT": "/media/TV/_Kids"},
    "claude": {"judge": os.environ.get("JUDGE", "claude"), "audience": "ages 4 and 7", "budget": "1",
               "llm_url": "http://ollama.example.com:11434/v1", "llm_model": "llama3.2:3b", "middle": "ask"},
    "options": {"tz": "Europe/London", "run_at": "02:15", "notes": "1", "age_groups": "4, 7, 10"},
    "advanced": {"MATCH_FIX": "preview", "LOGO_CHECK": "preview", "AGE_LABELS": "preview", "REPORT_WEEKDAY": "6"},
}
firstrun.check_server = lambda kind, url, key: list(LIBRARIES)
firstrun.check_arr = lambda label, url, key: ["/media/Movies"] if label == "Radarr" else ["/media/TV"]
firstrun.check_claude = firstrun.check_llm = firstrun.check_tmdb = firstrun.check_tautulli = lambda *a, **k: None
firstrun.check_folder = lambda url, key, path: True
firstrun.plex_pin = lambda client: (1, "DEMO")
firstrun.plex_token = lambda client, pin: "demo-token"


def filled(data_dir, settings=False):
    """A Wizard with every step answered, as someone would leave it just before saving."""
    w = firstrun.Wizard(data_dir, "claude-haiku-5-5", settings=settings)
    for step, do in (("server", w.server), ("libraries", w.libraries_step), ("arr", w.arr), ("folders", w.folders),
                     ("claude", w.claude), ("options", w.options), ("advanced", w.advanced)):
        do(dict(ANSWERS[step]))
    return w


RULES = os.environ.get("JUDGE") == "rules"      # the free Simple rules: more titles wait, and the reasons are plain


def titles():
    """Invented titles: the ones the judge was unsure about, two someone put in a Kids library by hand that it
    doubts, and a week's worth it was sure of. Two of the unsure ones show what a rating filter gets wrong: an
    old G-rated film that would frighten a young child, and an unrated one it would block. With the Simple rules
    every in-between title waits, so the list is longer."""
    now = dt.datetime.now(dt.timezone.utc)
    unsure = [
        ("Captain Marmalade and the Sky Pirates", 2019, "Movies", "PG", ["Animation", "Adventure"], "kids",
         "A PG animated adventure with slapstick sword fights and one frightening storm scene.",
         "The storm at sea about an hour in is loud and dark; younger children may want company for it."),
        ("Midnight at the Wax Museum", 2014, "Movies", "PG", ["Comedy", "Family"], "not-kids",
         "A PG spooky comedy: the humour is aimed at families, but the wax figures coming alive may be too much.", ""),
        ("The Lantern Keepers", 2022, "TV Shows", "TV-PG", ["Fantasy", "Family"], "not-kids",
         "A TV-PG fantasy series; early episodes are light, later ones have battles and a character's death.", ""),
        ("The Hollow at Bramble Hill", 1986, "Movies", "G", ["Fantasy", "Family"], "not-kids",
         "Rated G, but from the 1980s, when G allowed more: a long chase through dark woods by a goblin, and a pet's "
         "death on screen. Likely too frightening for a 4- or 7-year-old.", ""),
        ("Two Keepers of Gull Point", 1953, "Movies", "unrated", ["Comedy"], "kids",
         "Not rated, as many older films are: a gentle comedy about twin sisters who keep a lighthouse. Nothing "
         "frightening; a little slow for the youngest.", ""),
    ]
    if RULES:      # the rules can't tell, so each of these stays out of Kids until someone chooses
        unsure = [(title, year, library, rating, genres, "not-kids",
                   f"Rated {rating} with genre {', '.join(g for g in genres if g in ('Animation', 'Family'))}: "
                   "the rules can't tell, so it's yours to decide.", "")
                  for title, year, library, rating, genres, *_ in unsure[:4] + [
                      ("The Clockwork Circus", 2011, "Movies", "PG", ["Family", "Fantasy"]),
                      ("Otter Lane", 2017, "TV Shows", "TV-PG", ["Family"]),
                      ("Marlow and the Moon", 2020, "Movies", "PG", ["Animation"]),
                      ("The Paper Lighthouse", 2008, "Movies", "PG", ["Family", "Drama"])]]
    out = {}
    for i, (title, year, library, rating, genres, verdict, reason, note) in enumerate(unsure):
        out[f"demo-{i}"] = {"title": title, "year": year, "library": library, "verdict": verdict, "confidence": "low",
                            "reason": reason, "parent_note": note, "source": "demo", "rating": rating, "genres": genres,
                            "in_kids": False, "decided": (now - dt.timedelta(days=1, hours=i)).isoformat(timespec="seconds")}
    if not RULES:      # the age group each kids guess would go in, as on the Age groups page
        out["demo-0"]["min_age"], out["demo-4"]["min_age"] = 7, 4
    held = [("Sergeant Puddle's Night Watch", 2009, "Movies", "PG", ["Comedy", "War"],
             "A PG war comedy: the jokes are gentle, but a battle and a soldier's death are on screen."),
            ("Puffin Bay Rescue", 2016, "TV Shows", "TV-PG", ["Adventure", "Drama"],
             "TV-PG rescue stories, mostly gentle; a two-part storm story has a child nearly drowning.")]
    for i, (title, year, library, rating, genres, reason) in enumerate(held):
        out[f"demo-held-{i}"] = {"title": title, "year": year, "library": library, "verdict": "not-kids",
                                 "confidence": "high", "reason": f"Rated {rating}, no kids genre." if RULES else reason,
                                 "parent_note": "", "source": "demo", "held": True, "rating": rating, "genres": genres,
                                 "in_kids": True, "decided": (now - dt.timedelta(days=1, hours=8 + i)).isoformat(timespec="seconds")}
    sure = [("Pip and the Paper Boat", 2020, "Movies", "G", ["Animation"], "kids",
             "A gentle animated story about a paper boat's trip downstream.", ""),
            ("Harbour Street", 2018, "TV Shows", "TV-PG", ["Drama"], "not-kids",
             "A TV-PG drama about a family business, with adult themes throughout.", ""),
            ("The Great Marble Race", 2023, "Movies", "PG", ["Animation", "Family"], "kids",
             "A bright animated race comedy; the rivalry stays friendly.",
             "One crash near the end looks serious for a moment before everyone is shown to be fine."),
            ("Ledger of Smoke", 2017, "Movies", "PG", ["Thriller"], "not-kids",
             "A slow thriller about fraud: nothing graphic, but nothing in it for children.", ""),
            ("Tiny Tractors", 2022, "TV Shows", "TV-Y", ["Animation"], "kids",
             "Short farm stories for the youngest, with songs.", ""),
            ("Northern Line", 2015, "TV Shows", "TV-PG", ["Drama"], "not-kids",
             "A TV-PG drama about commuters, made for adults.", ""),
            ("Moss and Acorn", 2021, "TV Shows", "TV-Y7", ["Animation", "Family"], "kids",
             "Two woodland friends solve small problems; mild peril, always resolved.",
             "Gentle woodland stories with a happy end each time. One episode has a fox chasing the friends through "
             "the woods at night, so a nervous child may want you nearby for it."),
            ("The Quiet Orchard", 2019, "Movies", "PG", ["Drama"], "not-kids",
             "A quiet PG drama about grief, aimed at adults.", ""),
            ("Balloon Day", 2024, "Movies", "G", ["Animation", "Family"], "kids",
             "A cheerful story about a town's balloon festival.", ""),
            ("The Scarecrow's Lantern", 1979, "Movies", "G", ["Fantasy"], "not-kids",
             "Rated G in 1979, but a barn fire and a long night chase by the scarecrow would frighten a young child.", ""),
            ("Mabel's Travelling Zoo", 1961, "Movies", "unrated", ["Comedy", "Family"], "kids",
             "Not rated: a gentle comedy about a zoo on the road, with nothing frightening in it.", ""),
            ("Wren and the Winter Wolves", 1982, "Movies", "G", ["Animation", "Adventure"], "kids",
             "Rated G in 1982: a fine animated journey, but wolves hunt the heroes through a blizzard and the wren "
             "loses her mother early on.",
             "A beautiful old animated adventure. The wolves' night chase and the mother's loss in the first "
             "half hour are a lot for under-8s, so watch that part together.")]
    for i, (title, year, library, rating, genres, verdict, reason, note) in enumerate(sure):
        kids_genre = ", ".join(g for g in genres if g in ("Animation", "Family"))
        plain = f"Rated {rating}, {'genre ' + kids_genre if kids_genre else 'no kids genre'}."
        out[f"demo-sure-{i}"] = {"title": title, "year": year, "library": library, "verdict": verdict,
                                 "confidence": "high", "reason": plain if RULES else reason,
                                 "parent_note": "" if RULES else note, "source": "demo", "rating": rating,
                                 "genres": genres, "in_kids": False,
                                 "decided": (now - dt.timedelta(days=2, hours=i)).isoformat(timespec="seconds")}
    if not RULES:      # the judge's ages for the kids titles it was sure of: two gentler than their rating, one rougher
        for i, age in ((0, 4), (2, 6), (4, 2), (6, 7), (8, 3), (10, 4), (11, 9)):
            out[f"demo-sure-{i}"]["min_age"] = age
    for i, d in enumerate(out.values()):      # a made-up poster each (demo_poster below draws it)
        d["thumb"] = f"/library/metadata/{9000 + i}/thumb"
    return out


def write(name, obj):
    with open(os.path.join(DATA, name), "w", encoding="utf-8") as f:
        json.dump(obj, f)


DECISIONS = titles()
write("decisions.json", DECISIONS)
# The Age groups page: each kids title under the youngest group it suits; one of them was moved by hand.
AGES = {"demo-0": ("Captain Marmalade and the Sky Pirates", "Movies", 7, False),
        "demo-4": ("Two Keepers of Gull Point", "Movies", 4, False),
        "demo-sure-0": ("Pip and the Paper Boat", "Movies", 4, False),
        "demo-sure-2": ("The Great Marble Race", "Movies", 7, False),
        "demo-sure-4": ("Tiny Tractors", "TV Shows", 4, False),
        "demo-sure-6": ("Moss and Acorn", "TV Shows", 7, True),
        "demo-sure-8": ("Balloon Day", "Movies", 4, False),
        "demo-sure-11": ("Wren and the Winter Wolves", "Movies", 10, False)}
write("ages.json", {k: {"label": f"age-{a}", "own": own, "rk": k, "title": t, "library": lib}
                    for k, (t, lib, a, own) in AGES.items()})
# Titles labelled by hand: two on the Review page, and one in Plex that overrules the judge (the Find page lists them).
write("overrides.json", {"demo-sure-0": {"label": "kids", "rk": "demo-sure-0"},
                         "demo-sure-1": {"label": "not-kids", "rk": "demo-sure-1"},
                         "demo-sure-7": {"label": "kids", "rk": "demo-sure-7"}})
# The Parent tips page: the family wrote a tip of their own for a title the judge thought needed none.
write("tips.json", {"demo-sure-10": {"tip": "The lion roars right at the screen in the second half and made our "
                                            "youngest jump. Worth a word before it starts.",
                                     "title": "Mabel's Travelling Zoo (1961)", "when": "2026-01-10T19:45:00+00:00"}})
write("answers.json", {
    "demo-sure-0": {"label": "kids", "title": "Pip and the Paper Boat (2020)", "when": "2026-01-10T19:42:00+00:00"},
    "demo-sure-1": {"label": "not-kids", "title": "Harbour Street (2018)", "when": "2026-01-10T19:41:00+00:00"}})
if not RULES:
    # The Family rules page: rules written on the page a day and a half ago, with a line about older films. The
    # titles judged since then follow them, and one changed sides when it was judged again.
    with open(os.path.join(DATA, "policy.txt"), "w", encoding="utf-8") as f:
        f.write("A kids title is one made for children, or for the whole family to watch together.\n\n"
                "Fine: cartoons and children's shows, and family films, animated or live-action, with villains, "
                "mild peril, cartoon action and slapstick.\n\n"
                "Not for kids: titles made for teens or adults, animated ones included; real horror; graphic "
                "violence or strong language; documentaries, game shows and talk shows.\n\n"
                "An older film can be rougher than its rating says: judge a G or PG from before 1985 by what "
                "happens in it.\n\n"
                "Keep out titles where a parent or a pet dies on screen.\n")
    DECISIONS["demo-3"]["was"] = "kids"          # The Hollow at Bramble Hill: for kids by its G, until the rules changed
    write("decisions.json", DECISIONS)
    write("rules.json", {"saved": (dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=36)).isoformat(timespec="seconds")})
filled(DATA).save()          # settings.json, so the Review page has its Settings link
# Live with moves in preview: the titles here have been judged, and a move is only listed in the log.
firstrun.write(DATA, {**firstrun.saved(DATA), "MODE": "live"})

import curator  # noqa: E402    (after the data folder is ready: it reads settings.json as it loads)
import pagekit as pk  # noqa: E402

# A click is remembered in the temporary folder and goes no further.
curator.set_force_label = lambda key, library, label: [{"id": key, "ids": {}, "labels": []}]


def apply_now(key, d, label, found):
    """A click is remembered as your label, so the title leaves the list; nothing is moved."""
    overrides = curator.load("overrides.json", {})
    if label:
        overrides[key] = {"label": label, "rk": key}
    else:
        overrides.pop(key, None)
    curator.save("overrides.json", overrides)
    return "demo: nothing was moved"


curator.apply_now = apply_now

# Posters: drawn here, one colour each, with the title on it; no server is asked.
POSTER_COLOURS = [((43, 88, 118), (78, 67, 118)), ((97, 67, 133), (81, 99, 149)), ((19, 78, 94), (47, 122, 95)),
                  ((58, 28, 113), (215, 109, 119)), ((31, 64, 55), (138, 154, 91)), ((65, 41, 90), (47, 7, 67)),
                  ((15, 32, 39), (44, 83, 100)), ((90, 63, 55), (44, 119, 68))]


def demo_poster(thumb):
    import io
    import textwrap
    from PIL import Image, ImageDraw, ImageFont
    titles = {d["thumb"]: d["title"] for d in DECISIONS.values()} | {e["thumb"]: e["was"] for e in WRONG if e["thumb"]}
    i = int(re.search(r"\d+", thumb).group()) - 9000
    top, bottom = POSTER_COLOURS[i % len(POSTER_COLOURS)]
    img = Image.new("RGB", (240, 360))
    draw = ImageDraw.Draw(img)
    for y in range(360):
        t = y / 359
        draw.line([(0, y), (240, y)], fill=tuple(round(a + (b - a) * t) for a, b in zip(top, bottom)))
    font = ImageFont.load_default(size=30)
    lines = textwrap.wrap(titles.get(thumb, ""), 12)[:4]
    y = 340 - 36 * len(lines)
    for line in lines:
        draw.text((18, y), line, font=font, fill=(255, 255, 255))
        y += 36
    out = io.BytesIO()
    img.save(out, "JPEG", quality=85)
    return out.getvalue()


curator.fetch_poster = demo_poster


def set_age(key, group):
    """The Age groups page's Change button: the demo's list changes, no server is asked."""
    ages = curator.load("ages.json", {})
    label = f"age-{group or AGES[key][2]}"
    ages[key] = {**ages[key], "label": label, "own": bool(group)}
    curator.save("ages.json", ages)
    return f"{label} (demo: nothing was labelled)"


curator.set_age = set_age


def try_title(title):
    """Try on the Family rules page: the demo asks no model, so it shows the answer the title already has."""
    rows = [(k, None, {**d, "reason": d["reason"] + " (The demo asks no model: this is the answer the title "
                                                    "already had.)"}, True)
            for k, d in curator.load("decisions.json", {}).items() if d["title"].lower() == title.lower()]
    curator._tried.update(title=title, rows=rows, at=time.time())
    curator.log(f"demo: {title} would be judged again here; nothing was contacted")


curator._try_title = try_title
curator.SETTINGS = firstrun.Flow(lambda: filled(DATA, settings=True), settings=True, menu=lambda: curator.menu("/settings"))


def pretend(what):
    return lambda *a, **k: curator.log(f"demo: {what}; nothing was contacted")


# The Tools page: every button answers, none of them reaches a server, and nothing restarts.
curator.run_once = pretend("a run would start here")
curator.fix_matches = pretend("the match check would run here")
curator.fix_one_match = pretend("this match would be fixed here")
# The Review page's Wrong matches: a kids film the server took for a grown-up one of the same name, and a show it
# hasn't matched at all. One more was left as it is.
WRONG = [{"library": "Kids Movies", "folder": "The Lantern Fox (2019)", "was": "The Lantern Fox (1986)", "was_id": "tmdb-990001",
          "want": "The Lantern Fox (2019)", "want_id": "tmdb-990002", "what": "wrong", "rating": "R", "thumb": "/library/metadata/9901/thumb"},
         {"library": "Kids TV", "folder": "Moss and Acorn", "was": "Moss and Acorn (None)", "was_id": "tvdb-None",
          "want": "Moss and Acorn (2021)", "want_id": "tvdb-990003", "what": "unmatched", "rating": None, "thumb": None},
         {"library": "Movies", "folder": "The Clockmaker's Tide (2011)", "was": "The Clockmaker's Tide (1972)", "was_id": "tmdb-990004",
          "want": "The Clockmaker's Tide (2011)", "want_id": "tmdb-990005", "what": "wrong", "rating": "PG",
          "thumb": "/library/metadata/9902/thumb"}]
for _e in WRONG:
    _e.update(when="2026-01-11T02:15:04+00:00", result="preview", item="1", kind="movie", arr="radarr", scheme="tmdb",
              id=_e["want_id"].split("-")[1], arr_folder=_e["folder"].lower())
write(curator.MATCHES_OPEN, {curator.match_key(e): e for e in WRONG[:2]})
write(curator.MATCHES_LEFT, {curator.match_key(e): e for e in WRONG[2:]})
curator.sweep_kids_leaks = lambda: []
curator._restart_soon = lambda why: (curator.log(f"demo: {why}; the demo does not restart"), curator._run_lock.release())
# A made-up night, like the log below, and what it found for the tally on the Review page.
write("status.json", {"last_success": 1768097800, "last_run_ok": 1,
                      "found": {"looked": 508, "kids": 214, "not_kids": 294, "unjudged": 0, "to_kids": 2, "to_main": 0,
                                "stuck": 0}})
curator.LOG_LINES.extend(f"2026-01-11 {line}" for line in (
    "02:15:00 run start, mode=live, moves=preview, judge=claude, model=claude-haiku-5-5",
    "02:15:04 match check: 2 wrong, 0 fixed, 1 left as they are",
    "02:15:21 Movies: 412 titles, 9 new",
    "02:15:38 TV Shows: 96 titles, 2 new",
    "02:15:39 would move to Kids Movies: Pip and the Paper Boat (2020)",
    "02:15:39 would move to Kids TV: Tiny Tractors (2022)",
    "02:15:39 in Kids Movies but judged not for kids, so they stay and wait for you on the page (1): "
    "Sergeant Puddle's Night Watch (2009)",
    "02:15:40 run done: 11 titles sent to Claude this run; this month 37 titles, $0.0600 of $1.00"))
# A made-up newer version for the Updates page. Check now answers from this list: the demo never asks GitHub. The
# banner starts dismissed, so the other pages (and the pictures taken from them) look as they usually do.
_major, _minor, _ = curator.updates.parse(curator.VERSION)
NEXT = f"{_major}.{_minor + 1}.0"
RELEASES = [{"tag_name": f"v{NEXT}", "published_at": "2026-01-20T10:00:00Z",
             "html_url": "https://github.com/plainthreatlabs/curator/releases",
             "body": "A made-up release, to show how the Updates page looks. Upgrading is optional.\n\n"
                     "**Changed**\n- An example change, with `code` in it.\n- A longer example change whose line\n"
                     "  carries on here.\n\n**Fixed**\n- An example fix."},
            {"tag_name": f"v{curator.VERSION}", "published_at": "2026-01-05T10:00:00Z", "body": "The version this demo is."}]
curator.UPDATES.fetch = lambda: RELEASES
curator.UPDATES._save = lambda: True     # Dismiss and the switch last while the demo runs; nothing is written
curator.UPDATES.state.update(releases=curator.UPDATES._read(RELEASES), checked=time.time() - 3 * 3600,
                             tried=time.time() - 3 * 3600, dismissed=NEXT, dismissed_at=time.time())

SETUP = firstrun.Flow(lambda: filled(SETUP_DATA))
SETUP.home = "/setup"        # the first setup normally lives at /, where the demo shows the Review page


def setup_wizard():
    w = SETUP.wizard()
    w.home = "/setup"
    return w


def email():
    recent = [d for d in DECISIONS.values() if d["confidence"] == "high"]
    moves = [{"to": "Kids Movies", "title": "Pip and the Paper Boat (2020)"}, {"to": "Kids TV", "title": "Moss and Acorn (2021)"},
             {"to": "Kids Movies", "title": "The Great Marble Race (2023)"}, {"to": "Movies", "title": "Ledger of Smoke (2017)"}]
    new_kids = curator.new_in_kids(moves, DECISIONS) if not RULES else ()
    html = curator.render_report(recent, moves, 214, {"calls": 37, "usd": 0.06}, len(curator.pending_decisions()),
                                 new_kids=new_kids, open_matches=WRONG[:2])[2]
    # a made-up day in place of today, so a picture of this page changes only when the page does
    return re.sub(r"the week to \w+ \d+ \w+", "the week to Sunday 11 January", html, count=1)


class Demo(curator.DecideHandler):
    def get(self, path):
        if path == "/setup":
            setup_wizard()
            return SETUP.get(self)
        if path == "/code":
            return self.reply(200, firstrun.code_page(), pk.HTML)
        if path == "/email":
            return self.reply(200, email(), pk.HTML)
        return super().get(path)

    def do_POST(self):
        path = self.path.split("?")[0]
        if not path.startswith("/setup/"):
            return super().do_POST()
        form = firstrun.read_form(self)
        if form is not None:
            setup_wizard()
            SETUP.post(self, path, form)


def main():
    pk.start_server(PORT, Demo)
    print(f"Curator demo on port {PORT}: made-up titles, nothing is contacted, nothing is kept.\n"
          "  /  the Review page   /setup  the setup page   /settings  Settings   /email  the weekly email   "
          "/tools  the Tools page   /ages  Age groups   /find  Library   /rules  Family rules   /tips  Parent tips   "
          "/code  the setup-code page   /updates  the Updates page", flush=True)
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        sys.exit(0)


if __name__ == "__main__":
    main()
