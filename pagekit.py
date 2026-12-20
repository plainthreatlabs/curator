"""Shared pieces for report emails and their web pages (standard library only).

The idea: the email is a short summary with a button to a web page,
and the page holds the detail and any actions. Both use the look below, so every report reads the same.

    import pagekit as pk
    html = pk.email_html("Missing media", "Monday 01 December", pk.tiles([...]) + more, button_to=("Open", url))
    pk.send_email(subject, text, html)                     # raises on SMTP failure; False if SMTP isn't set up
    pk.start_server(9713, MyHandler)                       # MyHandler subclasses pk.PageHandler
    self.reply(200, pk.page("Missing media", body, sub="Last check ..."), pk.HTML)

Emails use inline styles only (mail clients drop <style>); pages may add their own CSS with page(css=...).
"""
import hashlib
import hmac
import os
import re
import secrets
import smtplib
import ssl
import sys
import threading
import time
from email.message import EmailMessage
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# The mails' look: a light sheet, inline styles only. The fonts are ones devices already have, as a mail can't
# carry its own: LABEL is a DIN-style face for headings and figures, FONT a readable face for the text. The pages
# have a dark look of their own (PAGE_CSS below), which restyles these same pieces by their classes.
FONT = "Seravek,'Gill Sans Nova',Ubuntu,Calibri,'DejaVu Sans','Segoe UI',Roboto,sans-serif"
LABEL = ("Bahnschrift,'DIN Alternate','DIN 2014','Barlow Semi Condensed','Roboto Condensed',sans-serif-condensed,"
         "'Arial Narrow',sans-serif")   # single quotes inside: both go into style="..." attributes
GREEN, RED, BLUE, AMBER, GREY, INK = "#1b7342", "#bf3a1f", "#1a5dc4", "#9c5a00", "#5a646e", "#1f262d"
MUTED = "#5a646e"
LINE = "#cbd2d8"
PANEL, PLATE = "#e8ebed", "#1a2026"   # page background; the panel at the top
HTML = "text/html; charset=utf-8"

_ENV = {k: v.replace("﻿", "").strip() for k, v in os.environ.items()}
SMTP_HOST, SMTP_PORT = _ENV.get("SMTP_HOST", ""), int(_ENV.get("SMTP_PORT", "587"))
SMTP_USER, SMTP_PASS, REPORT_TO = _ENV.get("SMTP_USER", ""), _ENV.get("SMTP_PASS", ""), _ENV.get("REPORT_TO", "")


def esc(s):
    return escape(str(s if s is not None else ""))


# ---------------------------------------------------------------- building blocks (inline styles: email-safe)

def _tone(colour):
    """The name of one of the colours above, so a page's dark theme can give it its own shade."""
    return {GREEN: "green", RED: "red", BLUE: "blue", AMBER: "amber", GREY: "grey"}.get(colour, "ink")


def _dot(colour, size=8):
    return (f'<span class="dot t-{_tone(colour)}" style="display:inline-block;width:{size}px;height:{size}px;border-radius:50%;background:{colour};'
            f'margin-right:7px;vertical-align:1px"></span>')


def when(ts):
    """A moment as people say it: Fri, Dec 4 at 4:09 AM (the container's local time)."""
    return time.strftime("%a, %b %-d at %-I:%M %p", time.localtime(ts)) if ts else ""


def day(ts):
    """A date without a time: Fri, Dec 4."""
    return time.strftime("%a, %b %-d", time.localtime(ts)) if ts else ""


def _tile_open(it):
    pad = "padding:12px 14px"
    if len(it) > 3:   # a 4th value, "#section-id", makes the figure a link to that section of the page
        return f'<a class="tl" href="{esc(it[3])}" style="display:block;color:inherit;text-decoration:none;{pad}">'
    return f'<div style="{pad}">'


def _light(it):
    """How a figure shows beside a page's title: greyed out at zero."""
    return " data-off" if str(it[1]).strip() == "0" else ""


def tiles(items):
    """A row of figures: [(label, number, colour[, "#section"]), ...]. A 4th value links the figure to that section. One bordered strip, label over number.
    In a mail it stays a strip; when it opens a page's body (after the menu), page() shows it beside the title."""
    n = max(len(items), 1)
    cells = "".join(f'<td{_light(it)} data-tone="{_tone(it[2])}" style="--c:{esc("#e9edf0" if it[2] == INK else it[2])};width:{100 // n}%;padding:0;{"border-left:1px solid " + LINE + ";" if i else ""}vertical-align:top">'
                    + _tile_open(it) + f'<div style="font-size:13.5px;color:{MUTED};line-height:1.3">{esc(it[0])}</div>'
                    f'<div style="font-size:26px;font-weight:600;line-height:1.2;margin-top:3px;color:{it[2]}">{it[1]}</div>'
                    + ("</a>" if len(it) > 3 else "</div>") + "</td>" for i, it in enumerate(items))
    return ('<table class="tiles" role="presentation" width="100%" cellspacing="0" cellpadding="0" '
            f'style="margin:0 0 20px;border:1px solid {LINE};border-radius:8px;border-collapse:separate;background:#fff">'
            f'<tr>{cells}</tr></table>')


