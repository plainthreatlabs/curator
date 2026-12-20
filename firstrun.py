"""The setup page: what Curator serves the first time it starts, before a media server is set.

It asks for the media server, the four libraries, Radarr/Sonarr (optional), who decides (the free rules to
start with; a free AI service, a model of your own or Claude for those who want one), a few
options (page password, time zone, run time, TMDb, Tautulli) and the advanced limits, tests every address and
key as you go, and offers the libraries and folders it found as choices. The answers are saved to
settings.json in the data folder (readable only by Curator's user, see write()), and Curator restarts with them. Settings
saved here take the place of the same environment variables.

Once saved, the same pages are the Settings page that Curator links from its decide page (Flow, with
Wizard.reopen), so an answer can be changed later.

The pages take keys and make Curator call the addresses you type, so the setup page only opens with the setup
code that Curator prints to its log at start, and the Settings page with the page login (or, when no page
password is set, a code from the log, which the decide page asks for too). Wrong codes are slowed down, and
requests sent to a name Curator doesn't expect are refused (host_ok). Plain forms, no script. Standard library only (plus pagekit for the look).
"""
import hmac
import http.cookies
import ipaddress
import json
import os
import re
import secrets
import ssl
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zoneinfo

import mediaserver
import pagekit as pk
from pagekit import esc

FILE = "settings.json"
STEPS = ("server", "libraries", "arr", "folders", "claude", "options", "advanced", "review")
TITLES = {"server": "Your media server", "libraries": "Your libraries", "arr": "Radarr and Sonarr",
          "folders": "Folders", "claude": "Who decides", "options": "Options", "advanced": "Advanced",
          "review": "Check and save"}
# kind: (class, settings prefix, name of the secret, default port, where to find the secret)
KINDS = {
    "plex": (mediaserver.Plex, "PLEX", "TOKEN", 32400,
             "Plex token: open any title in Plex Web, choose Get Info, then View XML. The token is the last "
             "part of that page's address, after <code>X-Plex-Token=</code>."),
    "jellyfin": (mediaserver.Jellyfin, "JELLYFIN", "API_KEY", 8096,
                 "Jellyfin API key: Dashboard, then API Keys, then the plus button."),
    "emby": (mediaserver.Emby, "EMBY", "API_KEY", 8096,
             "Emby API key: Settings, then API Keys, then New API Key."),
}
LIBS = (("MOVIES_LIBRARY", "Movies (everything)"), ("KIDS_MOVIES_LIBRARY", "Kids movies"),
        ("TV_LIBRARY", "TV shows (everything)"), ("KIDS_TV_LIBRARY", "Kids TV"))
ARRS = (("radarr", "Radarr", "MOVIES", "movies", 7878), ("sonarr", "Sonarr", "TV", "TV shows", 8989))
# The advanced step. Checks that change things on the server: (setting, label, hint).
# Each check and limit ends with what it needs to do anything (see works): the pages show and save it only there.
CHECKS = (("MATCH_FIX", "Wrong matches", "Compares each title's match with Radarr and Sonarr and fixes the ones that differ.", "arr"),
          ("LOGO_CHECK", "Wrong title logos", "Replaces a title logo that is in another language or belongs to another title.", "claude"))
CHECK_MODES = (("preview", "Preview: list them in the log, change nothing"), ("live", "Live: fix them"), ("off", "Off"))
# Limits: (setting, label, hint, Curator's default, lowest, highest, what it needs)
LIMITS = (
    ("MAX_CALLS_PER_RUN", "Titles sent to Claude per night, at most", "The rest wait for the next night.", 600, 1, 100000, "model"),
    ("MAX_MOVES_PER_RUN", "Moves per night, at most", "A night that wants more moves stops and tells you.", 20, 0, 10000, "arr"),
    ("MAX_MATCH_FIXES_PER_RUN", "Match fixes per night, at most", "", 10, 0, 10000, "arr"),
    ("MAX_LOGO_FIXES_PER_RUN", "Logo fixes per night, at most", "", 20, 0, 10000, "claude"),
    ("SWEEP_MINUTES", "Minutes between leak sweeps", "The sweep hides kids titles that show up in the main library "
     "between nightly runs. 0 turns it off.", 30, 0, 1440, "plex"),
    ("WATCH_DAYS", "Days of watch history for Most Watched", "Needs Tautulli.", 90, 1, 3650, "plex"),
)


def works(w, needs):
    """Whether a setting that needs `needs` does anything in this setup, so the page shows and saves it:
    None (always), "plex", "model" (Claude or another model, not the Simple rules), "claude", "arr" (Radarr or
    Sonarr set up) or "email" (the email settings, which are not on these pages, are all there). test_firstrun
    tries every server and choice, so a setting shown where it does nothing fails."""
    judge = w.val("JUDGE", "claude")
    return {None: True, "plex": w.kind == "plex", "model": judge in ("claude", "llm"), "claude": judge == "claude",
            "arr": any(w.val(f"{name.upper()}_URL") for name, *_ in ARRS),
            "email": all(w.env.get(k) for k in ("SMTP_HOST", "SMTP_USER", "SMTP_PASS", "REPORT_TO"))}[needs]


# What a container gives when nobody chose a time zone: the example Compose files' Etc/UTC, or no TZ at all. Typed
# on the page, UTC is an answer like any other; only given by the container, it isn't, so the nightly run never
# lands at 02:15 UTC (the evening in the Americas) without someone choosing it.
UTC_NAMES = frozenset({"", "UTC", "Etc/UTC", "UCT", "Etc/UCT", "GMT", "Etc/GMT", "Universal", "Etc/Universal",
                       "Zulu", "Etc/Zulu"})


def tz_unpicked(w):
    """True while no time zone has been chosen: the page saved none, and the container's is UTC or unset."""
    return "TZ" not in w.v and w.env.get("TZ", "") in UTC_NAMES


def has_model(w):
    """Who writes parent tips and reads TMDb keywords: "Claude", "Your model", or "" for the Simple rules."""
    return {"claude": "Claude", "llm": "Your model"}.get(w.val("JUDGE", "claude"), "") if works(w, "model") else ""


def checks(w):
    return [c for c in CHECKS if works(w, c[3])]


def limits(w):
    return [lim for lim in LIMITS if works(w, lim[6])]
AGE_MODES = (("preview", "Preview: list them, change nothing"), ("live", "Live: label the titles"))
SKIPS = ("arr", "options", "advanced")      # the steps with a Skip button: nothing on them has to be answered
SKIP = '<button name="skip" value="1" formnovalidate>Skip this step</button>'
# Where each step and setting is explained in the public guides: (file, heading anchor). The links open in a
# new tab; the page itself fetches nothing from there. test_firstrun checks each one against the guides.
DOCS = "https://github.com/plainthreatlabs/curator/blob/main/"
GUIDES = {
    "server": ("docs/setup-page.md", "1-your-media-server"), "libraries": ("docs/setup-page.md", "2-your-libraries"),
    "arr": ("docs/setup-page.md", "3-radarr-and-sonarr"), "folders": ("docs/setup-page.md", "4-folders"),
    "claude": ("docs/setup-page.md", "5-who-decides"), "options": ("docs/setup-page.md", "6-options"),
    "advanced": ("docs/setup-page.md", "7-advanced"), "review": ("docs/setup-page.md", "8-check-and-save"),
    "layout": ("README.md", "folder-layout"), "judge": ("README.md", "who-decides"),
    "password": ("README.md", "the-decide-page"), "notes": ("docs/features.md", "parent-tips"),
    "ages": ("docs/age-groups.md", ""), "tautulli": ("docs/features.md", "most-watched-collections"),
    "MATCH_FIX": ("docs/features.md", "match-check"), "LOGO_CHECK": ("docs/features.md", "logo-check"),
    "AGE_LABELS": ("docs/age-groups.md", "turn-it-on"), "SWEEP_MINUTES": ("docs/features.md", "the-leak-sweep"),
    "WATCH_DAYS": ("docs/features.md", "most-watched-collections"), "email": ("docs/features.md", "the-weekly-email"),
    "live": ("docs/going-live.md", ""), "cert": ("docs/troubleshooting.md", "curator-doesnt-trust-its-certificate"),
    "unwritable": ("docs/troubleshooting.md", "curators-data-folder-isnt-writable"),
    # what to do on the server that was picked
    **{f"ages-{k}": ("docs/age-groups.md", k) for k in KINDS},
    **{f"child-{k}": ("docs/child-accounts.md", k) for k in KINDS},
}
# A made-up tip, the way the judge writes one, for the pages that say what a tip is
TIP_EXAMPLE = ("A bright animated pirate adventure with songs and slapstick sword fights. A loud, dark storm at sea "
               "comes about an hour in, so a little one may want you close for that part.")
GUIDE_TEXT = {"password": "About the page login", "notes": "About parent tips", "ages": "About age groups",
              "tautulli": "About Most Watched", "MATCH_FIX": "About the match check", "LOGO_CHECK": "About the logo check",
              "AGE_LABELS": "Turning age labels on", "SWEEP_MINUTES": "About the leak sweep",
              "WATCH_DAYS": "About Most Watched"}
# The server's own help pages, for the hints that depend on the server that was picked. Where a server has no
# page of its own for something, the hint's words have to do.
HELP = {
    "plex": {"key": "https://support.plex.tv/articles/204059436-finding-an-authentication-token-x-plex-token/",
             "library": "https://support.plex.tv/articles/200288926-creating-libraries/"},
    "jellyfin": {"library": "https://jellyfin.org/docs/general/server/libraries/"},
    "emby": {"library": "https://emby.media/support/articles/Library-Setup.html"},
}


def link(url, text):
    """A link that opens in a new tab (the answers typed so far stay) and never hands this page to the other one."""
    return f' <a class="doc" href="{esc(url)}" target="_blank" rel="noopener noreferrer">{esc(text)}</a>'


def guide(key, text=""):
    """A link to the guide for one step or setting, to put after its hint. Each link says where it goes (a screen
    reader lists links by their words), so a setting without its own words gets them from GUIDE_TEXT."""
    page, anchor = GUIDES[key]
    return link(f'{DOCS}{page}{"#" + anchor if anchor else ""}', text or GUIDE_TEXT.get(key, "Guide"))


def helplink(kind, what, text):
    """A link to the picked server's own help page about `what` ("" where it has none)."""
    url = HELP.get(kind, {}).get(what)
    return link(url, text) if url else ""


def age_groups(text):
    """AGE_GROUPS ("4, 7, 10") as a sorted list of ages; [] when empty. ValueError says what is wrong with it."""
    parts = [p for p in re.split(r"[,\s]+", text or "") if p]
    if not all(p.isdigit() and 1 <= int(p) <= 17 for p in parts):
        raise ValueError("The age groups are ages from 1 to 17 with commas between them, like 4, 7, 10.")
    groups = sorted({int(p) for p in parts})
    if len(groups) > 6:
        raise ValueError("Use at most 6 age groups.")
    return groups


DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")


# Curator's mark: a C sheltering a small dot. Served as the favicon and drawn beside every page title.
LOGO = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="14" fill="#1c1c1a"/>'
        '<circle cx="32" cy="32" r="17" fill="none" stroke="#f7f5ef" stroke-width="7" stroke-linecap="round" '
        'stroke-dasharray="76 30.8" transform="rotate(52 32 32)"/><circle cx="35" cy="32" r="5.5" fill="#f2a93b"/></svg>')
