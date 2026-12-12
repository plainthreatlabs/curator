"""The update check: once a day the app asks GitHub for its list of releases and keeps the answer in its data
folder. The pages then show a banner when a newer version is out, and an Updates page with that version's
release notes, a Check now button and the steps to update.

The app never updates itself. Replacing its own image would need the Docker socket, and whatever holds that
controls the whole machine, so the Updates page gives the one command (or click) that updates it instead.

Only a plain request for the release list goes to GitHub: nothing about your setup or library, nor the
version you run. UPDATE_CHECK=off in the environment turns the daily check off (on turns it on); without it the
Updates page has the switch.
The same file is in every Plain Threat tool. Standard library only, plus pagekit for the look.

    UPDATES = updates.Updates("PlaylistMaker", "plainthreatlabs/playlistmaker", VERSION, DATA_DIR, log)
    UPDATES.start()                      # the daily check, in the background
    UPDATES.banner("/")                  # on each page under the menu ("" when there is nothing to say)
    UPDATES.page()                       # the Updates page's body
    UPDATES.post(path, value)            # a POST to /updates/...: where to send the browser next
"""
import http.client
import json
import os
import re
import threading
import time
import urllib.error
import urllib.request

import pagekit as pk

DAY = 86400
RETRY = 6 * 3600        # after a failed check: sooner than a day, not so soon that a dead link keeps asking
SNOOZE = 7 * DAY        # Dismiss hides the banner this long; a newer version brings it back at once
FIRST_WAIT = 300        # seconds from start to the first look, so a container that keeps restarting doesn't ask each time
CHECK_NOW_GAP = 30      # Check now asks GitHub at most once in this many seconds
KEEP = 10               # releases asked for and kept, newest first
NOTES_MAX = 20_000      # characters of release notes kept per version
ANSWER_MAX = 2_000_000  # bytes read from GitHub
OFF, ON = {"off", "0", "false", "no"}, {"on", "1", "true", "yes"}
VERSION_TAG = re.compile(r"v?(\d{1,4})\.(\d{1,4})\.(\d{1,4})")
STATE_FILE = "update.json"


def parse(version):
    """(1, 2, 3) for "1.2.3" or "v1.2.3"; None for anything else (a pre-release, a name)."""
    m = VERSION_TAG.fullmatch(str(version or "").strip())
    return tuple(int(n) for n in m.groups()) if m else None


def ago(ts, now=None):
    """'3 hours ago' for a time.time() value; "" for none. Relative, so it needs no time zone."""
    if not isinstance(ts, (int, float)) or ts <= 0:
        return ""
    s = max(0, int((now or time.time()) - ts))
    if s < 90:
        return "just now"
    if s < 90 * 60:
        return f"{round(s / 60)} minutes ago"
    if s < 36 * 3600:
        return f"{round(s / 3600)} hours ago"
    days = round(s / DAY)
    return f"{days} day{'s' if days != 1 else ''} ago"


def _inline(text):
    """One line of release notes as HTML: escaped first, then `code`, **bold** and https links."""
    s = pk.esc(text)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    return re.sub(r"\[([^\]]+)\]\((https://[^\s()]+)\)", r'<a href="\2" target="_blank" rel="noopener noreferrer">\1</a>', s)


def notes_html(text):
    """Release notes (the Markdown of a CHANGELOG.md section) as HTML: paragraphs, headings, bullet lists whose
    indented lines carry on the item above. Everything is escaped: the notes come from the internet."""
    out, para, items = [], [], []

    def flush():
        if para:
            out.append(f"<p>{_inline(' '.join(para))}</p>")
            para.clear()
        if items:
            out.append("<ul>" + "".join(f"<li>{_inline(i)}</li>" for i in items) + "</ul>")
            items.clear()

    for line in str(text or "")[:NOTES_MAX].replace("\r", "").split("\n"):
        s = line.strip()
        if not s:
            flush()
        elif m := re.fullmatch(r"#{1,6}\s+(.*)", s):
            flush()
            out.append(f"<h3>{_inline(m[1])}</h3>")
        elif re.match(r"[-*]\s", s):
            if para:
                flush()
            items.append(s[2:].strip())
        elif items and line[:1] in (" ", "\t"):
            items[-1] += " " + s
        else:
            if items:
                flush()
            para.append(s)
    flush()
    return "".join(out)


def safe_back(path):
    """Where Dismiss returns to: a path on this page only, never another site ("//x" or "https://x")."""
    path = str(path or "")
    return path if re.fullmatch(r"/[A-Za-z0-9/_-]*", path) and not path.startswith("//") else "/"