def section(title, colour=INK, n=None, anchor=""):
    """A section heading, optionally with a count. A colour other than the default adds a small status dot."""
    dot = _dot(colour) if colour != INK else ""
    extra = f' <span style="color:{MUTED};font-weight:400">{n}</span>' if n is not None else ""
    ident = f' id="{anchor}"' if anchor else ""
    return (f'<h2{ident} class="sec" style="scroll-margin-top:12px;font-family:{LABEL};font-size:18px;font-weight:600;margin:32px 0 10px;color:{INK};line-height:1.3">'
            f'{dot}{title}{extra}</h2>')


def badge(text, colour=GREY):
    """A status word with a coloured dot, e.g. badge("Failed", RED). Plain text, no pill."""
    return (f'<span class="badge t-{_tone(colour)}" style="display:inline-block;white-space:nowrap;font-size:13px;font-weight:500;color:{colour};'
            f'line-height:1.4">{_dot(colour, 7)}{esc(text)}</span>')


def button(label, url, colour=INK):
    return (f'<a href="{esc(url)}" style="display:inline-block;background:{colour};color:#fff;text-decoration:none;'
            f'font-weight:600;padding:10px 18px;border-radius:6px">{esc(label)}</a>')


def note(text, colour=MUTED):
    return f'<div class="pk-note" style="color:{colour};font-size:13px;margin-top:8px;line-height:1.5">{text}</div>'


def banner(text, kind="warn"):
    """A highlighted notice: kind 'warn' (amber: needs action soon), 'error' (red), 'ok' (green) or 'info' (grey:
    a lasting state such as a preview mode, which isn't a problem and so shouldn't look like one)."""
    style = {"warn": "background:#fbf3e2;border:1px solid #ecd9ad;",
             "info": f"background:#e3e7ea;border:1px solid {LINE};",
             "ok": "background:#eaf4ea;border:1px solid #c3dfc6;"}.get(kind, "background:#fbeae6;border:1px solid #efc3b9;")
    return f'<div class="banner k-{kind}" style="{style}padding:10px 14px;border-radius:6px;margin:12px 0;line-height:1.5">{text}</div>'


def empty(text):
    """The line shown when a list has nothing in it."""
    return f'<div class="pk-empty" style="color:{MUTED};padding:4px 0 8px">{text}</div>'


def footer(text):
    return (f'<div class="pk-footer" style="color:{MUTED};font-size:13.5px;margin-top:36px;border-top:1px solid {LINE};padding-top:12px;'
            f'line-height:1.5">{text}</div>')


def table(head, rows, cls="stack"):
    """A data table for pages. head: column labels ("" for a blank one). rows: lists of cell HTML, or (html, td_class).
    On a phone a "stack" table shows each row as a block; every cell but the first named column (the row's
    title) gets its column label above it. A td_class of "c" marks a checkbox cell, kept to the left."""
    first = next((i for i, h in enumerate(head) if h), None)
    out = []
    for r in rows:
        cells = []
        for i, c in enumerate(r):
            html, tdc = c if isinstance(c, tuple) else (c, "")
            lab = head[i] if i < len(head) and i != first else ""
            attrs = (f' class="{tdc}"' if tdc else "") + (f' data-label="{esc(lab)}"' if lab else "")
            cells.append(f"<td{attrs}>{html}</td>")
        out.append("<tr>" + "".join(cells) + "</tr>")
    th = "".join(f"<th>{esc(h)}</th>" for h in head)
    return (f'<table class="{cls}">' + (f"<thead><tr>{th}</tr></thead>" if any(head) else "")
            + "<tbody>" + "".join(out) + "</tbody></table>")