BRAND_CSS = ('h1::before{content:"";display:inline-block;width:1.3em;height:1.3em;margin-right:.42em;vertical-align:-.3em;'
             'border-radius:22%;box-shadow:0 0 0 1px #4a5560;'   # a ring: the dark mark sits on the dark top panel
             f'background:url("data:image/svg+xml,{urllib.parse.quote(LOGO)}") center/contain no-repeat}}')
ICON_HEADERS = {"Cache-Control": "public, max-age=86400"}


class Problem(Exception):
    """Something the person can fix; its text is shown on the page."""


# ---------------------------------------------------------------- saved settings

def saved(data_dir):
    """The settings the setup page saved ({} if it never ran or the file can't be read)."""
    try:
        with open(os.path.join(data_dir, FILE), encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    data = {str(k): str(v) for k, v in data.items()}
    if "PAGE_PASSWORD" in data:
        # Before 1.1.1 the page password was saved as typed. Keep only its hash from now on. If the file
        # can't be rewritten here, the hash is still the one in use, and the next save writes it.
        plain = data.pop("PAGE_PASSWORD")
        if plain:
            data["PAGE_PASSWORD_HASH"] = pk.hash_password(plain)
        try:
            write(data_dir, data)
        except OSError as e:
            if not _told_unconverted:
                _told_unconverted.append(1)
                print(f"settings.json still holds the page password as typed and can't be rewritten ({e}); "
                      "it is checked by its hash all the same. Make the data folder writable to clear it.", flush=True)
    return data


_told_unconverted = []      # said once per start, however often saved() runs


def write(data_dir, values):
    """Save the settings, readable only by the user Curator runs as (they include keys). On a Windows folder
    under Docker Desktop the mode is ignored and the folder's own Windows permissions apply."""
    path = os.path.join(data_dir, FILE)
    fd = os.open(path + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(values, f, indent=1, sort_keys=True)
    os.chmod(path + ".tmp", 0o600)
    os.replace(path + ".tmp", path)


# Without a page password, the browser that just pressed Save stays signed in across the restart: a token made
# for its cookie is left here for the restarted Curator, which takes it once (take_handoff) and deletes the file. It
# is readable only by Curator's user, beside settings.json and its keys, so it opens nothing those don't.
HANDOFF, HANDOFF_SECONDS = ".page-handoff", 600


def leave_handoff(data_dir):
    """A new token for the browser that saved, left for the restarted Curator. New, so it lets in only that
    browser: not others that entered this start's code, and not past the next restart. Written as write() does."""
    token, path = secrets.token_urlsafe(32), os.path.join(data_dir, HANDOFF)
    fd = os.open(path + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump({"token": token, "until": time.time() + HANDOFF_SECONDS}, f)
    os.chmod(path + ".tmp", 0o600)
    os.replace(path + ".tmp", path)
    return token


def take_handoff(data_dir):
    """The token left by the last Save, or None. The file goes either way, so a token is taken at most once, and
    one left by a restart that never came is no use ten minutes on."""
    path = os.path.join(data_dir, HANDOFF)
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        data = None
    try:
        os.remove(path)
    except OSError:
        pass
    if not isinstance(data, dict) or not isinstance(data.get("token"), str) or len(data["token"]) < 40:
        return None
    until = data.get("until")
    return data["token"] if isinstance(until, (int, float)) and time.time() < until else None


def writable(data_dir):
    try:
        os.makedirs(data_dir, exist_ok=True)
        probe = os.path.join(data_dir, ".write-test")
        with open(probe, "w"):
            pass
        os.remove(probe)
        return True
    except OSError:
        return False


# ---------------------------------------------------------------- checks

def clean_url(text, example):
    url = (text or "").strip()
    if url and "://" not in url:
        url = "http://" + url
    parts = urllib.parse.urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise Problem(f"Enter the address like <code>{esc(example)}</code>.")
    return url.rstrip("/")


# Sent as User-Agent on the model calls here and in curator.py: at least one model service turns away a client
# that only gives the Python library's name (Groq answered 403 to every call, 2026-12).
AGENT = "Curator (+https://github.com/plainthreatlabs/curator)"


def fetch(url, headers, timeout=10, data=None):
    """`data`: a body, which makes it a POST."""
    req = urllib.request.Request(url, data=data,
                                 headers={"Accept": "application/json", "User-Agent": AGENT, **headers})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read() or b"null")


def explain(e, what, url):
    """Why a test call failed, in words that say what to change."""
    if isinstance(e, urllib.error.HTTPError):
        if e.code in (401, 403):
            return f"{what} answered at {esc(url)} but refused the key. Check that all of it was copied."
        if e.code == 404:
            return f"Something answered at {esc(url)}, but it doesn't look like {what}. Check the address and port."
        return f"{what} answered at {esc(url)} with an error (HTTP {e.code}). Try again in a moment."
    tls = getattr(e, "reason", e)   # urllib wraps a failed handshake in URLError
    if isinstance(tls, ssl.SSLCertVerificationError):
        said = (f"{what} answered at {esc(url)}, but Curator doesn't trust its certificate "
                f"({esc((getattr(tls, 'verify_message', '') or 'it could not be checked').rstrip('.'))}). ")
        if what == "Plex":      # the usual case: Plex's own certificate is for its plex.direct name, never an IP
            return (said + "Plex's own certificate fits only its <code>plex.direct</code> name, not an IP address "
                    "or a name of yours, so on your home network start the address with <code>http://</code> "
                    "instead, for example <code>http://192.0.2.10:32400</code>." + guide("cert", "More"))
        return (said + "If you made the certificate yourself, give Curator its file with <code>CA_FILE</code>. "
                "If it was made for another name, use that name in the address." + guide("cert", "How"))
    if isinstance(tls, ssl.SSLError):
        return (f"Couldn't make a secure connection to {esc(url)}. If you open it with <code>http://</code> in a "
                "browser, start the address with <code>http://</code> here too.")
    if isinstance(e, OSError):      # unreachable, refused, timed out, unknown name
        return (f"Couldn't reach {esc(url)}. Check the address and port. Inside the container, "
                "<code>localhost</code> is the container itself, so use the server's address on your network. "
                "On Docker Desktop (Windows or Mac), a server on the same computer is "
                "<code>host.docker.internal</code>.")
    return f"Something answered at {esc(url)}, but not the way {what} does. Check the address and port."


def check_server(kind, url, key):
    """The server's library names, sorted. Raises Problem with the reason when it can't be read."""
    cls = KINDS[kind][0]
    server = cls(url, key)
    server.tries, server.timeout = 1, 10        # a typo should answer in seconds, not after the nightly retries
    try:
        return sorted(server.libraries(), key=str.lower)
    except Exception as e:
        raise Problem(explain(e, cls.name, url)) from None


# "Sign in with Plex" on the server step, so nobody has to dig the token out of Plex Web's XML view. It is the
# sign-in every Plex app uses: Curator gets a code from plex.tv, the person signs in on Plex's own page in their
# browser, and Curator then fetches the token that sign-in made. Curator never sees the password; the token shows
# in Plex under Authorized Devices as "Curator", where it can be taken back. Nothing goes to plex.tv until the
# button is pressed.
PLEX_TV = "https://plex.tv/api/v2"
PLEX_ID = re.compile(r"[A-Za-z0-9]{4,64}")              # plex.tv's codes; also what goes into the link
PLEX_TOKEN = re.compile(r"[A-Za-z0-9_-]{10,200}")


def plex_pin(client):
    """A new sign-in code from plex.tv: (id, code)."""
    try:
        pin = fetch(f"{PLEX_TV}/pins?strong=true", {"X-Plex-Product": "Curator", "X-Plex-Client-Identifier": client},
                    data=b"")
        pin_id, code = int(pin["id"]), str(pin["code"])
    except Exception:
        raise Problem("Couldn't reach plex.tv to sign in. Try again in a moment, or enter the token below "
                      "instead.") from None
    if not PLEX_ID.fullmatch(code):
        raise Problem("plex.tv gave an answer Curator doesn't understand. Enter the token below instead.")
    return pin_id, code


class Expired(Problem):
    """The Plex sign-in code is gone: the next Test and continue goes on without it."""


def plex_token(client, pin_id):
    """The token the sign-in for `pin_id` made, or None while it hasn't happened yet."""
    try:
        pin = fetch(f"{PLEX_TV}/pins/{int(pin_id)}", {"X-Plex-Client-Identifier": client})
    except urllib.error.HTTPError as e:
        if e.code == 404:
            raise Expired("The Plex sign-in ran out of time. Press Sign in with Plex again, or enter the "
                          "token.") from None
        raise Problem(f"plex.tv answered with an error (HTTP {e.code}). Try again in a moment.") from None
    except Exception:
        raise Problem("Couldn't reach plex.tv to finish the sign-in. Try again in a moment.") from None
    token = (pin or {}).get("authToken") if isinstance(pin, dict) else None
    return token if isinstance(token, str) and PLEX_TOKEN.fullmatch(token) else None


def plex_link(client, code):
    """Plex's own sign-in page for `code`, opened in the person's browser."""
    return "https://app.plex.tv/auth#?" + urllib.parse.urlencode(
        {"clientID": client, "code": code, "context[device][product]": "Curator"})


def check_arr(label, url, key):
    """Radarr's or Sonarr's root folders, as it sees them."""
    try:
        return sorted({str(r["path"]).rstrip("/") or "/" for r in fetch(f"{url}/api/v3/rootfolder", {"X-Api-Key": key})})
    except Exception as e:
        raise Problem(explain(e, label, url)) from None


def check_folder(url, key, path):
    """Whether Radarr or Sonarr sees `path` as a folder: True, False, or None when it can't be told (an older
    version, an error). The kids folder is often no root folder of its own (on Plex it sits inside the main one),
    so it is looked up by name in its parent's listing. Its own `filesystem/type` says "folder" for any path."""
    parent, _, name = path.rstrip("/").rpartition("/")
    if not path.startswith("/") or name.startswith("."):
        return None     # a Windows path (D:\...), or a hidden folder the listing leaves out: not told apart here
    try:
        listing = fetch(f"{url}/api/v3/filesystem?includeFiles=false&path=" + urllib.parse.quote(f"{parent}/"),
                        {"X-Api-Key": key})
        return any(str(d.get("name")) == name for d in listing.get("directories") or [] if d.get("type") == "folder")
    except Exception:       # the step goes on unchecked, as before this check was added
        return None


# The free choice that needs nothing comes first, and a new setup starts on it (first_judge).
JUDGES = {"rules": "Simple: ratings and genres decide (free, nothing to set up)",
          "llm": "A free AI service, or a model on your own machine",
          "claude": "Claude (best judgement; needs an Anthropic API key and costs a little)"}
MIDDLES = (("ask", "Ask me: they wait on Curator's page until I choose"),
           ("kids", "Count them as kids"), ("not-kids", "Keep them out of kids"))
# The rules' tick boxes. The ones ticked on a new setup are Curator's own defaults (RULES_KIDS_RATINGS,
# RULES_KIDS_GENRES); ratings from another country's system go in the field under the boxes.
RATINGS = ("G", "TV-Y", "TV-G", "TV-Y7", "TV-Y7-FV", "PG", "TV-PG")
GENRES = ("Animation", "Family", "Children", "Kids")
RULES_DEFAULTS = {"RULES_KIDS_RATINGS": "G,TV-Y,TV-Y7,TV-Y7-FV,TV-G", "RULES_KIDS_GENRES": "Animation,Family,Children,Kids"}
# Services for "a model" that only need a key: (name, address, the model offered when none is typed, where the
# key is made, what to know). "own" is any other OpenAI-format address, typed in. Addresses, models and terms
# are from each service's documentation (checked 2026-12); the model can always be typed over.
SERVICES = {
    "gemini": ("Google Gemini (free tier)", "https://generativelanguage.googleapis.com/v1beta/openai",
               "gemini-3.5-flash-lite", "https://aistudio.google.com/apikey",
               "Free with a Google account. On the free tier Google uses what it is sent to improve its products."),
    "groq": ("Groq (free plan)", "https://api.groq.com/openai/v1", "openai/gpt-oss-20b", "https://console.groq.com/keys",
             "Free with an account, with a limit on titles per day."),
    "openrouter": ("OpenRouter (free models)", "https://openrouter.ai/api/v1", "openrouter/free",
                   "https://openrouter.ai/settings/keys",
                   "Free with an account, but only about 50 titles a day, so a big library takes many nights."),
    "own": ("My own: Ollama, LM Studio or another address", "", "", "", ""),
}
HOSTED = {s[1]: k for k, s in SERVICES.items() if s[1]}     # address -> service


def service_of(url):
    """Which service an address belongs to; a new setup (no address yet) starts on the first free one."""
    return HOSTED.get(url, "own") if url else next(iter(SERVICES))


def listed(text, most=20, longest=30):
    """A comma-separated answer as a list without repeats; Problem when it is too long to be ratings or genres."""
    items = list(dict.fromkeys(" ".join(p.split()) for p in (text or "").split(",") if p.strip()))
    if len(items) > most or any(len(i) > longest for i in items):
        raise Problem(f"Give at most {most} names with commas between them, each up to {longest} letters.")
    return items


def rules_now(w, form):
    """The kids ratings and genres to show or save, as (ticked or typed ratings, the same for genres): from the
    posted tick boxes when the form has them, else what is saved or set, else Curator's defaults."""
    out = []
    for key, boxes, prefix, more in (("RULES_KIDS_RATINGS", RATINGS, "r_", "more_ratings"),
                                     ("RULES_KIDS_GENRES", GENRES, "g_", "more_genres")):
        if form.get("rules_boxes"):
            out.append(list(dict.fromkeys([b for b in boxes if form.get(prefix + b)] + listed(form.get(more)))))
        else:
            out.append(listed(w.val(key, RULES_DEFAULTS[key]), most=1000, longest=1000))
    return out


def first_judge(w):
    """What the "who decides" step shows before it is answered: the saved or set choice; else the one a key
    or address in the environment points at; else the free rules."""
    return w.val("JUDGE") or ("claude" if w.env.get("ANTHROPIC_API_KEY") else "llm" if w.env.get("LLM_URL") else "rules")


def check_claude(key, model):
    """Asks Anthropic about the model with this key: free, and it proves the key works."""
    try:
        fetch(f"https://api.anthropic.com/v1/models/{urllib.parse.quote(model)}",
              {"x-api-key": key, "anthropic-version": "2023-06-01"})
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            raise Problem("Anthropic refused that API key. Check that all of it was copied.") from None
        if e.code == 404:
            raise Problem(f"The key works, but it can't use the model <code>{esc(model)}</code>.") from None
        raise Problem(f"Anthropic answered with an error (HTTP {e.code}). Try again in a moment.") from None
    except Exception:
        raise Problem("Couldn't reach api.anthropic.com to test the key. Check the container's internet "
                      "access, or leave the key empty for now and add it later.") from None


def check_gateway(url, key):
    """Asks an address that speaks the Anthropic API (CLAUDE_URL) for its models: proves it answers, and takes the key."""
    try:
        fetch(f"{url}/v1/models", {"x-api-key": key or "none", "anthropic-version": "2023-06-01"})
    except Exception as e:
        raise Problem(explain(e, "a Claude address", url)) from None


def check_llm(url, model, key=""):
    """Asks an OpenAI-compatible service (Gemini, Groq, Ollama, ...) for its models and looks for this one."""
    auth = {"Authorization": f"Bearer {key}"} if key else {}
    try:
        got = fetch(url + "/models", auth)
        if HOSTED.get(url) == "openrouter":     # its model list is open to anyone, so that call says nothing about the key
            fetch(url + "/key", auth)
    except (urllib.error.URLError, OSError, ValueError) as e:
        if url in HOSTED and isinstance(e, urllib.error.HTTPError) and e.code == 400:   # Gemini's answer to a wrong key
            e.code = 401
        raise Problem(explain(e, "a model service", url) + ("" if url in HOSTED else
                      " For Ollama the address ends in <code>/v1</code>, "
                      "like <code>http://ollama.example.com:11434/v1</code>.")) from None
    names = sorted(m.get("id", "") for m in (got.get("data") if isinstance(got, dict) else None) or [] if isinstance(m, dict))
    # Some services list a model as "models/<name>" and still take the bare name in a request.
    if names and model not in names and f"models/{model}" not in names:
        raise Problem(f"The service at {esc(url)} doesn't have a model named <code>{esc(model)}</code>. It has: "
                      + ", ".join(f"<code>{esc(n)}</code>" for n in names[:12]) + ".")


def check_tmdb(key):
    """Asks TMDb for its configuration with this (v3) key."""
    try:
        fetch(f"https://api.themoviedb.org/3/configuration?api_key={urllib.parse.quote(key)}", {})
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            raise Problem("TMDb refused that key. It has to be the short <b>API Key</b> (v3), not the long "
                          "read access token.") from None
        raise Problem(f"TMDb answered with an error (HTTP {e.code}). Try again in a moment.") from None
    except Exception:
        raise Problem("Couldn't reach api.themoviedb.org to test the key. Leave it empty for now and add it "
                      "later.") from None


def check_tautulli(url, key):
    try:
        d = fetch(f"{url}/api/v2?apikey={urllib.parse.quote(key)}&cmd=get_tautulli_info", {})
        ok = d["response"]["result"] == "success"
    except Exception as e:
        raise Problem(explain(e, "Tautulli", url)) from None
    if not ok:
        raise Problem(f"Tautulli answered at {esc(url)} but refused the key. Check that all of it was copied.")


def guess(names):
    """Which library is which, going by the usual names. "" where nothing fits."""
    def pick(kids, words):
        for n in names:
            low = n.lower()
            if any(w in low for w in ("kid", "child", "famil")) == kids and any(w in low for w in words):
                return n
        return ""
    movie, tv = ("movie", "film"), ("tv", "show", "series")
    return {"MOVIES_LIBRARY": pick(False, movie), "KIDS_MOVIES_LIBRARY": pick(True, movie),
            "TV_LIBRARY": pick(False, tv), "KIDS_TV_LIBRARY": pick(True, tv)}


def suggest(roots, kind):
    """(main folder, kids folder) to offer first: a root folder with "kid" in its name is the kids one; failing
    that, on Plex, _Kids inside the main folder."""
    kid = next((r for r in roots if "kid" in r.lower()), "")
    main = next((r for r in roots if r != kid and not (kid and r.startswith(kid + "/"))), "")
    return main, kid or (f"{main}/_Kids" if main and kind == "plex" else "")


# ---------------------------------------------------------------- the steps

class Wizard:
    """The answers so far, and one method per step. A step takes the posted form, checks it (raising Problem),
    stores what it learned and returns the next step."""

    def __init__(self, data_dir, model, env=None, settings=False):
        self.data_dir, self.model = data_dir, model
        self.env = env or {}    # the settings Curator runs with now: what a field shows before it is answered
        self.settings = settings            # the Settings page of a running Curator, not the first setup
        self.menu = ""          # Curator's row of page links above a Settings page (Flow sets it)
        self.home, self.prefix = ("/settings", "/settings") if settings else ("/", "/setup")
        self.v = {}             # the settings that will be saved
        self.kind = ""
        self.libraries = []     # library names on the server
        self.roots = {}         # "radarr" / "sonarr": the root folders it has
        self.done = set()
        # Sign in with Plex: this setup's name to plex.tv, the code being signed in with, the token it made
        self.plex_client, self.plex_pin, self.plex_signed = secrets.token_hex(16), None, ""

    @classmethod
    def reopen(cls, data_dir, model, env):
        """The wizard with the saved answers, for the Settings page. Every step whose address still answers
        counts as done; the first that doesn't is where the page opens."""
        w = cls(data_dir, model, env, settings=True)
        w.v = saved(data_dir)
        w.kind = w.v.get("MEDIA_SERVER") or next((k for k, c in KINDS.items() if w.v.get(f"{c[1]}_URL")), "")
        try:
            if w.kind not in KINDS:
                raise Problem("no server")
            w.refresh_libraries()
            w.done.add("server")
            if all(w.v.get(k) in w.libraries for k, _ in LIBS):
                w.done.add("libraries")
            for name, label, _, _, _ in ARRS:
                if w.v.get(f"{name.upper()}_URL"):
                    w.roots[name] = check_arr(label, w.v[f"{name.upper()}_URL"], w.v.get(f"{name.upper()}_KEY", ""))
            w.done.add("arr")
            if all(w.v.get(f"{p}_ROOT") in w.roots[name] and w.v.get(f"KIDS_{p}_ROOT")
                   for name, _, p, _, _ in ARRS if name in w.roots):
                w.done.add("folders")
            w.done |= {"claude", "options", "advanced"}
        except Problem:
            w.roots = {n: r for n, r in w.roots.items() if "arr" in w.done}
        return w

    def val(self, key, default=""):
        """What a field shows: the answer given here, else what Curator runs with now, else the default."""
        return self.v.get(key, self.env.get(key, default))

    def server(self, form):
        kind = form.get("kind", "")
        if kind not in KINDS:
            raise Problem("Choose which media server you use.")
        cls, prefix, secret, port, _ = KINDS[kind]
        url = clean_url(form.get("url"), f"http://{kind}.example.com:{port}")
        key = form.get("key", "").strip() or (self.plex_signed_in() if kind == "plex" else "")
        key = key or (self.v.get(f"{prefix}_{secret}", "") if kind == self.kind else "")
        if not key:
            raise Problem(f"Enter the {cls.name} {'token' if secret == 'TOKEN' else 'API key'}.")
        names = check_server(kind, url, key)
        if not names:
            raise Problem(f"{cls.name} answered, but it has no libraries yet. Add your libraries there first.")
        for _, p, s, _, _ in KINDS.values():
            self.v.pop(f"{p}_URL", None)
            self.v.pop(f"{p}_{s}", None)
        self.v.update({f"{prefix}_URL": url, f"{prefix}_{secret}": key, "MEDIA_SERVER": kind})
        self.kind, self.libraries = kind, names
        for k, g in guess(names).items():
            if self.v.get(k) not in names:
                self.v[k] = g
        self.done.add("server")
        return "libraries"

    def plex_start(self):
        self.plex_pin, self.plex_signed = plex_pin(self.plex_client), ""

    def plex_signed_in(self):
        """The token from Sign in with Plex, once the person has signed in on Plex's page; "" when it wasn't used."""
        if self.plex_pin and not self.plex_signed:
            try:
                token = plex_token(self.plex_client, self.plex_pin[0])
            except Expired:
                self.plex_pin = None    # so the saved or a typed token works again
                raise
            if not token:
                raise Problem("Plex hasn't seen the sign-in yet. Finish it on Plex's page (the link below), then "
                              "press Test and continue again.")
            self.plex_signed, self.plex_pin = token, None
        return self.plex_signed

    def refresh_libraries(self):
        _, prefix, secret, _, _ = KINDS[self.kind]
        self.libraries = check_server(self.kind, self.v[f"{prefix}_URL"], self.v[f"{prefix}_{secret}"])

    def libraries_step(self, form):
        chosen = {k: form.get(k, "") for k, _ in LIBS}
        if any(c not in self.libraries for c in chosen.values()):
            raise Problem("Choose a library for each of the four.")
        if len(set(chosen.values())) < 4:
            raise Problem("Each of the four has to be a different library. Curator moves titles between the main "
                          "library and its kids library, so they can't be the same one.")
        self.v.update(chosen)
        self.done.add("libraries")
        return "arr"

    def arr(self, form):
        found = {}
        for name, label, _, _, port in ARRS:
            up = name.upper()
            raw = form.get(f"{name}_url", "").strip()
            if not raw:
                continue
            url = clean_url(raw, f"http://{name}.example.com:{port}")
            key = form.get(f"{name}_key", "").strip() or self.v.get(f"{up}_KEY", "")
            if not key:
                raise Problem(f"Enter the {label} API key ({label}: Settings, General), or empty its address to skip it.")
            roots = check_arr(label, url, key)
            if not roots:
                raise Problem(f"{label} has no root folder yet. Add your library folder in {label} under Settings, "
                              f"Media Management, Root Folders, then press Test and continue again. To set {label} "
                              "up later, empty its address.")
            found[name] = (url, key, roots)
        for name, _, p, _, _ in ARRS:
            up = name.upper()
            if name not in found or self.v.get(f"{p}_ROOT") not in found[name][2]:
                self.v.pop(f"{p}_ROOT", None)
                self.v.pop(f"KIDS_{p}_ROOT", None)
            if name not in found:
                self.v.pop(f"{up}_URL", None)
                self.v.pop(f"{up}_KEY", None)
            if name in found:
                self.v[f"{up}_URL"], self.v[f"{up}_KEY"] = found[name][:2]
        self.roots = {name: f[2] for name, f in found.items()}
        self.done.add("arr")
        self.done.discard("folders")
        return "folders" if self.roots else "claude"

    def folders(self, form):
        chosen = {}
        for name, label, p, what, _ in ARRS:
            if name not in self.roots:
                continue
            main, kids = form.get(f"{p}_ROOT", ""), form.get(f"KIDS_{p}_ROOT", "").strip()
            kids = kids.rstrip("/") if len(kids) > 1 else kids
            if main not in self.roots[name] or not kids:
                raise Problem(f"Choose the main folder and give the kids folder for {what}.")
            if main == kids:
                raise Problem(f"The main folder and the kids folder for {what} have to be different.")
            if self.kind != "plex" and kids.startswith(main + "/"):
                raise Problem(f"On {KINDS[self.kind][0].name} the kids folder has to sit beside the main folder, not "
                              f"inside it, or its titles show in both libraries. Give another folder for {what}.")
            # A typo here would only show at the first live run, as titles moved to a folder no library reads.
            if check_folder(self.v[f"{name.upper()}_URL"], self.v.get(f"{name.upper()}_KEY", ""), kids) is False:
                raise Problem(f"{label} can't see <code>{esc(kids)}</code>. Make the folder first (it can be empty), "
                              f"and give it as {label} sees it, like <code>{esc(main)}</code>: {label}'s paths can "
                              "differ from your media server's.")
            chosen[f"{p}_ROOT"], chosen[f"KIDS_{p}_ROOT"] = main, kids
        self.v.update(chosen)
        self.done.add("folders")
        return "claude"

    def claude(self, form):
        judge = form.get("judge") or self.val("JUDGE", "claude")
        if judge not in JUDGES:
            raise Problem("Choose who decides.")
        audience = " ".join(form.get("audience", "").split())[:200]
        if judge == "llm":
            service = form.get("llm_service") or "own"
            if service not in SERVICES:
                raise Problem("Choose the service.")
            name, fixed, offered, keys_at, _ = SERVICES[service]
            url = fixed or clean_url(form.get("llm_url", "") or self.val("LLM_URL"), "http://ollama.example.com:11434/v1")
            model = form.get("llm_model", "").strip() or offered or self.val("LLM_MODEL")
            if not model:
                raise Problem("Enter the model's name as the service lists it, like <code>llama3.2:3b</code>.")
            # A saved key goes only to the address it was saved for, never to a service picked later.
            key = form.get("llm_key", "").strip() or (self.v.get("LLM_KEY", "") if url == self.v.get("LLM_URL") else "")
            if fixed and not key:
                raise Problem(f"{esc(name.split(' (')[0])} needs a key. Make one at{link(keys_at, keys_at.split('//')[1])} "
                              "and paste it here.")
            check_llm(url, model, key)
            self.v.update({"LLM_URL": url, "LLM_MODEL": model})
            self.v.pop("LLM_KEY", None)
            if key:
                self.v["LLM_KEY"] = key
            self.v["LLM_FALLBACK"] = "off"
            if form.get("llm_fallback"):
                if not (form.get("key", "").strip() or self.val("ANTHROPIC_API_KEY")
                        or (form.get("gateway") and form.get("claude_url", "").strip())):
                    raise Problem("Claude can stand in only with an Anthropic API key. Paste one, or untick the box.")
                self.claude_key(form)
                self.v["LLM_FALLBACK"] = "claude"
        if judge == "rules":
            middle = form.get("middle") or self.val("RULES_MIDDLE", "ask")
            if middle not in dict(MIDDLES):
                raise Problem("Choose what happens to the titles in between.")
            if form.get("rules_boxes"):     # the page's tick boxes; a form without them changes neither list
                ratings, genres = rules_now(self, form)
                if not ratings or not genres:
                    raise Problem("Tick at least one kids rating and one kids genre, or the rules have nothing to go by.")
                self.v.update({"RULES_KIDS_RATINGS": ",".join(ratings), "RULES_KIDS_GENRES": ",".join(genres)})
            self.v["RULES_MIDDLE"] = middle
        self.v["JUDGE"] = judge
        if judge == "claude":
            self.claude_key(form)
        self.v["AUDIENCE"] = audience
        self.done.add("claude")
        return "options"

    def claude_key(self, form):
        """The Claude key (when one is pasted, after a check that it works) and the monthly budget, for Claude
        deciding or standing in for the model."""
        try:
            budget = float(form.get("budget", "").strip() or "1.00")
        except ValueError:
            budget = -1
        if not 0 < budget <= 1000:
            raise Problem("The monthly budget is an amount in US dollars, like 1.00.")
        key = form.get("key", "").strip()
        if key:
            check_claude(key, self.model)
            self.v["ANTHROPIC_API_KEY"] = key
        self.v["MONTHLY_BUDGET_USD"] = f"{budget:.2f}"
        if "claude_url" not in form:        # a form without the field changes nothing
            return
        # The address counts only while its tick box is ticked: unticking it removes the gateway, whatever the
        # hidden box still holds.
        url = form["claude_url"].strip() if form.get("gateway") else ""
        if not url:
            self.v.update({"CLAUDE_URL": "", "CLAUDE_URL_KEY": ""})
            return
        url = clean_url(url, "http://gateway.example.com:8000")
        # A saved key goes only to the address it was saved for, never to one typed later.
        gkey = form.get("claude_url_key", "").strip() or (self.v.get("CLAUDE_URL_KEY", "") if url == self.v.get("CLAUDE_URL") else "")
        check_gateway(url, gkey)
        self.v.update({"CLAUDE_URL": url, "CLAUDE_URL_KEY": gkey})

    def options(self, form):
        tz = form.get("tz", "").strip()
        if not tz and tz_unpicked(self):
            raise Problem("Choose your time zone: start typing a city, like <code>America/Chicago</code> or "
                          "<code>Europe/Berlin</code>. Type <code>UTC</code> to keep UTC.")
        tz = tz or self.val("TZ") or "UTC"
        try:
            zoneinfo.ZoneInfo(tz)
        except Exception:
            raise Problem(f"<code>{esc(tz)}</code> isn't a time zone name. Use one like "
                          "<code>America/Chicago</code> or <code>Europe/Berlin</code>, or UTC.") from None
        at = re.fullmatch(r"(\d{1,2}):(\d{2})", form.get("run_at", "").strip() or "02:15")
        if not at or int(at[1]) > 23 or int(at[2]) > 59:
            raise Problem("The run time is hours and minutes on the 24-hour clock, like 02:15.")
        password = "" if form.get("password_off") else form.get("password", "")     # removing it: the boxes don't count
        if password and len(password) < 10:
            raise Problem("Make the page password at least 10 characters long.")
        if not form.get("password_off") and password != form.get("password2", ""):
            raise Problem("The two passwords differ. Type the same password in both boxes.")
        try:
            groups = age_groups(form.get("age_groups", ""))
        except ValueError as e:
            raise Problem(str(e)) from None
        tmdb = self.v.get("TMDB_KEY", "")
        if has_model(self):             # the field is shown only then; a value sent anyway changes nothing
            tmdb = form.get("tmdb", "").strip() or ("" if form.get("tmdb_off") else tmdb)
        if has_model(self) and form.get("tmdb", "").strip():
            check_tmdb(tmdb)
        url = key = ""
        if self.kind == "plex" and form.get("tautulli_url", "").strip():
            url = clean_url(form.get("tautulli_url"), "http://tautulli.example.com:8181")
            key = form.get("tautulli_key", "").strip() or self.v.get("TAUTULLI_KEY", "")
            if not key:
                raise Problem("Enter the Tautulli API key (Tautulli: Settings, Web Interface), or empty its address "
                              "to skip it.")
            check_tautulli(url, key)
        if form.get("password_off"):
            self.v.pop("PAGE_PASSWORD_HASH", None)
        elif password:
            self.v["PAGE_PASSWORD_HASH"] = pk.hash_password(password)
        self.v.update({"TZ": tz, "RUN_AT": f"{int(at[1]):02d}:{at[2]}", "TMDB_KEY": tmdb,
                       "AGE_GROUPS": ",".join(map(str, groups)),
                       "PARENT_NOTES": "1" if form.get("notes") and has_model(self) else "0", "TAUTULLI_URL": url, "TAUTULLI_KEY": key})
        self.done.add("options")
        return "advanced"

    def advanced(self, form):
        chosen = {}
        for key, label, _, _ in checks(self):
            if form.get(key) not in dict(CHECK_MODES):
                raise Problem(f"Choose what to do about {label.lower()}.")
            chosen[key] = form[key]
        for key, label, _, default, low, high, _ in limits(self):
            text = form.get(key, "").strip() or str(default)
            if not text.isdigit() or not low <= int(text) <= high:
                raise Problem(f"&ldquo;{esc(label)}&rdquo; is a whole number from {low} to {high}.")
            chosen[key] = str(int(text))
        if works(self, "email"):
            chosen["REPORT_WEEKDAY"] = form.get("REPORT_WEEKDAY", "6")
            if chosen["REPORT_WEEKDAY"] not in map(str, range(7)):
                raise Problem("Choose the day for the weekly email.")
        labels = form.get("AGE_LABELS") or self.val("AGE_LABELS", "preview")
        if labels not in dict(AGE_MODES):
            raise Problem("Choose what to do about the age labels.")
        self.v.update(chosen, AGE_LABELS=labels)
        self.done.add("advanced")
        return "review"

    def skip(self, step):
        """Go on without answering an optional step. What is saved or set already stays, and nothing is tested."""
        if step not in SKIPS:
            raise Problem("This step needs an answer.")
        if not self.can_skip(step):
            raise Problem("Choose your time zone first. Then the rest of this step can stay as it is.")
        if step == "advanced":
            # Saved as shown, not left out: unset, Curator's own start for the two checks on Plex is live, and
            # the page promises preview.
            shown = ([(c[0], "preview") for c in checks(self)] + [(lim[0], str(lim[3])) for lim in limits(self)]
                     + ([("REPORT_WEEKDAY", "6")] if works(self, "email") else []))
            return self.advanced({k: self.val(k, default) for k, default in shown})
        self.done.add(step)
        return "advanced" if step == "options" else "folders" if self.roots and "folders" not in self.done else "claude"

    def can_skip(self, step):
        """Whether the step has a Skip button now: Options has none until a time zone is chosen."""
        return step in SKIPS and not (step == "options" and tz_unpicked(self))

    def ready(self):
        return {"server", "libraries"} <= self.done and ("folders" in self.done or not self.roots)

    def ready_to_save(self):
        return self.first_open() == "review"

    def save(self):
        if not self.ready():
            raise Problem("Finish the earlier steps first.")
        try:
            write(self.data_dir, {k: v for k, v in self.v.items() if v != ""})
        except OSError as e:
            raise Problem(f"Couldn't save the settings: {esc(e.strerror or type(e).__name__)}. {UNWRITABLE}") from None

    def first_open(self):
        """The first step that still needs an answer."""
        for s in STEPS:
            if s == "folders" and not self.roots:
                continue
            if s not in self.done:
                return s
        return "review"


UNWRITABLE = ("Curator's data folder isn't writable by the user Curator runs as. On Linux, run "
              "<code>sudo chown 911:911 data</code> next to the Compose file; on a NAS or Unraid, see the guide. "
              "Then reload this page. " + guide("unwritable", "How"))

# ---------------------------------------------------------------- the pages

CSS = """
form.s{background:#fff;border-radius:6px;padding:20px 22px;margin:0 0 20px}
.f{display:block;margin:0 0 16px}.f>span{display:block;font-weight:600;margin-bottom:4px}
.f input[type=text],.f input[type=password],.f select{font:inherit;width:100%;padding:9px 11px;border:1px solid #cbd2d8;
  border-radius:6px;background:#fff;color:inherit}
.f small,.hint{display:block;color:#5a646e;font-size:13.5px;margin-top:4px;line-height:1.5}
.pick{display:flex;gap:10px;flex-wrap:wrap;margin:0 0 16px}
.pick label{border:1px solid #cbd2d8;border-radius:6px;padding:9px 14px;cursor:pointer;background:#fff;font-weight:500}
.pick input{margin-right:6px}
.f.t>span{display:inline;font-weight:500}.f.t input{margin-right:6px}
.f input[type=text][list]{appearance:none}
h3.g{font-size:15px;margin:22px 0 12px;padding-top:16px;border-top:1px solid #e3e7ea}
form.s>h3.g:first-child{margin-top:0;padding-top:0;border-top:0}ul.sum li .hint a.doc{font-size:inherit}
.nav.steps{margin:0 0 8px;gap:2px}.nav.steps a,.nav.steps span{font-size:13.5px;padding:5px 10px}
.nav.steps span{color:#5a646e}.plate .nav.steps span{color:#7d8893}.plate .nav.steps{margin:16px 0 0}
.hint.lead{margin:0 0 16px}ul.sum+.hint.lead{margin-top:14px}.hint+.go{margin-top:16px}
.f>span .n{color:#5a646e;font-weight:400}form.s legend{font-size:inherit;margin:0 0 4px}
.go{display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin-top:4px}
.go button{padding:10px 18px;font-size:15px}
ul.sum{list-style:none;padding:0;margin:0}ul.sum li{padding:8px 0;border-top:1px solid #e3e7ea;display:flex;justify-content:space-between;gap:12px;
  align-items:baseline}ul.sum li>div{min-width:0;overflow-wrap:anywhere}ul.sum a{font-size:14px;flex:none;color:inherit}
ul.sum li:first-child{border-top:0}ul.sum span{color:#5a646e;display:block;font-size:13px}
h3{font-size:15px;margin:26px 0 2px;padding-top:14px;border-top:1px solid #e3e7ea}
.dg{text-align:right;font-size:13.5px;margin:-8px 0 8px}a.doc{color:inherit;white-space:nowrap}
div.k{margin:0 0 6px}
""" + BRAND_CSS
# Step 1 has a hint for each server (class k k-<kind>). Once a server is ticked, the others' hints go; with
# none ticked, or in a browser too old for :has(), all of them show, as they did before. No script needed.
KIND_CSS = "".join(f"form.s:has(input[name=kind][value={k}]:checked) .k:not(.k-{k}){{display:none}}" for k in KINDS)
CSS += KIND_CSS
# The same on the "who decides" step: only the part for the picked choice (class j j-<judge>) and, under "a
# model", only the picked service's fields and hint (class v v-<service>) stay on the page.
CSS += "".join(f"form.s:has(select[name=judge] option[value={k}]:checked) .j:not(.j-{k}){{display:none}}" for k in JUDGES)
CSS += "".join(f"form.s:has(select[name=llm_service] option[value={k}]:checked) .v:not(.v-{k}){{display:none}}" for k in SERVICES)
# Under "a model", Claude's key and budget show only once its tick box asks Claude to stand in.
CSS += ("form.s:has(select[name=judge] option[value=llm]:checked):not(:has(input[name=llm_fallback]:checked))"
        " .fb{display:none}")
GATEWAY_CSS = "form.s:not(:has(input[name=gateway]:checked)) .gw{display:none}"
CSS += GATEWAY_CSS
CSS += ".j .pick label{font-weight:400;padding:7px 12px}"


def field(label, name, value="", hint="", kind="text", placeholder="", more="", keep=False):
    """`keep`: a secret is saved already, so the box starts empty and leaving it so keeps the saved one. The label
    says so, where a placeholder would go when the box is typed in."""
    auto = "new-password" if kind == "password" else "off"      # keeps a browser from filling in its own
    note = ' <span class="n">(saved; leave empty to keep it)</span>' if keep else ""
    return (f'<label class="f"><span>{esc(label)}{note}</span><input type="{kind}" name="{name}" value="{esc(value)}" '
            f'placeholder="{esc(placeholder)}" autocomplete="{auto}" autocapitalize="off" spellcheck="false"{more}>'
            + (f"<small>{hint}</small>" if hint else "") + "</label>")


def choose(label, name, options, value, hint=""):
    opts = '<option value="">Choose…</option>' + "".join(
        f'<option value="{esc(o)}"{" selected" if o == value else ""}>{esc(o)}</option>' for o in options)
    return (f'<label class="f"><span>{esc(label)}</span><select name="{name}">{opts}</select>'
            + (f"<small>{hint}</small>" if hint else "") + "</label>")


def tick(label, name, on, hint=""):
    return (f'<label class="f t"><input type="checkbox" name="{name}" value="1"{" checked" if on else ""}> '
            f'<span>{esc(label)}</span>' + (f"<small>{hint}</small>" if hint else "") + "</label>")


def pick(label, name, options, value, hint=""):
    """A select whose options are (value, text) pairs."""
    opts = "".join(f'<option value="{esc(v)}"{" selected" if v == value else ""}>{esc(text)}</option>' for v, text in options)
    return (f'<label class="f"><span>{esc(label)}</span><select name="{name}">{opts}</select>'
            + (f"<small>{hint}</small>" if hint else "") + "</label>")


def title(w):
    return "Curator settings" if w.settings else "Set up Curator"


def plex_sign_in(w):
    """What Sign in with Plex has got to, for the server step (shown only while Plex is picked)."""
    if w.plex_signed:
        return ('<div class="hint k k-plex"><b>Signed in to Plex.</b> Curator uses that sign-in, so leave the token '
                "box empty.</div>")
    if w.plex_pin:
        return ('<div class="hint k k-plex"><b>Sign in on Plex\'s page</b> in the tab that opened (closed it? <a href="'
                + esc(plex_link(w.plex_client, w.plex_pin[1])) + '" target="_blank" rel="noopener noreferrer">open '
                "it again</a>), then come back here and press Test and continue. The token box can stay "
                "empty.</div>")
    return ('<div class="hint k k-plex">No token to hand? Press <b>Sign in with Plex instead</b>: Plex\'s own sign-in '
            "page opens in a new tab. Sign in there, then come back to this tab and press <b>Test and continue</b> "
            "with the token box empty. Curator never sees your password.</div>")


def form_page(w, step, inner, button, error="", extra=""):
    shown = [s for s in STEPS if s != "folders" or w.roots]
    # The steps as a row of links with the one on screen marked; a step not reached yet is plain text.
    trail = '<nav class="nav steps" aria-label="Steps">' + "".join(
        f'<a href="{w.home}?step={s}"{CURRENT_STEP if s == step else ""}>{esc(TITLES[s])}</a>'
        if s == step or s in w.done or (s == "review" and w.ready_to_save())
        else f"<span>{esc(TITLES[s])}</span>" for s in shown) + "</nav>"
    if w.can_skip(step) and not w.settings:     # on the Settings page the line of steps at the top does this
        extra += SKIP
    body = (w.menu + trail + f'<div class="dg">{guide(step, "Guide to this step")}</div>'
            + ("" if writable(w.data_dir) else pk.banner(UNWRITABLE, "error"))
            + (pk.banner(error, "error") if error else "")
            + f'<form class="s" method="post" action="{w.prefix}/{step}">{inner}'
              f'<div class="go"><button class="primary">{esc(button)}</button>{extra}</div></form>')
    sub = (("Your settings" if step == "review" else esc(TITLES[step])) if w.settings
           else f"Step {shown.index(step) + 1} of {len(shown)}: {esc(TITLES[step])}")
    return pk.page(title(w), body, sub=sub, css=CSS, width=680)


CURRENT_STEP = ' aria-current="step"'


def kids_steps(w):
    """On the libraries step, when no library looks like a kids one (guess), how to make it on the picked server,
    so nobody has to leave the page to find out. "" when both kids libraries are there."""
    missing = [what for key, what in (("KIDS_MOVIES_LIBRARY", "movies"), ("KIDS_TV_LIBRARY", "TV"))
               if not guess(w.libraries)[key]]
    if not missing:
        return ""
    name = KINDS[w.kind][0].name
    if w.kind == "plex":
        steps = ("Make a folder named <code>_Kids</code> inside your movies folder and another inside your TV folder.",
                 f"Add each one in {name} as a library of its own, such as Kids Movies and Kids TV.",
                 "Have the main libraries skip <code>_Kids</code>: a <code>.plexignore</code> file in each main folder, "
                 "and partial scans off." + guide("layout", "The lines to put in it"))
    else:
        steps = ("Make a <code>Kids Movies</code> folder beside your movies folder and a <code>Kids TV</code> folder "
                 "beside your TV folder, on the same disk. They can start empty.",
                 f"Add each one in {name} as a library of its own.")
    return (f'<div class="hint lead"><b>No library here looks like a kids library for {" or ".join(missing)}.</b> '
            "If you don't have one yet:<ol>" + "".join(f"<li>{s}</li>" for s in steps)
            + "</ol>Then press Look again. If yours has another name, pick it below.</div>")


def render(w, step, error="", form=None):
    form = form or {}
    if step == "server":
        kind = form.get("kind") or w.kind
        prefix, secret = (KINDS[kind][1], KINDS[kind][2]) if kind in KINDS else ("", "")
        url = form.get("url", w.v.get(f"{prefix}_URL", ""))
        have = bool(prefix and w.v.get(f"{prefix}_{secret}"))
        inner = ('<fieldset><legend>Which media server do you use?</legend><div class="pick">'
                 + "".join(f'<label><input type="radio" name="kind" value="{k}"{" checked" if k == kind else ""}>'
                           f'{c[0].name}</label>' for k, c in KINDS.items()) + "</div></fieldset>"
                 + field("Its address", "url", url, "The address Curator can reach it at, with the port. "
                         + " ".join(f'<span class="k k-{k}">{c[0].name} usually uses port {c[3]}.</span>' for k, c in KINDS.items())
                         + " Start it with <code>https://</code> if that is how you open it in a browser.",
                         placeholder="http://plex.example.com:32400")
                 + field("Token or API key", "key", "", kind="password", keep=have)
                 # one hint per server; the CSS (KIND_CSS) leaves only the picked server's on the page
                 + "".join(f'<div class="hint k k-{k}">{c[4]}{helplink(k, "key", c[0].name + " explains it")}</div>'
                           for k, c in KINDS.items())
                 + plex_sign_in(w))
        # after Test and continue, so Enter in a box still tests rather than starting a sign-in
        start = "Sign in with Plex again" if w.plex_pin or w.plex_signed else "Sign in with Plex instead"
        return form_page(w, step, inner, "Test and continue", error,
                         f'<button class="k k-plex" name="plex" value="start" formtarget="_blank" formnovalidate>'
                         f'{start}</button>')
    if step == "libraries":
        name = KINDS[w.kind][0].name
        inner = (f'<div class="hint lead">Curator found these libraries in {name}. Say which is '
                 "which. The kids libraries have to exist already; if one is missing, add it in "
                 f"{name}, then press Look again.{helplink(w.kind, 'library', f'Adding a library in {name}')}"
                 f"{guide('layout', 'The folder layout')}</div>"
                 + kids_steps(w)
                 + "".join(choose(label, k, w.libraries, form.get(k, w.v.get(k, ""))) for k, label in LIBS))
        return form_page(w, step, inner, "Continue", error,
                         '<button name="again" value="1">Look again</button>')
    if step == "arr":
        inner = ('<div class="hint lead">Optional. Radarr and Sonarr do the moving, so their '
                 "records stay right. Without them Curator still decides and labels every title, and moves "
                 "nothing. Leave an address empty to skip it.</div>")
        for name, label, _, _, port in ARRS:
            up = name.upper()
            inner += (field(f"{label} address", f"{name}_url", form.get(f"{name}_url", w.v.get(f"{up}_URL", "")),
                            placeholder=f"http://{name}.example.com:{port}")
                      + field(f"{label} API key", f"{name}_key", "", f"In {label}: Settings, General, API Key.",
                              "password", keep=w.v.get(f"{up}_KEY")))
        return form_page(w, step, inner, "Test and continue", error)
    if step == "folders":
        inner = ('<div class="hint lead">Curator moves a title between its main folder and its '
                 "kids folder when its kids decision changes. Give the folders as Radarr and Sonarr see them, and "
                 "keep each pair on the same disk so a move is a rename."
                 + (" In Plex the kids folder is usually <code>_Kids</code> inside the main folder." if w.kind == "plex"
                    else f" On {KINDS[w.kind][0].name} the kids folder sits beside the main folder.") + "</div>")
        for name, label, p, what, _ in ARRS:
            if name not in w.roots:
                continue
            main, kid = suggest(w.roots[name], w.kind)
            inner += (choose(f"Main folder for {what}", f"{p}_ROOT", w.roots[name],
                             form.get(f"{p}_ROOT", w.v.get(f"{p}_ROOT", main)), f"The root folders {label} has.")
                      + field(f"Kids folder for {what}", f"KIDS_{p}_ROOT",
                              form.get(f"KIDS_{p}_ROOT", w.v.get(f"KIDS_{p}_ROOT", kid)),
                              f"The folder your kids library points at. It doesn't have to be a root folder in {label}.",
                              placeholder=f"{main or '/media'}/_Kids" if w.kind == "plex" else "/media/Kids"))
        return form_page(w, step, inner, "Continue", error)
    if step == "claude":
        have = bool(w.v.get("ANTHROPIC_API_KEY"))
        have_llm = bool(w.v.get("LLM_KEY"))
        service = form.get("llm_service") or service_of(w.val("LLM_URL"))
        ratings, genres = rules_now(w, form)

        def boxes(label, names, prefix, ticked, hint):
            # genres are compared without case, as Curator does
            on = {t.lower() for t in ticked}
            return (f'<fieldset><legend>{esc(label)}</legend><small class="hint">{hint}</small><div class="pick">'
                    + "".join(f'<label><input type="checkbox" name="{prefix}{esc(n)}" value="1"'
                              f'{" checked" if n.lower() in on else ""}>{esc(n)}</label>' for n in names) + "</div></fieldset>")

        def others(ticked, names):
            known = {n.lower() for n in names}
            return ", ".join(t for t in ticked if t.lower() not in known)

        simple = ('<input type="hidden" name="rules_boxes" value="1">'
                  '<div class="hint lead">A title with a kids rating <b>and</b> a kids genre is for '
                  "kids; one with neither is not. Nothing is sent anywhere. You can move to a model later in "
                  "Settings, and it then looks at these titles again. There are no parent tips and no logo check "
                  "without a model.</div>"
                  + boxes("Kids ratings", RATINGS, "r_", ratings, "The ratings your family counts as made for kids.")
                  + field("Other kids ratings", "more_ratings", form.get("more_ratings", others(ratings, RATINGS)),
                          "For ratings from another country's system, with commas between them, written exactly "
                          "as your media server shows them on a title's page.", placeholder="gb/U, de/0")
                  + boxes("Kids genres", GENRES, "g_", genres, "As your media server names them.")
                  + field("Other kids genres", "more_genres", form.get("more_genres", others(genres, GENRES)),
                          "With commas between them.", placeholder="Anime")
                  + pick("Titles with a kids genre but another rating, or none", "middle", MIDDLES,
                         form.get("middle", w.val("RULES_MIDDLE", "ask")),
                         "A title with a kids rating but no kids genre always waits for you on Curator's page."))
        audience = field("Who are the children?", "audience", form.get("audience", w.v.get("AUDIENCE", "")),
                         "The one thing Claude (or the model) is told about them. Ages are enough.", placeholder="ages 3 and 6")
        # one hint per service; the CSS leaves only the picked one's on the page
        hints = "".join(f'<div class="hint lead v v-{k}">{esc(s[4])} Make a key at'
                        f'{link(s[3], s[3].split("//")[1])}. If no model is named below, Curator uses '
                        f"<code>{esc(s[2])}</code>.</div>" for k, s in SERVICES.items() if s[1])
        model = ("<h3>A model</h3>"
                 + pick("Which service?", "llm_service", [(k, s[0]) for k, s in SERVICES.items()], service,
                        "The model gets the same question Claude would: your family's rules and the public facts "
                        "about a title (name, year, rating, genres, synopsis). Small models make more mistakes.")
                 + hints
                 + '<div class="v v-own">'
                 + field("Address", "llm_url", form.get("llm_url", "" if w.val("LLM_URL") in HOSTED else w.val("LLM_URL")),
                         "Any service that speaks the OpenAI format. For Ollama it ends in <code>/v1</code>.",
                         placeholder="http://ollama.example.com:11434/v1") + "</div>"
                 + field("Model name", "llm_model", form.get("llm_model", w.val("LLM_MODEL")),
                         "As the service lists it. For a free service, leave it empty to use the one named above.",
                         placeholder="llama3.2:3b")
                 + field("Key", "llm_key", "", "Ollama and LM Studio don't need one.",
                         "password", keep=have_llm)
                 + tick("If the model doesn't answer, ask Claude instead", "llm_fallback",
                        form.get("llm_fallback") if form else w.val("LLM_FALLBACK") == "claude",
                        "For when the model is down, busy or over its own limit. Needs an Anthropic API key, and "
                        "those titles cost a little, within the monthly budget below."))
        claude = ("<h3>Claude</h3>"
                  + field("Anthropic API key", "key", "", "Optional for now when Claude decides: a preview run sends "
                          "nothing to Claude. Needed now when Claude stands in for the model. Make a key just for "
                          "Curator at console.anthropic.com and set a spend limit on it there.",
                          "password", keep=have)
                  + field("Monthly budget for Claude, in US dollars", "budget",
                          form.get("budget", w.v.get("MONTHLY_BUDGET_USD", "1.00")),
                          "Curator stops asking Claude for the month when this is reached. A library of a few "
                          "thousand titles usually costs well under a dollar to sort.")
                  # For the few who run a gateway: one tick box, and its two boxes only once it is ticked (GATEWAY_CSS)
                  + tick("I run a gateway of my own that speaks the Anthropic API", "gateway",
                         form.get("gateway") if form else bool(w.val("CLAUDE_URL")),
                         "Most people leave this unticked.")
                  + '<div class="gw">'
                  + field("Its address", "claude_url", form.get("claude_url", w.val("CLAUDE_URL")),
                          "Curator asks it first, and the Anthropic API with the key above when it fails.",
                          placeholder="http://gateway.example.com:8000")
                  + field("Its key", "claude_url_key", "", "If the gateway wants one.", "password",
                          keep=bool(w.v.get("CLAUDE_URL_KEY")))
                  + "</div>")
        inner = (pick("Who decides which titles are for kids?", "judge", JUDGES.items(), form.get("judge") or first_judge(w),
                      "Simple works right away and costs nothing. You can change this later in Settings."
                      + guide("judge", "Compare the three"))
                 + f'<div class="j j-rules"><h3>Simple</h3>{simple}</div>'
                 + f'<div class="j j-llm">{model}</div>'
                 + f'<div class="j j-claude j-llm fb">{claude}</div>'
                 + f'<div class="j j-llm j-claude">{audience}</div>')
        return form_page(w, step, inner, "Test and continue", error)
    if step == "options":
        name = KINDS[w.kind][0].name
        have = bool(w.v.get("PAGE_PASSWORD_HASH"))
        zones = "".join(f'<option value="{esc(z)}">' for z in sorted(zoneinfo.available_timezones()))
        inner = (field("Password for Curator's page", "password", "",
                       "Recommended. At least 10 characters. The page then asks for a login: user <code>"
                       + esc(w.val("PAGE_USER", "curator")) + "</code> and this password. Without one, the page "
                       "asks for a code from Curator's log, new each time it starts; the browser you save in "
                       "stays signed in through the restart that follows." + (" A password set in <code>.env</code> is in use; one "
                       "given here takes its place." if w.env.get("PAGE_PASSWORD") and not have else "") + guide("password"),
                       "password", keep=have)
                 + field("The password again", "password2", "", kind="password")
                 + (tick("Remove the saved password", "password_off", form.get("password_off")) if have else "")
                 + field("Time zone", "tz", form.get("tz", "" if tz_unpicked(w) else w.val("TZ", "UTC")),
                         "For the run time and the times in the log. Start typing a city."
                         + (" Curator's clock is on UTC until you choose, so a run at 02:15 would come in the "
                            "evening in the Americas. Type <code>UTC</code> to keep it." if tz_unpicked(w) else ""),
                         placeholder="America/Chicago", more=' list="zones"')
                 + f'<datalist id="zones">{zones}</datalist>'
                 + field("Nightly run at", "run_at", form.get("run_at", w.val("RUN_AT", "02:15")),
                         "24-hour clock, in that time zone.", placeholder="02:15"))
        model = has_model(w)
        if model:
            inner += tick("Write parent tips into the summaries", "notes",
                          form.get("notes") if form else w.val("PARENT_NOTES", "0") == "1",
                          f"{model} writes a short tip for each kids title with a scary or sad moment, such as: "
                          f"<i>{TIP_EXAMPLE}</i> You can read and change them all on Curator's Parent tips page. "
                          f"Ticked, Curator also puts each one at the top of the title's summary in {name}, where the "
                          "family sees it." + guide("notes"))
        inner += field("Age groups", "age_groups", form.get("age_groups", w.val("AGE_GROUPS")),
                       "Optional, for children far apart in age: their ages, with commas between them. Each "
                       f"child's {name} account then gets its own list from the one kids library. Curator labels "
                       "each kids title with the youngest group it suits (<code>age-4</code>, <code>age-7</code>, "
                       "<code>age-10</code>), and its Age groups page shows which labels to allow each child. Leave "
                       "empty with one child, or children close in age." + guide("ages")
                       + guide(f"ages-{w.kind}", f"Restricting an account in {name}"), placeholder="4, 7, 10")
        if model or w.kind == "plex":
            inner += '<h3 class="g">Extras</h3>'
        if model:
            inner += (field("TMDb API key", "tmdb", "", f"Optional. Adds TMDb's keywords to what {model.replace('Your', 'your')} is told "
                            "about a title, which makes its decisions better. Free at themoviedb.org: Settings, "
                            "API, the <b>API Key</b> (not the read access token).", "password",
                            keep=w.v.get("TMDB_KEY"))
                      + (tick("Remove the saved TMDb key", "tmdb_off", form.get("tmdb_off")) if w.v.get("TMDB_KEY") else ""))
        if w.kind == "plex":
            inner += (field("Tautulli address", "tautulli_url", form.get("tautulli_url", w.v.get("TAUTULLI_URL", "")),
                            "Optional. With Tautulli, Curator keeps Most Watched collections in each library. "
                            "Leave empty to skip it." + guide("tautulli"), placeholder="http://tautulli.example.com:8181")
                      + field("Tautulli API key", "tautulli_key", "", "In Tautulli: Settings, Web Interface, API Key.",
                              "password", keep=w.v.get("TAUTULLI_KEY")))
        return form_page(w, step, inner, "Test and continue", error)
    if step == "advanced":
        inner = ('<div class="hint lead">These work as they are. Press Continue to keep them.</div>')
        inner += "".join(pick(label, key, CHECK_MODES, form.get(key, w.val(key, "preview")), hint + guide(key))
                         for key, label, hint, _ in checks(w))
        if w.val("AGE_GROUPS"):
            inner += pick("Age group labels", "AGE_LABELS", AGE_MODES, form.get("AGE_LABELS", w.val("AGE_LABELS", "preview")),
                          "Preview shows the list on Curator's Age groups page without labelling anything."
                          + guide("AGE_LABELS"))
        who = "your model" if w.val("JUDGE", "claude") == "llm" else "Claude"
        if limits(w):
            inner += '<h3 class="g">Limits</h3>'
        inner += "".join(field(label.replace("Claude", who), key, form.get(key, w.val(key, str(default))),
                               hint + (guide(key) if key in GUIDES else ""))
                         for key, label, hint, default, _, _, _ in limits(w))
        if works(w, "email"):
            inner += pick("Weekly email on", "REPORT_WEEKDAY", [(str(i), d) for i, d in enumerate(DAYS)],
                          form.get("REPORT_WEEKDAY", w.val("REPORT_WEEKDAY", "6")),
                          "The email settings themselves are not on this page." + guide("email", "About the email"))
        return form_page(w, step, inner, "Continue", error)
    # review
    name = KINDS[w.kind][0].name
    prefix = KINDS[w.kind][1]
    # (what, its answer, the step that asks it[, what it would give]): the Change link beside each answer opens
    # that step. The last part is for a feature that is off, shown on the Settings page only, so someone who
    # set Curator up once finds what else it can do without reading the guides.
    rows = [(name, w.v.get(f"{prefix}_URL", ""), "server"),
            ("Libraries", ", ".join(w.v.get(k, "") for k, _ in LIBS), "libraries")]
    for arr_name, label, p, _, _ in ARRS:
        rows.append((label, f'{w.v[f"{arr_name.upper()}_URL"]}: {w.v.get(f"{p}_ROOT", "")} and {w.v.get(f"KIDS_{p}_ROOT", "")}'
                     if arr_name in w.roots else "not set up (no moves)", "arr",
                     "" if arr_name in w.roots else
                     f"Set it up and Curator moves each kids title into the kids folder through {label}, so the kids "
                     "library fills itself, requests from the family included."))
    rows += [
             ("Page password", "saved" if w.v.get("PAGE_PASSWORD_HASH") else "set in .env" if w.env.get("PAGE_PASSWORD")
              else "none: the page asks for a new code from the log at every start (this browser stays signed "
                   "in through the restart after Save)", "options"),
             ("Nightly run", f'{w.val("RUN_AT", "02:15")}, {w.val("TZ", "UTC")}', "options")]
    connections, rows = rows, []
    judge = w.val("JUDGE", "claude")
    if judge == "rules":
        ratings, genres = rules_now(w, {})
        rows += [("Who decides", "the rules; titles in between: " + dict(MIDDLES)[w.val("RULES_MIDDLE", "ask")].split(":")[0].lower(), "claude",
                  "The rules go by the rating and the genre. Claude or a model of your own reads what happens in "
                  "each title instead, so a G-rated film with a frightening scene, or an old film with a mild "
                  "rating or none, is judged on what is in it." + guide("judge", "Compare the three")),
                 ("Kids ratings and genres", f'{", ".join(ratings)}; {", ".join(genres)}', "claude")]
    elif judge == "llm":
        rows += [("Who decides", f'the model {w.val("LLM_MODEL")} at {w.val("LLM_URL")}', "claude"),
                 ("When it doesn't answer", f'Claude, within ${w.val("MONTHLY_BUDGET_USD", "1.00")} a month'
                  if w.val("LLM_FALLBACK") == "claude" else "the title waits for the next run", "claude"),
                 ("Children", w.v.get("AUDIENCE") or "not said", "claude")]
    else:
        rows += [("Who decides", "Claude", "claude"),
                 ("Claude key", "saved" if w.v.get("ANTHROPIC_API_KEY") else "none yet (preview runs don't need one)", "claude"),
                 *([("Claude address", f'{w.val("CLAUDE_URL")} first, then the API', "claude")] if w.val("CLAUDE_URL") else []),
                 ("Children", w.v.get("AUDIENCE") or "not said", "claude"),
                 ("Monthly budget", f'${w.v.get("MONTHLY_BUDGET_USD", "1.00")}', "claude")]
    model = has_model(w)
    if model:
        tips = w.val("PARENT_NOTES", "0") == "1"
        rows += [("Parent tips in summaries", "yes" if tips else "no", "options",
                  "" if tips else f"Tick it and {model.replace('Your', 'your')} adds a short note to the summary of a "
                  "kids title with a scary or sad moment, where you see it before pressing play." + guide("notes"))]
    rows += [("Age groups", f'{w.val("AGE_GROUPS").replace(",", ", ")} (labels: {w.val("AGE_LABELS", "preview")})'
              if w.val("AGE_GROUPS") else "none", "options",
              "" if w.val("AGE_GROUPS") else
              "Give children of different ages their own list from the one kids library: a 4-year-old sees fewer "
              "titles than a 10-year-old, with no tagging by hand"
              + (" (Plex needs Plex Pass for this)" if w.kind == "plex" else "")
              + (". With the rules, a title's age comes from its rating." if judge == "rules" else ".")
              + guide("ages"))]
    if model:
        rows += [("TMDb key", "saved" if w.v.get("TMDB_KEY") else "none", "options",
                  "" if w.v.get("TMDB_KEY") else
                  f"Free. Adds TMDb's keywords to what {model.replace('Your', 'your')} reads about each title, which "
                  "makes its decisions better.")]
    if w.kind == "plex":
        rows += [("Tautulli", w.v.get("TAUTULLI_URL") or "not set up (no Most Watched)", "options",
                  "" if w.v.get("TAUTULLI_URL") else
                  "With Tautulli, Curator keeps a Most Watched collection in each library, the kids ones included, "
                  "from what your family really watches." + guide("tautulli"))]
    modes = {"preview": "preview", "live": "live", "off": "off"}
    shown = [c[0] for c in checks(w)]
    names = {"MATCH_FIX": "Match check", "LOGO_CHECK": "logo check"}
    if shown:
        title = ", ".join(names[k] for k in shown)
        rows += [(title[0].upper() + title[1:], ", ".join(modes.get(w.val(k, "preview"), "preview") for k in shown),
                  "advanced")]
    if w.settings:
        note = ("Saving restarts Curator with these settings. It takes a few seconds, and a nightly run in progress "
                "has to finish first.")
    else:
        note = ("Saving restarts Curator in <b>preview</b>: it reads your library and lists what it would do, and "
                "changes nothing. Keys are never shown again on this page." + guide("live", "What to do next")
                + guide(f"child-{w.kind}", f"A child's account in {name}"))
    def summary(rows):
        return '<ul class="sum">' + "".join(
            f'<li><div><span>{esc(a)}</span>{esc(b)}'
            + (f'<small class="hint">{more[0]}</small>' if w.settings and more and more[0] else "")
            + f'</div><a href="{w.home}?step={s}" aria-label="Change: {esc(a)}">Change</a></li>'
            for a, b, s, *more in rows) + "</ul>"

    inner = ('<h3 class="g">Connections and schedule</h3>' + summary(connections)
             + '<h3 class="g">What Curator does</h3>' + summary(rows)
             + f'<div class="hint lead">{note}</div>')
    return form_page(w, step, inner, "Save and restart Curator" if w.settings else "Save and start Curator", error)


def code_page(settings=False, error="", page=False):
    """The page that asks for the code from the log: before the first setup, or (settings) before Curator's
    pages when no page password is set. `page` is the decide page's own: after the code it goes back there."""
    what, prefix = ("Page", "") if settings and page else ("Settings", "/settings") if settings else ("Setup", "/setup")
    why = ('<div class="hint lead">The page has no password, so a code from the log keeps it closed to anyone else '
           "on your network. Set a page password in Settings to get a login instead.</div>" if settings else "")
    body = ((pk.banner(error, "error") if error else "")
            + f'<form class="s" method="post" action="{prefix}/code">{why}'
            + field(f"{what} code", "code", "", placeholder="xxxx-xxxx")
            + pk.setup_code_hint("Curator", "curator", "page" if settings else "setup")
            + '<div class="go"><button class="primary">Continue</button></div></form>')
    return pk.page("Curator" if settings and page else "Curator settings" if settings else "Set up Curator", body,
                   sub=f"Enter the {what.lower()} code to {'go on' if settings else 'begin'}", css=CSS, width=680)


def done_page(settings=False, judge="claude", login=True, kept=False):
    """The page after Save. Only Claude or a model leaves a preview.jsonl (the rules send nothing anywhere).
    `login`: a page password is set. Without one, `kept` says this browser stays signed in across the restart
    (leave_handoff); either way the page says when a code from the log will be asked, so a second code isn't a
    surprise, and it stays up long enough to be read."""
    sent = ("" if judge == "rules" else
            " <code>preview.jsonl</code> in Curator's data folder holds exactly what would be sent to "
            + ("Claude." if judge == "claude" else "the model."))
    where = ("a line that starts with <code>page code:</code>, not the setup code. To sign in with a password "
             "instead, set one under <b>Settings</b>, <b>Options</b>.</p>")
    code = ("" if login else
            "<p><b>Curator's page has no password.</b> This browser stays signed in after the restart. Another "
            "browser, or this one after Curator next restarts, is asked for a new code from the log: " + where
            if kept else
            "<p><b>Curator's page has no password</b>, so after the restart it asks for a new code from the log: "
            + where)
    refresh = "8;url=/" if login or kept else "20;url=/"
    if settings:
        body = (pk.banner("Saved. Curator is restarting with the new settings.", "ok")
                + "<p>This page goes back to Curator's page in a few seconds.</p>" + code)
        return pk.page("Curator settings", body, sub="Done", css=CSS, width=680, refresh=refresh)
    body = (pk.banner("Saved. Curator is restarting in preview mode.", "ok")
            + code
            + "<p>This page turns into the decide page in a few seconds. Next:</p><ol>"
              "<li>Run a preview now: open <b>Tools</b> at the top of Curator's page and press <b>Run now</b>.</li>"
              f"<li>Read the log on the Tools page: it lists what each title would get.{sent}</li>"
              "<li>When it looks right, go live under <b>Going live</b> on the Tools page, one step at a time.</li></ol>"
              "<p>To change an answer later, open <b>Settings</b> at the top of Curator's page.</p>")
    return pk.page("Set up Curator", body, sub="Done", css=CSS, width=680, refresh=refresh)


# ---------------------------------------------------------------- serving it

SETTINGS_COOKIE = "curator_settings"     # the running Curator's own: its pages without a password take it


class Flow:
    """The wizard's pages and posts, for whichever server shows them: the first-run server below, or Curator's
    own page server for its Settings page. `make` builds the Wizard when the pages are first opened; `code`
    (when set) has to be entered first; `guard` is a lock to hold from the save until the restart."""

    def __init__(self, make, settings=False, code=None, guard=None, on_code=None, menu=None, token=None):
        self.make, self.settings, self.code, self.guard, self.on_code = make, settings, code, guard, on_code
        self.menu = menu        # Curator's row of page links, for the Settings page; called when the pages open
        self.w = None
        self.home = self.prefix = "/settings"
        if not settings:
            self.home, self.prefix = "/", "/setup"
        self.cookie = SETTINGS_COOKIE if settings else "curator_setup"
        # What the browser keeps after a right code: a long random token, not the code itself, so guessing
        # through the cookie is no faster a way in than the slowed-down code form. `token`: the one the last Save
        # left (take_handoff), so the browser that saved needs no new code.
        self.token = token or secrets.token_urlsafe(32)
        self.lock, self.finished = threading.Lock(), threading.Event()
        self.guess_lock, self.wrong, self.closed_until = threading.Lock(), 0, 0.0

    def allowed(self, h):
        if not self.code:
            return True
        try:
            jar = http.cookies.SimpleCookie(h.headers.get("Cookie", ""))
        except http.cookies.CookieError:
            return False
        got = jar[self.cookie].value if self.cookie in jar else ""
        return hmac.compare_digest(got.encode(), self.token.encode())

    def try_code(self, given):
        """True for the right code, False for a wrong one, None for a guess that wasn't looked at. After a wrong
        code every guess is turned away unread for a second (for 30 seconds after five wrong in a row), so
        sending many at once doesn't make guessing any faster."""
        with self.guess_lock:
            now = time.monotonic()
            if now < self.closed_until:
                return None
            if hmac.compare_digest((given or "").strip().lower().encode(), self.code.encode()):
                self.wrong = 0
                return True
            self.wrong += 1
            self.closed_until = now + (1 if self.wrong < 5 else 30)
            return False

    def ask(self, h, page=False):
        """Show the page that asks for the code."""
        if self.on_code:
            self.on_code()
        h.reply(200, code_page(self.settings, page=page), pk.HTML)

    def enter(self, h, form, to=None, page=False):
        """A posted code: the cookie and on to `to` (the flow's own first page unless given), or the code page again."""
        ok = self.try_code(form.get("code", ""))
        if ok:
            return h.reply(303, "", headers={
                "Location": to or self.home,
                "Set-Cookie": f"{self.cookie}={self.token}; HttpOnly; SameSite=Strict; Path=/"})
        why = ("That isn't the code in the log. Curator makes a new one each time it starts, so use the latest."
               if ok is False else "Too many wrong codes. Wait a moment and try again.")
        h.reply(200 if ok is False else 429, code_page(self.settings, why, page), pk.HTML)

    def wizard(self):
        if self.w is None:
            self.w = self.make()
            self.w.menu = self.menu() if self.menu else ""
        return self.w

    def get(self, h):
        if not self.allowed(h):
            return self.ask(h)
        asked = urllib.parse.parse_qs(urllib.parse.urlsplit(h.path).query).get("step", [""])[0]
        with self.lock:
            w = self.wizard()
            ok = asked in w.done or asked == w.first_open() or (asked == "review" and w.ready_to_save())
            h.reply(200, render(w, asked if ok and asked in STEPS else w.first_open()), pk.HTML)

    def post(self, h, path, form):
        """`form` is the posted form as a dict; the caller has refused cross-site posts already."""
        if path == f"{self.prefix}/code" and self.code:
            return self.enter(h, form)
        if not self.allowed(h):
            return h.reply(303, "", headers={"Location": self.home})
        step = path[len(self.prefix) + 1:] if path.startswith(self.prefix + "/") else ""
        if step not in STEPS:
            return h.reply(404, "not found")
        with self.lock:
            w = self.wizard()
            steps = {"server": w.server, "libraries": w.libraries_step, "arr": w.arr, "folders": w.folders,
                     "claude": w.claude, "options": w.options, "advanced": w.advanced}
            try:
                if step == "review":
                    if not w.ready_to_save():
                        raise Problem("Finish the earlier steps first.")
                    if self.guard and not self.guard.acquire(timeout=5):
                        raise Problem("Curator is doing its nightly run. Save again in a few minutes.")
                    try:
                        w.save()
                    except Problem:
                        if self.guard:
                            self.guard.release()
                        raise
                    login = bool(w.v.get("PAGE_PASSWORD_HASH") or w.env.get("PAGE_PASSWORD"))   # as curator.PAGE_LOGIN
                    headers = {}
                    if not login:
                        try:
                            kept = leave_handoff(w.data_dir)
                            headers["Set-Cookie"] = f"{SETTINGS_COOKIE}={kept}; HttpOnly; SameSite=Strict; Path=/"
                        except OSError:
                            pass    # saved all the same; the page then asks for the code, as it says it may
                    h.reply(200, done_page(self.settings, w.val("JUDGE", "claude"), login, bool(headers)), pk.HTML,
                            headers)
                    self.finished.set()
                    return
                if step != "server" and "server" not in w.done:
                    raise Problem("Start with the media server.")
                if step == "server" and form.get("plex") == "start":
                    # The button posts into a new tab (formtarget): that tab goes straight on to Plex's sign-in
                    # page, and the setup tab stays as it was, ready for Test and continue. No JavaScript needed.
                    w.plex_start()
                    return h.reply(303, "", headers={"Location": plex_link(w.plex_client, w.plex_pin[1]),
                                                     "Referrer-Policy": "no-referrer"})
                if step == "libraries" and form.get("again"):
                    w.refresh_libraries()
                    return h.reply(200, render(w, step, form=form), pk.HTML)
                nxt = w.skip(step) if form.get("skip") else steps[step](form)
                if w.settings and w.ready_to_save():
                    nxt = "review"          # changing one answer goes straight back to the overview
            except Problem as p:
                shown = step if step == "server" or "server" in w.done else w.first_open()
                said = str(p)
                if step == "options" and form.get("password") and "password" not in said:
                    said += " Type the password again in both boxes: they are never filled in for you."
                return h.reply(200, render(w, shown, said, form), pk.HTML)
        h.reply(303, "", headers={"Location": f"{self.home}?step={nxt}"})


def new_code():
    return f"{secrets.token_hex(2)}-{secrets.token_hex(2)}"


# Names a home server is opened by. A request for any other name is turned away, because that is how a web
# page elsewhere gets a browser to talk to a server at home (it points a name of its own at the server's address).
HOME_NAMES = (".local", ".lan", ".home", ".internal", ".localdomain", ".home.arpa", ".localhost")


def page_hosts(env):
    """The extra names Curator's pages answer to: the one in PAGE_URL, and any in PAGE_HOSTS (comma-separated)."""
    names = {n.strip().lower() for n in (env or {}).get("PAGE_HOSTS", "").split(",")}
    try:
        names.add(urllib.parse.urlsplit((env or {}).get("PAGE_URL", "")).hostname or "")
    except ValueError:
        pass
    return frozenset(names - {""})


def host_ok(header, also=()):
    """True when the Host header is an address, localhost, a name without a dot, a home name (HOME_NAMES) or
    one of `also`."""
    try:
        name = (urllib.parse.urlsplit("//" + (header or "").strip()).hostname or "").rstrip(".")
    except ValueError:
        return False
    if not name:
        return False
    try:
        ipaddress.ip_address(name)
        return True
    except ValueError:
        pass
    return name == "localhost" or "." not in name or name.endswith(HOME_NAMES) or name in also


def refused_host(h, also=()):
    """Replies 403 and returns True when the request was sent to a name Curator doesn't answer to."""
    if host_ok(h.headers.get("Host"), also):
        return False
    h.reply(403, "Curator doesn't answer to this name. Open the page by the server's IP address, or set PAGE_URL "
                 "(or PAGE_HOSTS) to the name you use and restart Curator.")
    return True


def read_form(h):
    """The posted form as a dict, or None after refusing the request (only this page may post)."""
    origin = h.headers.get("Origin")
    if h.headers.get("Sec-Fetch-Site") == "cross-site" or (
            origin is not None and urllib.parse.urlsplit(origin).netloc != h.headers.get("Host")):
        h.reply(403, "cross-site request refused")
        return None
    try:
        length = int(h.headers.get("Content-Length") or 0)
    except ValueError:
        h.reply(400, "bad request")
        return None
    if not 0 <= length <= 65536:
        h.reply(413, "too large")
        return None
    return {k: v[0] for k, v in urllib.parse.parse_qs(h.rfile.read(length).decode("utf-8", "replace")).items()}


def serve(port, data_dir, model, log=print, env=None):
    """Serve the setup page until the settings are saved, then return (the caller restarts Curator)."""
    flow = Flow(lambda: Wizard(data_dir, model, env), code=new_code())
    hosts = page_hosts(env if env is not None else os.environ)

    class Handler(pk.PageHandler):
        def get(self, path):
            if path == "/favicon.ico":
                return self.reply(200, LOGO, "image/svg+xml", ICON_HEADERS)
            if path != "/":
                return False
            if not refused_host(self, hosts):
                flow.get(self)

        def do_POST(self):
            if refused_host(self, hosts):
                return
            form = read_form(self)
            if form is not None:
                flow.post(self, self.path.split("?")[0], form)

    pk.start_server(port, Handler)
    log(f"no media server is set yet: open the setup page on port {port} of this machine "
        f"(http://localhost:{port} with the example Compose file)")
    log(f"setup code: {flow.code}")
    if not writable(data_dir):
        log(f"the data folder {data_dir} isn't writable by uid {os.getuid()}: give the folder to that user (on Linux: "
            f"sudo chown 911:911 data), or the setup can't be saved")
    flow.finished.wait()
    time.sleep(1.5)     # let the last page reach the browser
    log("setup saved; restarting with the new settings")