PAGE_CSS = """
.notes h3{font-size:15px;margin:14px 0 4px}.notes p{margin:8px 0}.notes ul{margin:6px 0 10px}.notes li{margin:3px 0}
.cact form{margin:0}
pre.cmd{background:#fff;border:1px solid #e4e2dc;border-radius:6px;padding:10px 12px;margin:8px 0 0;overflow-x:auto}
"""


class Updates:
    def __init__(self, app, repo, version, data_dir, log=print, env=None):
        self.app, self.repo, self.version = app, repo, version
        self.file = os.path.join(data_dir, STATE_FILE) if data_dir else ""
        self.log = log
        self.env = str((os.environ if env is None else env).get("UPDATE_CHECK", "")).strip().lower()
        if self.env and self.env not in OFF | ON:
            log(f"UPDATE_CHECK={self.env!r} isn't on or off, so it is ignored and the Updates page decides")
            self.env = ""
        self.lock = threading.Lock()        # the state; held only briefly, never while GitHub answers
        self.busy = threading.Lock()        # a check is asking GitHub; a second one keeps the last answer
        self.state = self._load()
        self._told_save = False

    # ---- state, kept in update.json beside the app's settings (a cache: a broken file only means asking again)

    def _load(self):
        if not self.file:
            return {}
        try:
            with open(self.file, encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, ValueError):
            return {}
        return self._clean(data) if isinstance(data, dict) else {}

    def _clean(self, data):
        """Only the known keys with the right types, and only whole releases that link to this app's GitHub:
        an edited or damaged file must not break the pages."""
        out = {k: float(data[k]) for k in ("checked", "tried", "next", "dismissed_at")
               if isinstance(data.get(k), (int, float)) and not isinstance(data.get(k), bool)}
        out.update({k: data[k] for k in ("error", "told", "dismissed") if isinstance(data.get(k), str)})
        if isinstance(data.get("auto"), bool):
            out["auto"] = data["auto"]
        parts = ("version", "date", "notes", "url")
        kept = data.get("releases") if isinstance(data.get("releases"), list) else []
        kept = [{k: r[k] for k in parts} for r in kept
                if isinstance(r, dict) and all(isinstance(r.get(k), str) for k in parts)
                and parse(r["version"]) and r["url"].startswith(f"https://github.com/{self.repo}/")]
        if kept:
            out["releases"] = kept[:KEEP]
        return out

    def can_save(self):
        folder = os.path.dirname(self.file)
        return bool(self.file) and os.path.isdir(folder) and os.access(folder, os.W_OK)

    def _save(self):
        """Write the state; without a data folder it is kept until the next restart only."""
        if not self.can_save():
            return False
        try:
            tmp = self.file + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(self.state, fh, indent=1)
            os.replace(tmp, self.file)
            return True
        except OSError as e:
            if not self._told_save:
                self._told_save = True
                self.log(f"update check: couldn't save {self.file} ({e.strerror or type(e).__name__}); "
                         "the answer is kept until the next restart")
            return False

    # ---- what is known

    def fixed(self):
        """'on' or 'off' when UPDATE_CHECK sets the daily check, else "" (the Updates page's switch decides)."""
        return "off" if self.env in OFF else "on" if self.env in ON else ""

    def auto(self):
        f = self.fixed()
        return f == "on" if f else self.state.get("auto", True) is not False

    def releases(self):
        """The releases from the last check, newest first, each {version, date, notes, url}."""
        out = [r for r in self.state.get("releases") or [] if isinstance(r, dict) and parse(r.get("version"))]
        return sorted(out, key=lambda r: parse(r["version"]), reverse=True)

    def newer(self):
        """The releases newer than this one, newest first ([] when this is the newest or nothing is known)."""
        mine = parse(self.version)
        return [r for r in self.releases() if mine and parse(r["version"]) > mine]

    # ---- asking GitHub

    def fetch(self):
        """GitHub's list of this app's releases (parsed JSON). Raises OSError, HTTPException or ValueError."""
        req = urllib.request.Request(
            f"https://api.github.com/repos/{self.repo}/releases?per_page={KEEP}",
            headers={"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28",
                     "User-Agent": f"{self.app} (+https://github.com/{self.repo})"})
        with urllib.request.urlopen(req, timeout=10) as r:
            raw = r.read(ANSWER_MAX + 1)
        if len(raw) > ANSWER_MAX:
            raise ValueError("the answer is too large")
        return json.loads(raw)

    def _read(self, data):
        """The published releases in GitHub's answer, as kept in the state."""
        if not isinstance(data, list):
            raise ValueError("not a list of releases")
        out = []
        for r in data:
            if not isinstance(r, dict) or r.get("draft") or r.get("prerelease") or not parse(r.get("tag_name")):
                continue
            version = ".".join(map(str, parse(r["tag_name"])))
            url = str(r.get("html_url") or "")
            if not url.startswith(f"https://github.com/{self.repo}/"):
                url = f"https://github.com/{self.repo}/releases/tag/v{version}"
            date = str(r.get("published_at") or "")[:10]
            out.append({"version": version, "date": date if re.fullmatch(r"\d{4}-\d{2}-\d{2}", date) else "",
                        "notes": str(r.get("body") or "")[:NOTES_MAX], "url": url})
        return sorted(out, key=lambda r: parse(r["version"]), reverse=True)[:KEEP]

    @staticmethod
    def reason(e):
        """What went wrong, for the page and the log."""
        if isinstance(e, urllib.error.HTTPError):
            if e.code in (403, 429):
                return "GitHub refused for now (too many requests from this address). It is asked again later."
            return f"GitHub answered with an error (HTTP {e.code}). It is asked again later."
        if isinstance(e, (ValueError, http.client.HTTPException)):     # not JSON, or cut off on the way
            return "GitHub's answer couldn't be read. It is asked again later."
        return ("Couldn't reach GitHub (api.github.com). Check that the container can reach the internet; "
                "it is asked again later.")

    def check(self):
        """Ask GitHub now and keep the answer. Returns "" or what went wrong (also shown on the Updates page).
        While another check is asking, this one doesn't ask again: the answer on its way stands."""
        if not self.busy.acquire(blocking=False):
            return self.state.get("error") or ""
        try:
            return self._check()
        finally:
            self.busy.release()

    def _check(self):
        try:
            found, err = self._read(self.fetch()), ""
        except (OSError, ValueError, http.client.HTTPException) as e:   # HTTPError and timeouts are OSErrors
            found, err = None, self.reason(e)
        with self.lock:
            now = time.time()
            if err:
                self.state.update(error=err, next=now + RETRY)
            else:
                self.state.update(releases=found, checked=now, error="", next=now + DAY)
            self.state["tried"] = now
            newest = self.newer()
            told = newest and self.state.get("told") != newest[0]["version"]
            if told:                                # said once per version, not every day
                self.state["told"] = newest[0]["version"]
            self._save()
        if err:
            self.log(f"update check: {err}")
        elif told:
            self.log(f"update check: {self.app} {newest[0]['version']} is available (this is {self.version}); "
                     "the Updates page has what's new and how to update")
        return err

    def due(self, now=None):
        return self.auto() and (now or time.time()) >= float(self.state.get("next") or 0)

    def start(self):
        threading.Thread(target=self._loop, daemon=True, name="update-check").start()

    def _loop(self, sleep=time.sleep, forever=True):
        sleep(FIRST_WAIT)
        while True:
            try:
                if self.due():
                    self.check()
            except Exception as e:      # never stop the loop over one odd answer; the log says what it was
                self.log(f"update check failed: {type(e).__name__}: {e}")
            if not forever:
                return
            sleep(3600)

    # ---- what the buttons do

    def check_now(self):
        """The Check now button: asks GitHub, unless it was asked moments ago (then the last answer stands)."""
        if time.time() - float(self.state.get("tried") or 0) < CHECK_NOW_GAP:
            return self.state.get("error") or ""
        return self.check()

    def dismiss(self):
        newest = self.newer()
        if newest:
            with self.lock:
                self.state.update(dismissed=newest[0]["version"], dismissed_at=time.time())
                self._save()

    def set_auto(self, on):
        if self.fixed():
            return
        with self.lock:
            self.state["auto"] = bool(on)
            if on:
                self.state["next"] = 0      # due at the loop's next hourly look
            self._save()

    def post(self, path, value):
        """A POST to /updates/check, /updates/dismiss or /updates/auto (`value(name)` reads the form). Returns
        where to send the browser, or None for any other path. The caller has checked the login already."""
        if path == "/updates/check":
            self.check_now()
            return "/updates"
        if path == "/updates/dismiss":
            self.dismiss()
            return safe_back(value("back"))
        if path == "/updates/auto":
            self.set_auto(value("auto") == "on")
            return "/updates"
        return None

    # ---- what the pages show

    def banner(self, back="/"):
        """The banner under the menu when a newer version is out and it wasn't dismissed lately; else ""."""
        newest = self.newer()
        if not newest:
            return ""
        v = newest[0]["version"]
        if self.state.get("dismissed") == v and time.time() - float(self.state.get("dismissed_at") or 0) < SNOOZE:
            return ""
        return pk.banner(
            f'<b>{pk.esc(self.app)} {pk.esc(v)} is available</b> (this is {pk.esc(self.version)}). '
            '<a href="/updates">What\'s new and how to update</a>'
            '<form method="post" action="/updates/dismiss" style="display:inline;margin:0 0 0 10px">'
            f'<input type="hidden" name="back" value="{pk.esc(safe_back(back))}">'
            '<button style="padding:3px 10px;font-size:13px" title="Hide this for a week">Dismiss</button></form>',
            "info")

    def page(self):
        """The Updates page's body (the caller adds its menu and wraps it in its page)."""
        newest = self.newer()
        checked, error = self.state.get("checked"), self.state.get("error") or ""
        if newest:
            head = f"Version {pk.esc(newest[0]['version'])} is available"
        elif checked:
            head = "This is the newest version"
        else:
            head = "Couldn't check yet" if error else "Not checked yet"
        facts = [("This version", pk.esc(self.version), ""), ("Last checked", pk.esc(ago(checked) or "not yet"), "")]
        if self.fixed():
            facts.append(("Checks by itself", "Once a day" if self.auto() else "Off", ""))
        body = ""
        if error and float(self.state.get("tried") or 0) >= float(checked or 0):
            body += pk.note(pk.esc(error), pk.RED)
        body += pk.note("The check asks GitHub for the list of " + pk.esc(self.app) + " releases. Nothing about "
                        "your setup or library is sent.")
        action = ('<form method="post" action="/updates/check"><button class="primary">Check now</button></form>')
        if not self.fixed():
            on = self.auto()
            action += ('<form method="post" action="/updates/auto">'
                       f'<input type="hidden" name="auto" value="{"off" if on else "on"}">'
                       f'<button>{"Stop checking by itself" if on else "Check once a day by itself"}</button></form>')
        if self.fixed():
            body += pk.note(f"UPDATE_CHECK={self.fixed()} in the environment sets the daily check, so it can only be "
                            "changed there.")
        else:
            body += pk.note("It checks once a day by itself." if self.auto() else
                            "It doesn't check by itself; only Check now asks.")
            if not self.can_save():
                body += pk.note("There is no data folder it can write, so the switch and Dismiss last until the "
                                "next restart. UPDATE_CHECK=off in the environment turns the check off for good.")
        h = [pk.cards([pk.card(head, "", facts, body, action)])]
        if newest:
            h.append(pk.section("What's new", n=len(newest)))
            h.append(pk.cards([pk.card(f"Version {pk.esc(r['version'])}", pk.esc(r["date"]),
                                       body=f'<div class="notes">{notes_html(r["notes"]) or "No notes."}</div>',
                                       action=f'<a class="btn" href="{pk.esc(r["url"])}" target="_blank" '
                                              'rel="noopener noreferrer">Release page</a>') for r in newest]))
            h.append(self.how_to())
        return "".join(h)

    def how_to(self):
        """The steps to update, for each way the guides install the app."""
        docs = f"https://github.com/{self.repo}/blob/main/"
        v, app, image = pk.esc(self.newer()[0]["version"]), pk.esc(self.app), f"ghcr.io/{self.repo}"

        def guide(name, text):
            return f'<a class="btn" href="{docs}docs/{name}.md#updating" target="_blank" rel="noopener noreferrer">{text}</a>'

        steps = [
            pk.card("Docker Compose", "Docker Desktop on Windows or Mac, or Linux",
                    body="In a terminal, in the folder that holds your <code>compose.yaml</code>:"
                         '<pre class="cmd">docker compose pull\ndocker compose up -d</pre>',
                    action=guide("install-docker-desktop", "Docker Desktop guide") + guide("install-linux", "Linux guide")),
            pk.card("Unraid", body=f"On the <b>Docker</b> tab, click <b>Check for Updates</b> at the bottom, then "
                                   f"<b>apply update</b> next to {app}.", action=guide("install-unraid", "Unraid guide")),
            pk.card("A NAS container app", "Synology Container Manager, QNAP Container Station or Portainer",
                    body=f"Download the image <code>{pk.esc(image)}:latest</code> again and recreate the container "
                         "with it.", action=guide("install-nas", "NAS guide")),
        ]
        return (pk.section("How to update") + pk.cards(steps)
                + pk.note(f"If your Compose file or container app names a version, like <code>{pk.esc(image)}:"
                          f"{pk.esc(self.version)}</code>, change it to <code>{v}</code> first. Your settings and data "
                          f"are kept. If the new version gives trouble, <a href=\"{docs}README.md#back-up-roll-back-remove\" "
                          'target="_blank" rel="noopener noreferrer">Roll back</a> says how to go back.'))