def card(title, sub="", facts=(), body="", action="", check="", badges="", href="", art=""):
    """One item on a page: a row in a list (the standard for lists of things; use it instead of a table).
    title/sub: bold name and small grey line under it. badges: HTML (pk.badge) shown under the title.
    facts: [(label, html, kind)] shown side by side (stacked on a phone); kind "new" makes the value green.
    body: HTML under the facts (reasons, notes, links). action: HTML for the buttons, at the bottom, or on the
    right beside a card with `art` (full width on a phone). check: a checkbox's HTML, shown left of the title.
    href: makes the title a link. art: a picture's HTML (a poster) left of everything else; its card's title is
    set as a film's name."""
    t = f'<a href="{esc(href)}">{title}</a>' if href else title
    out = (f'<div class="chead">{check}<div><div class="ctitle">{t}</div>'
           + (f'<div class="cgroup">{sub}</div>' if sub else "")
           + (f'<div class="cbadges">{badges}</div>' if badges else "") + '</div></div>')
    if facts:
        out += '<div class="facts">' + "".join(
            f'<div><span class="lab">{esc(lab)}</span><span class="val{" " + k if k else ""}">{val}</span></div>'
            for lab, val, k in facts) + '</div>'
    if body:
        out += f'<div class="cnotes">{body}</div>'
    act = f'<div class="cact">{action}</div>' if action else ""
    if art:
        return f'<div class="card art"><div class="cart">{art}</div><div class="cmain">{out}</div>{act}</div>'
    return f'<div class="card">{out}{act}</div>'


def cards(items):
    """Wrap card(...) strings in the one bordered list that holds them."""
    return '<div class="cards">' + "".join(items) + "</div>"


def nav(items, current="", label="Pages", kind="page", more=(), search=""):
    """The menu between an app's pages: items [(href, text[, count])]. The item whose href is `current` is
    marked as the one shown. A count (a number above 0) shows as a small figure beside the name. `more`: the
    pages used less often (settings and the like), folded under a button at the end. `search`: a small form,
    shown on the right. A page's menu goes in its top bar; kind "step" is the row of a setup's steps, shown
    under the title instead."""
    def link(it):
        href, text = it[0], it[1]
        n = it[2] if len(it) > 2 else 0
        return (f'<a href="{esc(href)}"' + (f' aria-current="{kind}"' if href == current else "") + f">{esc(text)}"
                + (f'<span class="count">{esc(n)}</span>' if n else "") + "</a>")
    links = "".join(map(link, items))
    if kind != "step":      # on a phone the links scroll sideways while search and the menu button stay in view
        links = f'<div class="links">{links}</div>'
    out = f'<nav class="nav{" steps" if kind == "step" else ""}" aria-label="{esc(label)}">' + links + search
    if more:
        here = any(h == current for h, *_ in more)
        out += (f'<details class="more"><summary aria-label="More pages"{" data-here" if here else ""}>'
                '<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" fill="none" stroke="currentColor" '
                'stroke-width="2" stroke-linecap="round"><path d="M4 7h16M4 12h16M4 17h16"/></svg></summary>'
                '<div class="menu">' + "".join(map(link, more)) + "</div></details>")
    return out + "</nav>"


def hint(text, more="", more_label="More about this"):
    """A field's help: one short line, and the rest folded away under `more_label` so the form stays short."""
    out = f'<div class="hint">{text}</div>'
    return out + (f'<details class="hint"><summary>{esc(more_label)}</summary>{more}</details>' if more else "")


def setup_code_hint(app, container, what="setup"):
    """Where the setup code (or another code from the log: `what`) is: the same words in every app."""
    return hint(f"It is in {esc(app)}'s log, on a line that starts with <code>{esc(what)} code:</code>. A new one is made "
                f"each time {esc(app)} starts.",
                f"In Docker Desktop: <b>Containers</b>, <b>{esc(container)}</b>, <b>Logs</b>. On a NAS: the container's "
                f"log in its container app. In a terminal: <code>docker logs {esc(container)}</code>.",
                "Where to find the log")


# ---------------------------------------------------------------- passwords

def hash_password(password, iterations=200_000):
    """A salted PBKDF2 hash to save in place of a page password."""
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, iterations)
    return f"pbkdf2_sha256${iterations}${salt.hex()}${dk.hex()}"


def password_ok(password, stored):
    """True when `password` matches a hash_password() result. False for anything malformed."""
    try:
        algo, n, salt, want = stored.split("$")
        n, salt = int(n), bytes.fromhex(salt)
    except (AttributeError, ValueError):
        return False
    if algo != "pbkdf2_sha256" or not 1000 <= n <= 5_000_000:
        return False
    return hmac.compare_digest(hashlib.pbkdf2_hmac("sha256", password.encode(), salt, n).hex(), want)


# ---------------------------------------------------------------- email

def email_html(title, sub, body, button_to=None):
    """The email shell. button_to=(label, url[, colour]) puts the link to the page right under the title."""
    top = (f'<div style="margin:0 0 20px">{button(*button_to)}{note("Opens on the home network only.")}</div>'
           if button_to else "")
    body = re.sub(r'<a class="tl"[^>]*>(.*?)</a>', r"\1", body, flags=re.S)   # tile links point into the page: dead in a mail
    # the hints are for pages; a mail client that doesn't know a custom property may drop the whole style
    body = re.sub(r' data-(?:off|tone="\w+")(?=[ >])', "", re.sub(r'style="--c:[^;"]*;', 'style="', body))
    return (f'<div style="font-family:{FONT};color:{INK};font-size:14.5px;line-height:1.5;max-width:620px;margin:0 auto">'
            f'<h2 style="margin:0 0 2px;font-family:{LABEL};font-size:22px;font-weight:600">{esc(title)}</h2>'
            f'<div style="color:{MUTED};font-size:13px;margin-bottom:16px">{esc(sub)}</div>{top}{body}</div>')


def smtp_ready():
    return bool(SMTP_HOST and SMTP_USER and SMTP_PASS and REPORT_TO)


def send_email(subject, text, html, test=False):
    """Send a text + HTML email to REPORT_TO. Returns False if SMTP isn't set up; raises if sending fails."""
    if not smtp_ready():
        return False
    msg = EmailMessage()
    msg["Subject"] = ("[Test] " if test else "") + subject
    msg["From"], msg["To"] = _ENV.get("SMTP_FROM") or SMTP_USER, REPORT_TO
    msg.set_content(text)
    msg.add_alternative(html, subtype="html")
    # 20 s per step, so a slow server fails before a caller's 60 s timeout makes it retry (and send twice).
    with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=20) as s:
        s.starttls(context=ssl.create_default_context())   # without a context, no certificate check
        s.login(SMTP_USER, SMTP_PASS)
        s.send_message(msg)
    return True


# ---------------------------------------------------------------- web page

# Pages have their own look, unlike the mails above: a dark screening-room theme. Film titles are set in a serif
# (Source Serif 4) and everything else in Figtree; both come with the app (fonts/, SIL Open Font License) and are
# served by it, so a page loads nothing from anywhere else. Without them it falls back to the device's fonts.
APP = {"name": "", "icon": ""}       # the app sets these: its name and logo at the left of every page's top bar
FONTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts")
FONT_FILES = ("figtree.woff2", "source-serif.woff2")
UI = "Figtree,system-ui,-apple-system,'Segoe UI',Roboto,sans-serif"
SERIF = "'Source Serif 4',Georgia,'Times New Roman',serif"

PAGE_CSS = f"""
@font-face{{font-family:Figtree;src:url(/fonts/figtree.woff2) format("woff2");font-weight:300 900;font-display:swap}}
@font-face{{font-family:'Source Serif 4';src:url(/fonts/source-serif.woff2) format("woff2");font-weight:500 700;font-display:swap}}
:root{{--night:#0f1422;--surface:#171e30;--raised:#20293f;--line:#2a3550;--line2:#3b4866;--text:#eef1f7;--soft:#c9d0de;
  --muted:#a3adc4;--faint:#8590aa;--amber:#f2a93b;--mint:#4fd1a1;--coral:#ff8a7a;--blue:#8ab4ff;color-scheme:dark}}
*{{box-sizing:border-box}}
body{{font-family:{UI};color:var(--text);background:var(--night);margin:0;font-size:15px;line-height:1.55;
  -webkit-text-size-adjust:100%;-webkit-font-smoothing:antialiased;font-variant-numeric:tabular-nums}}
a{{color:var(--blue);text-underline-offset:3px}}
:focus-visible{{outline:2px solid var(--amber)!important;outline-offset:2px}}
h2,h3{{text-wrap:balance}}

/* the top bar: the app's mark, the menu, and on the right a search */
.top{{position:sticky;top:0;z-index:10;background:rgba(15,20,34,.94);border-bottom:1px solid var(--line)}}
@supports (backdrop-filter:blur(8px)){{.top{{background:rgba(15,20,34,.82);backdrop-filter:blur(10px)}}}}
.top .in{{max-width:1236px;margin:0 auto;padding:0 28px;min-height:62px;display:flex;align-items:center;gap:26px}}
.brand{{display:flex;align-items:center;gap:10px;font-weight:700;font-size:17px;color:var(--text);text-decoration:none;
  letter-spacing:-.01em;flex:none}}
.brand img{{width:28px;height:28px;border-radius:7px;box-shadow:0 0 0 1px var(--line2)}}
.top .nav{{display:flex;align-items:stretch;align-self:stretch;flex:1;min-width:0}}
.top .links{{display:flex;align-items:stretch;gap:2px;min-width:0}}
.top .links>a{{display:flex;align-items:center;gap:7px;padding:0 11px;color:var(--muted);text-decoration:none;font-weight:600;
  font-size:14.5px;white-space:nowrap;border-bottom:2px solid transparent;margin-bottom:-1px}}
.top .links>a:hover{{color:var(--text)}}
.top .links>a[aria-current]{{color:var(--text);border-bottom-color:var(--amber)}}
.count{{display:inline-grid;place-items:center;min-width:20px;height:20px;padding:0 6px;border-radius:10px;background:var(--amber);
  color:#1d1405;font-size:12px;font-weight:700;line-height:1}}
details.more{{position:relative;margin:0 0 0 10px;display:flex;align-items:center}}
.search~details.more,.links+details.more{{margin-left:auto}}.search+details.more{{margin-left:10px}}
details.more summary{{list-style:none;width:38px;height:38px;border-radius:50%;display:grid;place-items:center;
  background:var(--raised);border:1px solid var(--line);color:var(--muted)}}
details.more summary::-webkit-details-marker{{display:none}}
details.more summary:hover,details.more[open] summary,details.more summary[data-here]{{color:var(--text);border-color:var(--line2)}}
details.more .menu{{position:absolute;right:0;top:46px;min-width:190px;background:var(--raised);border:1px solid var(--line2);
  border-radius:12px;padding:6px;box-shadow:0 16px 40px rgba(0,0,0,.45);display:flex;flex-direction:column}}
details.more .menu a{{padding:9px 12px;border-radius:8px;color:var(--soft);text-decoration:none;font-weight:600;font-size:14.5px}}
details.more .menu a:hover{{background:var(--surface);color:var(--text)}}
details.more .menu a[aria-current]{{color:var(--amber)}}
.search{{display:flex;align-items:center;margin:0 0 0 auto;flex:none;position:relative}}
.search input{{width:220px;height:38px;border-radius:999px;border:1px solid var(--line);background:var(--raised);
  padding:0 16px 0 38px;color:var(--text);font:inherit;font-size:14.5px;
  background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='16' height='16' viewBox='0 0 24 24' fill='none' stroke='%238590aa' stroke-width='2.2'%3E%3Ccircle cx='11' cy='11' r='7'/%3E%3Cpath d='m20 20-3.5-3.5'/%3E%3C/svg%3E");
  background-repeat:no-repeat;background-position:14px center}}
.search input::placeholder{{color:var(--faint)}}
.search button{{position:absolute;left:-9999px}}

/* the page: a big title, one line under it, and the figures on the right */
main{{max-width:1236px;margin:0 auto;padding:34px 28px 72px}}
.hero{{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:flex-end;gap:16px 32px;margin:0 0 26px}}
.hero form{{margin:0}}
h1{{margin:0;font-size:34px;font-weight:800;line-height:1.1;letter-spacing:-.025em}}
.sub{{color:var(--muted);font-size:15px;margin-top:6px}}
.hero table.tiles,.hero table.tiles tbody{{display:block;margin:0!important;border:0!important;background:none!important;width:auto}}
.hero table.tiles tr{{display:flex;flex-wrap:wrap;gap:8px 28px}}
.hero table.tiles td{{display:block;width:auto!important;border:0!important;padding:0!important;background:none}}
.hero table.tiles td>*{{display:flex!important;flex-direction:column-reverse;padding:0!important;color:inherit}}
.hero table.tiles td div{{color:var(--muted)!important;font-size:13px!important;margin:0!important;font-weight:500!important}}
.hero table.tiles td div:last-child{{color:var(--text)!important;font-size:25px!important;font-weight:700!important;
  letter-spacing:-.02em;line-height:1.15!important}}
.hero table.tiles td[data-tone=green] div:last-child{{color:var(--mint)!important}}
.hero table.tiles td[data-tone=red] div:last-child{{color:var(--coral)!important}}
.hero table.tiles td[data-tone=amber] div:last-child{{color:var(--amber)!important}}
.hero table.tiles td[data-off] div:last-child{{color:var(--faint)!important}}
.hero table.tiles a.tl:hover div:first-child{{color:var(--text)!important}}
.nav.steps{{display:flex;flex-wrap:wrap;gap:6px;margin:-8px 0 26px}}
.nav.steps a,.nav.steps span{{padding:5px 12px;border-radius:999px;font-size:13.5px;font-weight:600;color:var(--muted);
  text-decoration:none;border:1px solid var(--line);background:var(--surface)}}
.nav.steps span{{color:var(--faint);background:none}}
.nav.steps a[aria-current]{{background:var(--text);color:var(--night);border-color:var(--text)}}

/* sections and what is in them */
h2.sec{{font-family:{UI}!important;font-size:21px!important;font-weight:700!important;letter-spacing:-.015em;color:var(--text)!important;
  margin:40px 0 4px!important;scroll-margin-top:80px!important;display:flex;align-items:baseline;gap:9px}}
h2.sec>span:not(.dot){{color:var(--faint)!important;font-weight:600!important;font-size:17px}}
h2.sec .dot{{align-self:center;margin-right:0!important}}
main>h2.sec:first-child,main>.banner+h2.sec{{margin-top:8px!important}}
.dot.t-green{{background:var(--mint)!important}}.dot.t-red{{background:var(--coral)!important}}
.dot.t-amber{{background:var(--amber)!important}}.dot.t-blue{{background:var(--blue)!important}}.dot.t-grey{{background:var(--faint)!important}}
.badge{{display:inline-flex!important;align-items:center;gap:6px;padding:2px 10px;border-radius:999px;font-weight:700!important;
  font-size:12.5px!important;color:var(--soft)!important;background:rgba(163,173,196,.12)}}
.badge .dot{{display:none!important}}
.badge.t-green{{color:var(--mint)!important;background:rgba(79,209,161,.12)}}
.badge.t-red{{color:var(--coral)!important;background:rgba(255,138,122,.12)}}
.badge.t-amber{{color:var(--amber)!important;background:rgba(242,169,59,.12)}}
.badge.t-blue{{color:var(--blue)!important;background:rgba(138,180,255,.12)}}
.banner{{border-radius:12px!important;padding:12px 16px!important;margin:0 0 22px!important;color:var(--text);
  background:var(--surface)!important;border:1px solid var(--line)!important}}
.banner.k-warn{{background:rgba(242,169,59,.08)!important;border-color:rgba(242,169,59,.3)!important}}
.banner.k-error{{background:rgba(255,138,122,.08)!important;border-color:rgba(255,138,122,.35)!important}}
.banner.k-ok{{background:rgba(79,209,161,.07)!important;border-color:rgba(79,209,161,.3)!important}}
.banner a{{color:inherit}}
.pk-empty{{color:var(--muted)!important;padding:18px 20px!important;background:var(--surface);border:1px dashed var(--line2);border-radius:14px}}
.pk-note,.pk-footer{{color:var(--muted)!important}}.pk-footer{{border-top-color:var(--line)!important}}
.small,.hint{{color:var(--muted)}}.small{{font-size:13px}}
code{{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:.88em;background:var(--raised);
  border-radius:4px;padding:1px 6px;color:var(--soft)}}
pre{{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:12.5px;background:var(--surface);
  border:1px solid var(--line);border-radius:10px;padding:12px 14px;overflow:auto}}
ul,ol{{padding-left:20px}}

/* lists of things: one rounded panel, a row each */
.cards{{background:var(--surface);border:1px solid var(--line);border-radius:16px;margin:12px 0 22px;overflow:hidden}}
.card{{padding:16px 20px;border-top:1px solid var(--line)}}.card:first-child{{border-top:0}}
.card.art{{display:grid;grid-template-columns:auto minmax(0,1fr) auto;gap:4px 20px;align-items:start}}
.card.art>.cact{{flex-direction:column;margin:0;min-width:150px;align-self:center}}
.cart img,.cart .poster{{display:block;width:64px;height:96px;border-radius:8px;object-fit:cover;background:var(--raised);
  box-shadow:0 6px 18px rgba(0,0,0,.35)}}
.cart .poster.none{{display:grid;place-items:center;font-weight:800;font-size:14px;color:var(--soft);border:1px solid var(--line2);box-shadow:none;text-align:center;overflow-wrap:anywhere;padding:4px}}
.chead{{display:flex;gap:12px;align-items:flex-start}}
.chead input[type=checkbox]{{width:22px;height:22px;margin:1px 0 0;flex:none}}
.ctitle{{font-size:16.5px;font-weight:700;line-height:1.3;overflow-wrap:anywhere}}
.card.art .ctitle{{font-family:{SERIF};font-size:20px;font-weight:600;letter-spacing:-.005em}}
.ctitle a{{color:var(--text);text-decoration:none}}.ctitle a:hover{{text-decoration:underline}}
.cgroup{{font-size:13.5px;color:var(--muted);margin-top:3px}}
.cbadges{{margin-top:8px;display:flex;flex-wrap:wrap;gap:6px 8px}}
.facts{{display:flex;flex-wrap:wrap;gap:6px 32px;margin:10px 0 0}}
.facts>div{{min-width:0}}
.facts .lab{{display:block;font-size:12.5px;color:var(--faint)}}
.facts .val{{display:block;font-size:14.5px;overflow-wrap:anywhere}}
.facts .val.new{{color:var(--mint);font-weight:600}}
.cnotes{{margin-top:8px;font-size:14.5px;line-height:1.55;max-width:68ch;color:var(--soft)}}
.cact{{margin-top:12px;display:flex;gap:8px;flex-wrap:wrap}}.cact form{{margin:0}}
.card.art>.cact form,.card.art>.cact button{{width:100%}}
.bar{{display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin:12px 0 20px}}

/* buttons and fields */
button,a.btn{{font:inherit;font-size:14px;font-weight:700;border-radius:10px;padding:0 16px;min-height:40px;cursor:pointer;
  border:1px solid var(--line2);background:var(--raised);color:var(--text);display:inline-flex;align-items:center;
  justify-content:center;gap:6px;text-decoration:none;line-height:1.2}}
button:hover,a.btn:hover{{border-color:#55638a}}
button.primary{{background:var(--amber);border-color:var(--amber);color:#1d1405}}button.primary:hover{{background:#f6b95a}}
button.guess{{background:rgba(242,169,59,.1);border:1.5px solid var(--amber);color:var(--amber)}}
button.danger{{color:var(--coral)}}button.danger:hover{{border-color:var(--coral)}}
button[disabled]{{opacity:.55;cursor:default}}
input:not([type]),input[type=text],input[type=search],input[type=password],input[type=number],input[type=date],
input[type=url],input[type=email],textarea,select{{font:inherit;padding:9px 12px;border:1px solid var(--line2);border-radius:10px;
  background:var(--night);color:var(--text);max-width:100%}}
input::placeholder,textarea::placeholder{{color:var(--faint)}}
input[type=checkbox],input[type=radio]{{width:18px;height:18px;margin:2px 0 0;accent-color:var(--amber)}}
.flabel,legend{{display:block;font-weight:700;font-size:13.5px;color:var(--text);padding:0;margin:14px 0 6px}}
.flabel .n,legend .n{{color:var(--faint);font-weight:500}}
fieldset{{border:0;padding:0;margin:0;min-width:0}}
summary{{cursor:pointer;color:var(--muted);font-weight:600}}details{{margin:10px 0}}
.hint{{font-size:13px;line-height:1.5;max-width:70ch;margin-top:4px}}
details.hint{{margin:2px 0 0}}details.hint summary{{font-size:13px}}details.hint[open] summary{{margin-bottom:2px}}

/* tables, where a page still has one */
table{{border-collapse:collapse;width:100%;margin:4px 0 18px}}
th{{text-align:left;font-size:12px;font-weight:700;color:var(--faint);padding:8px 12px;border-bottom:1px solid var(--line)}}
table:not(.tiles) td{{text-align:left;padding:10px 12px;border-bottom:1px solid var(--line);vertical-align:top;overflow-wrap:anywhere}}
table:not(.tiles) tr:last-child td{{border-bottom:0}}
td.c{{width:32px}}
main table.tiles{{background:var(--surface)!important;border:1px solid var(--line)!important;border-radius:14px!important}}
main table.tiles td{{border-color:var(--line)!important}}
main table.tiles td div{{color:var(--muted)!important}}main table.tiles td div:last-child{{color:var(--text)!important}}

@media (max-width:900px){{
  .search{{display:none}}
}}
@media (max-width:700px){{
  .top .in{{padding:0 12px;gap:12px;min-height:54px}}
  .brand span{{display:none}}
  .top .links{{overflow-x:auto;scrollbar-width:none}}.top .links>a{{padding:0 9px;font-size:14px}}
  details.more{{position:static;flex:none}}details.more .menu{{right:12px;top:58px}}
  main{{padding:22px 16px 48px}}
  h1{{font-size:28px}}
  .cards{{border-radius:14px}}
  .card{{padding:14px 16px}}
  .card.art{{grid-template-columns:auto minmax(0,1fr);gap:4px 14px}}
  .card.art>.cact{{grid-column:1/-1;flex-direction:row;min-width:0;margin-top:10px}}
  .card.art>.cact form{{flex:1}}
  .cart img,.cart .poster{{width:52px;height:78px}}
  .facts{{flex-direction:column;gap:6px}}
  .cact,.cact form{{width:100%}}.cact button{{width:100%;min-height:44px}}
  .bar{{flex-direction:column;align-items:stretch}}.bar button{{width:100%;min-height:44px}}
  table.stack thead{{display:none}}
  table.stack,table.stack tbody,table.stack tr,table.stack td{{display:block;width:auto!important}}
  table.stack tr{{position:relative;padding:12px 0;border-bottom:1px solid var(--line)}}
  table.stack tr:last-child{{border-bottom:0}}
  table.stack td{{border:0!important;padding:2px 0!important}}
  table.stack td[data-label]::before{{content:attr(data-label);display:block;font-size:12px;color:var(--faint);margin-top:8px}}
  table.stack td.c{{position:absolute;left:0;top:12px}}
  table.stack td.c~td{{padding-left:30px!important}}
}}
"""


def page(title, body, sub="", action="", css="", js="", refresh=None, width=None, search=""):
    """A full page. The top bar holds the app's mark, the menu (a pk.nav the body opens with) and `search` (a
    small form) on the right. Under it: the title, the subtitle, and on the right `action` (e.g. a button) and
    the figures (pk.tiles) the body opens with, after the menu. A setup's row of steps goes under the title.
    `width`: a narrower column for a page of text or a form; it keeps to the left edge of the wide one, under
    the app's mark."""
    navs, steps, lights, notes = "", "", "", ""
    while m := re.match(r'\s*(<nav class="nav[ "].*?</nav>|<table class="tiles".*?</table>'
                        r'|<div class="banner [^"]*"[^>]*>(?:(?!<div\b).)*?</div>)', body, re.S):
        if m.group(1).startswith('<nav class="nav steps'):
            steps += m.group(1)
        elif m.group(1).startswith("<nav"):
            navs += m.group(1)
        elif m.group(1).startswith("<div"):     # a notice under the menu (a new version) mustn't keep the figures
            notes += m.group(1)                 # out of the title row; it stays at the top of the page's body
        elif not lights:
            lights = m.group(1)
        else:
            break
        body = body[m.end():]
    body = notes + body
    brand = (f'<a class="brand" href="/">' + (f'<img src="{esc(APP["icon"])}" alt="">' if APP["icon"] else "")
             + f'<span>{esc(APP["name"])}</span></a>' if APP["name"] else "")
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            + (f'<meta http-equiv="refresh" content="{refresh}">' if refresh else "")
            + f'<title>{esc(title)}{" · " + esc(APP["name"]) if APP["name"] else ""}</title>'
            f'<style>{PAGE_CSS}{f"main>*{{max-width:{width}px}}" if width else ""}{css}</style></head><body>'
            f'<header class="top"><div class="in">{brand}{navs}{search}</div></header><main>'
            f'<div class="hero"><div><h1>{esc(title)}</h1>' + (f'<div class="sub">{sub}</div>' if sub else "") + '</div>'
            f'{lights}{action}</div>{steps}'
            f'{body}</main>' + (f'<script>{js}</script>' if js else "") + '</body></html>')


_FONTS = {}


def font(name):
    """A bundled font file's bytes (read once), or None for a name that isn't one."""
    if name not in FONT_FILES:
        return None
    if name not in _FONTS:
        try:
            with open(os.path.join(FONTS_DIR, name), "rb") as f:
                _FONTS[name] = f.read()
        except OSError:
            return None
    return _FONTS[name]


# Sent with every reply: no other site may show a page in a frame (a hidden frame is how a click gets stolen),
# and a browser may not guess a reply's type. A handler's own header of the same name wins.
SECURITY_HEADERS = {"X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY",
                    "Content-Security-Policy": "frame-ancestors 'none'", "Referrer-Policy": "same-origin"}


class PageHandler(BaseHTTPRequestHandler):
    """Base for a report page's handler: reply() helper, quiet logging, and GET /health for a health check or uptime monitor.
    Subclasses implement get(path) and, if needed, do_POST."""

    def log_message(self, *a):
        pass

    def reply(self, code, body, ctype="text/plain; charset=utf-8", headers=()):
        self.reply_bytes(code, body.encode(), ctype, headers)

    def reply_bytes(self, code, data, ctype, headers=()):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        for k, v in {**SECURITY_HEADERS, **dict(headers)}.items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/health":
            return self.reply(200, "ok")
        if path.startswith("/fonts/"):    # no login: the open-licence files that come with the app, nothing of yours
            data = font(path[7:])
            if data is None:
                return self.reply(404, "not found")
            return self.reply_bytes(200, data, "font/woff2", {"Cache-Control": "public, max-age=604800"})
        try:
            if self.get(path) is False:
                self.reply(404, "not found")
        except Exception as e:      # the reason goes to the log, not to whoever asked for the page
            print(f"page failed: {path[:200]!r}: {type(e).__name__}: {e}", file=sys.stderr, flush=True)
            self.reply(500, "The page failed. The reason is in the container's log.")

    def get(self, path):
        return False


def start_server(port, handler):
    srv = ThreadingHTTPServer(("0.0.0.0", port), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv
