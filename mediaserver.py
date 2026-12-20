"""The media server Curator works on: Plex, Jellyfin or Emby, behind one small interface.

Curator's sorting only needs a few things from the server: the libraries, each title's public facts and
labels, a way to set a label or a summary, and a library rescan. Each class below gives those in the same
shape, so the rest of Curator never asks which server it is talking to.

A title is a dict:
    id       the server's own id for the item (changes when the files move)
    key      what the title is, the same before and after a move (Plex: its guid; Jellyfin/Emby: its
             TMDb/TVDB/IMDb id, e.g. "movie:tmdb:900001")
    title, year, rating, genres, studio, summary, labels
    ids      {"tmdb": "900001", "tvdb": ..., "imdb": ...} as far as the server knows them

Labels are Plex labels, and tags on Jellyfin and Emby. Standard library only.
"""
import itertools
import json
import re
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request


def trust(ca_file):
    """Also trust the certificates in `ca_file` (PEM) on every HTTPS call Curator makes with urllib, here and in
    the other modules. It is how a server with a self-signed certificate, or one from a CA of your own, is
    reached without switching the check off; the usual public authorities stay trusted. Raises OSError (which
    ssl.SSLError is) when the file can't be read or holds no certificate."""
    ctx = ssl.create_default_context()
    ctx.load_verify_locations(cafile=ca_file)
    urllib.request.install_opener(urllib.request.build_opener(urllib.request.HTTPSHandler(context=ctx)))


def http_json(url, method="GET", headers=None, timeout=60, body=None, tries=3):
    """One JSON request, retried (twice, unless `tries` says otherwise) on a busy or unreachable server. An empty answer is {}."""
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Accept": "application/json", **({"Content-Type": "application/json"} if data else {}), **(headers or {})}
    req = urllib.request.Request(url, method=method, headers=headers, data=data)
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                raw = r.read()
                return json.loads(raw) if raw.strip() else {}
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and attempt < tries - 1:
                time.sleep(5 * (attempt + 1))
                continue
            raise
        except urllib.error.URLError:
            if attempt < tries - 1:
                time.sleep(5 * (attempt + 1))
                continue
            raise


POSTER_W, POSTER_H = 240, 360         # twice the size a page shows, for sharp posters on a phone
POSTER_MAX = 2_000_000                  # bytes: a poster this small never needs more
POSTER_TIMEOUT = 15


class _Refuse(urllib.request.HTTPRedirectHandler):
    """A poster request carries the server's key in its headers; a redirect would hand it to another address."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise urllib.error.HTTPError(req.full_url, code, f"redirected to another address ({code}); not followed",
                                     headers, fp)


NO_REDIRECTS = urllib.request.build_opener(_Refuse)


def fetch_image(url, headers):
    """An image's bytes: one try, a short timeout, and refused when it is too big or isn't a JPEG, PNG or WebP
    (a server's error page is not a picture)."""
    with NO_REDIRECTS.open(urllib.request.Request(url, headers=headers), timeout=POSTER_TIMEOUT) as r:
        data = r.read(POSTER_MAX + 1)
    if len(data) > POSTER_MAX:
        raise ValueError(f"poster larger than {POSTER_MAX} bytes")
    if not image_type(data):
        raise ValueError("not a JPEG, PNG or WebP image")
    return data


def image_type(data):
    """The content type of a JPEG, PNG or WebP image's bytes, or None for anything else."""
    if data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


class Plex:
    kind, name = "plex", "Plex"
    TYPES = {"movie": 1, "tv": 2, "episode": 4}
    tries, timeout = 3, 60        # the setup page lowers both, so a wrong address answers quickly

    def __init__(self, url, token):
        self.url, self.token = url, token

    def call(self, path, method="GET", **params):
        """One Plex API call; library listings are fetched in pages."""
        q = urllib.parse.urlencode(params, safe="[]-.:/,")
        url = f"{self.url}{path}" + (("&" if "?" in path else "?") + q if q else "")
        headers = {"X-Plex-Token": self.token, "X-Plex-Client-Identifier": "curator",
                   "X-Plex-Product": "Curator"}
        if method == "GET" and path.endswith(("/all", "/allLeaves", "/collections", "/children")):
            return self._listing(url, headers)
        data = http_json(url, method, headers, self.timeout, tries=self.tries)
        return data.get("MediaContainer", data) if isinstance(data, dict) else data

    @staticmethod
    def _listing(url, headers, page_size=500):
        """A whole library listing, fetched in pages: Plex warns that unpaged ones will get HTTP 400."""
        items = []
        while True:
            data = http_json(url, "GET", {**headers, "X-Plex-Container-Start": str(len(items)),
                                          "X-Plex-Container-Size": str(page_size)})
            box = data.get("MediaContainer", data)
            page = box.get("Metadata") or []
            items += page
            if not page or len(items) >= box.get("totalSize", len(items)):
                return {**box, "Metadata": items, "size": len(items)}

    @staticmethod
    def title(meta):
        ids = {}
        for g in meta.get("Guid") or []:
            scheme, _, value = g["id"].partition("://")
            ids.setdefault(scheme, value)
        rk = meta["ratingKey"]
        return {"id": rk, "key": meta.get("guid") or f"rk:{rk}", "title": meta.get("title"), "year": meta.get("year"),
                "rating": meta.get("contentRating"), "genres": [t["tag"] for t in meta.get("Genre") or []],
                "studio": meta.get("studio"), "summary": meta.get("summary"),
                "labels": [t["tag"] for t in meta.get("Label") or []], "ids": ids, "thumb": meta.get("thumb")}

    def libraries(self):
        return {s["title"]: s["key"] for s in self.call("/library/sections").get("Directory") or []}

    def _full(self, listed):
        """The item with all its fields (a listing leaves out labels), or None if it has just gone."""
        try:
            return (self.call(f"/library/metadata/{listed['ratingKey']}").get("Metadata") or [listed])[0]
        except urllib.error.HTTPError as e:
            if e.code == 404:   # gone since the listing (a move or rescan in progress): next run
                return None
            raise

    def titles(self, lib, kind, only=""):
        """Every movie or show of one library. `only`: just the one with that exact title."""
        for it in self.call(f"/library/sections/{lib}/all", type=self.TYPES[kind]).get("Metadata") or []:
            if only and only.lower() != (it.get("title") or "").lower():
                continue
            meta = self._full(it)
            if meta:
                yield self.title(meta)

    def find(self, lib, kind, key):
        """The items in one library that are the title `key`."""
        out = []
        for m in self.call(f"/library/sections/{lib}/all", type=self.TYPES[kind], guid=key).get("Metadata") or []:
            if m.get("guid") != key:   # never touch a title Plex returned despite the filter
                continue
            meta = self._full(m)
            if meta:
                out.append(self.title(meta))
        return out

    def set_labels(self, lib, kind, title, add=(), remove=()):
        """Plex capitalizes labels ("Ai-kids") and adds rather than replaces, so `remove` names them as stored."""
        path, ids = f"/library/sections/{lib}/all", {"type": self.TYPES[kind], "id": title["id"]}
        if remove:
            self.call(path, "PUT", **ids, **{"label[].tag.tag-": ",".join(remove)})
        for label in add:
            self.call(path, "PUT", **ids, **{"label[0].tag.tag": label})

    def set_summary(self, lib, kind, item_id, text, locked):
        """locked: Plex keeps our text through its metadata refreshes; unlocked, it manages the field again."""
        self.call(f"/library/sections/{lib}/all", "PUT", type=self.TYPES[kind], id=item_id,
                  **{"summary.value": text, "summary.locked": 1 if locked else 0})

    def episodes(self, show_id):
        return [{"id": e["ratingKey"], "summary": e.get("summary")}
                for e in self.call(f"/library/metadata/{show_id}/allLeaves").get("Metadata") or []]

    def refresh(self, lib):
        self.call(f"/library/sections/{lib}/refresh")

    # ---- the match check and the logo check (curator.py: fix_matches, check_logos)
    AGENTS = {"movie": "tv.plex.agents.movie", "tv": "tv.plex.agents.series"}
    language = "en-US"            # for Fix Match searches; Curator sets it from PLEX_LANGUAGE

    def matched(self, lib, kind):
        """Every title of one library, as the match check needs it: its folders (several when Plex merged titles),
        the ids it is matched to, `stale` when the match is not from Plex's current agents, and the rating and
        poster it shows now (for the Review page's card of a wrong match)."""
        for i in self.call(f"/library/sections/{lib}/all", includeGuids=1).get("Metadata") or []:
            if kind == "movie":
                paths = [p.get("file", "").rsplit("/", 1)[0] for m in i.get("Media") or [] for p in m.get("Part") or []]
            else:   # shows: the folder is only on the item itself
                full = (self.call(f"/library/metadata/{i['ratingKey']}").get("Metadata") or [{}])[0]
                paths = [loc.get("path", "") for loc in full.get("Location") or []]
            yield {"id": i["ratingKey"], "title": i.get("title"), "year": i.get("year"),
                   "folders": list(dict.fromkeys(paths)), "ids": self.title(i)["ids"],
                   "stale": not (i.get("guid") or "").startswith("plex://"),
                   "rating": i.get("contentRating"), "thumb": i.get("thumb")}

    def split(self, item_id):
        """Undo a merge: each file of the item becomes its own title again."""
        self.call(f"/library/metadata/{item_id}/split", "PUT")

    def rematch(self, item_id, kind, scheme, want):
        """Plex's Fix Match, to the entry its search returns for 'tmdb-<id>' / 'tvdb-<id>' (always that exact
        title). Returns the result for the log; it starts with "fixed" when it worked."""
        hits = self.call(f"/library/metadata/{item_id}/matches", manual=1, agent=self.AGENTS[kind],
                         language=self.language, title=f"{scheme}-{want}").get("SearchResult") or []
        if not hits:
            return f"no Plex entry for {scheme}-{want}"
        h = hits[0]
        self.call(f"/library/metadata/{item_id}/match", "PUT", guid=h["guid"], name=h.get("name", ""), year=h.get("year", ""))
        for _ in range(12):    # Plex refreshes the metadata in the background
            time.sleep(5)
            try:
                meta = (self.call(f"/library/metadata/{item_id}", includeGuids=1).get("Metadata") or [{}])[0]
            except urllib.error.HTTPError as e:
                if e.code == 404:   # Plex merged it into an item it already had for that title (a duplicate copy)
                    return "fixed (merged with the copy already in Plex)"
                raise
            if any(g["id"] == f"{scheme}://{want}" for g in meta.get("Guid") or []):
                return "fixed"
        return "matched, but Plex still shows the old id after 60 s"

    def logos(self, lib, kind):
        """Each title with its clear logo: `url` is None without one, and changes when Plex refreshes the art."""
        for i in self.call(f"/library/sections/{lib}/all", type=self.TYPES[kind]).get("Metadata") or []:
            yield {"id": i["ratingKey"], "title": i.get("title"), "year": i.get("year"), "aka": i.get("originalTitle"),
                   "url": next((im["url"] for im in i.get("Image") or [] if im.get("type") == "clearLogo"), None)}

    def logo_choices(self, item_id):
        """Addresses of the other logos Plex has for the title."""
        return [c["key"] for c in self.call(f"/library/metadata/{item_id}/clearLogos").get("Metadata") or []
                if not c.get("selected")]

    def pick_logo(self, item_id, url):
        """Selecting a logo also locks it, so a refresh can't bring the wrong one back."""
        req = urllib.request.Request(f"{self.url}/library/metadata/{item_id}/clearLogo?" + urllib.parse.urlencode({"url": url}),
                                     method="PUT", headers={"X-Plex-Token": self.token})
        urllib.request.urlopen(req, timeout=60).read()

    def image(self, path):
        """Bytes of an image the server itself serves."""
        req = urllib.request.Request(self.url + path, headers={"X-Plex-Token": self.token})
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.read()

    POSTER = re.compile(r"/library/metadata/\d+/thumb(/\d+)?")

    def poster(self, thumb):
        """A title's poster, made small by Plex itself; None for an address that isn't a poster's."""
        if not isinstance(thumb, str) or not self.POSTER.fullmatch(thumb):
            return None
        return fetch_image(f"{self.url}/photo/:/transcode?" + urllib.parse.urlencode(
            {"width": POSTER_W, "height": POSTER_H, "minSize": 1, "upscale": 1, "url": thumb}), {"X-Plex-Token": self.token})


class Jellyfin:
    kind, name = "jellyfin", "Jellyfin"
    ITEM = {"movie": "Movie", "tv": "Series"}
    FIELDS = "ProviderIds,Overview,Genres,Studios,Tags,ProductionYear,OfficialRating"   # Emby lists the last two only when asked
    tries, timeout = 3, 60

    def __init__(self, url, key):
        self.url, self.key = url, key
        self._user = None

    def _headers(self):
        return {"Authorization": f'MediaBrowser Token="{self.key}"'}

    def call(self, path, method="GET", body=None, **params):
        q = urllib.parse.urlencode(params)
        return http_json(f"{self.url}{path}" + (("&" if "?" in path else "?") + q if q else ""), method,
                         self._headers(), self.timeout, body, self.tries)

    def user(self):
        """An administrator's id: single items are read through a user's view of the library."""
        if not self._user:
            users = self.call("/Users")
            admin = next((u for u in users if (u.get("Policy") or {}).get("IsAdministrator")), None)
            if not (admin or users):
                raise RuntimeError(f"{self.name} has no users")
            self._user = (admin or users[0])["Id"]
        return self._user

    def title(self, it):
        kind = "tv" if it.get("Type") == "Series" else "movie"
        ids = self._ids(it)
        prefer = ("tvdb", "tmdb", "imdb") if kind == "tv" else ("tmdb", "imdb", "tvdb")
        key = next((f"{kind}:{s}:{ids[s]}" for s in prefer if ids.get(s)), f"{self.kind}:{it['Id']}")
        studios = [s.get("Name") for s in it.get("Studios") or [] if s.get("Name")]
        tag = (it.get("ImageTags") or {}).get("Primary")
        return {"id": it["Id"], "key": key, "title": it.get("Name"), "year": it.get("ProductionYear"),
                "rating": it.get("OfficialRating"), "genres": list(it.get("Genres") or []),
                "studio": studios[0] if studios else None, "summary": it.get("Overview"),
                "labels": self._tags(it), "ids": ids,
                "thumb": f"/Items/{it['Id']}/Images/Primary?" + urllib.parse.urlencode({"tag": tag}) if tag else None}

    def libraries(self):
        return {f["Name"]: f["ItemId"] for f in self.call("/Library/VirtualFolders") if f.get("ItemId")}

    def _items(self, lib, kind, fields, page_size=500, **more):
        """Every movie or show of one library, fetched in pages. `Recursive="false"`: only those directly in
        the library's folders."""
        more = {"Recursive": "true", **more}
        start = 0
        while True:
            box = self.call("/Items", ParentId=lib, IncludeItemTypes=self.ITEM[kind],
                            Fields=fields, StartIndex=start, Limit=page_size, **more)
            page = box.get("Items") or []
            yield from page
            start += len(page)
            if not page or start >= box.get("TotalRecordCount", start):
                return

    def titles(self, lib, kind, only="", page_size=500):
        for it in self._items(lib, kind, self.FIELDS, page_size):
            if not only or only.lower() == (it.get("Name") or "").lower():
                yield self.title(it)

    def find(self, lib, kind, key):
        return [t for t in self.titles(lib, kind) if t["key"] == key]

    def _full(self, item_id):
        """The whole item, which is what an update has to send back."""
        return self.call(f"/Users/{self.user()}/Items/{item_id}")

    def _update(self, item_id, change):
        item = self._full(item_id)
        change(item)
        self.call(f"/Items/{item_id}", "POST", body=item)

    @staticmethod
    def _tags(item):
        return list(item.get("Tags") or [])

    def _set_tags(self, item, tags):
        item["Tags"] = tags

    def set_labels(self, lib, kind, title, add=(), remove=()):
        """Tags also hold the keywords the server fetched for the title; those stay. The tags are then locked,
        or a "replace all metadata" refresh would swap them for the fetched ones and drop ours."""
        def change(item):
            gone = {r.lower() for r in remove}
            tags = [t for t in self._tags(item) if t.lower() not in gone]
            self._set_tags(item, tags + [a for a in add if a.lower() not in {t.lower() for t in tags}])
            item["LockedFields"] = [f for f in item.get("LockedFields") or [] if f != "Tags"] + ["Tags"]
        self._update(title["id"], change)

    def set_summary(self, lib, kind, item_id, text, locked):
        """locked: "Overview" joins the item's locked fields, so a metadata refresh keeps our text."""
        def change(item):
            item["Overview"] = text
            fields = [f for f in item.get("LockedFields") or [] if f != "Overview"]
            item["LockedFields"] = fields + (["Overview"] if locked else [])
        self._update(item_id, change)

    def episodes(self, show_id):
        box = self.call(f"/Shows/{show_id}/Episodes", UserId=self.user(), Fields="Overview")
        return [{"id": e["Id"], "summary": e.get("Overview")} for e in box.get("Items") or []]

    def refresh(self, lib):
        # The two modes are what the server's own "Scan library files" sends. Without them a folder that is new
        # to the library (a title that was just moved in) becomes a bare item: no rating, no genres, no ids.
        self.call(f"/Items/{lib}/Refresh", "POST", Recursive="true", MetadataRefreshMode="Default",
                  ImageRefreshMode="Default")

    # ---- the match check and the logo check (curator.py: fix_matches, check_logos)
    @staticmethod
    def _ids(it):
        return {k.lower(): str(v) for k, v in (it.get("ProviderIds") or {}).items() if v}

    def matched(self, lib, kind):
        """Every title of one library, as the match check needs it: its folder, the ids it is matched to, and the
        rating and poster it shows now. A title is one folder here; files in two folders are never merged into one
        title as on Plex."""
        fields, seen = "Path,ProviderIds,ProductionYear,OfficialRating", set()
        listed = [self._items(lib, kind, fields)]
        if kind == "tv":
            # Jellyfin's full listing shows only one of two shows that carry the same ids, so a show wrongly
            # matched to one already in the library is missing from it. The library's own folder lists both.
            listed.append(self._items(lib, kind, fields, Recursive="false"))
        for it in itertools.chain(*listed):
            if it["Id"] in seen or it.get("Type", self.ITEM[kind]) != self.ITEM[kind]:
                continue
            seen.add(it["Id"])
            path = it.get("Path") or ""
            folder = path.rsplit("/", 1)[0] if kind == "movie" else path   # a movie's path is its file
            tag = (it.get("ImageTags") or {}).get("Primary")
            yield {"id": it["Id"], "title": it.get("Name"), "year": it.get("ProductionYear"),
                   "folders": [folder] if folder else [], "ids": self._ids(it), "stale": False,
                   "rating": it.get("OfficialRating"),
                   "thumb": f"/Items/{it['Id']}/Images/Primary?" + urllib.parse.urlencode({"tag": tag}) if tag else None}

    def rematch(self, item_id, kind, scheme, want):
        """Identify: search by the id, then apply the hit that carries it (and only that one). Returns the result
        for the log; it starts with "fixed" when it worked."""
        hits = self.call(f"/Items/RemoteSearch/{self.ITEM[kind]}", "POST",
                         {"SearchInfo": {"ProviderIds": {scheme.capitalize(): want}}, "ItemId": item_id})
        hit = next((h for h in hits or [] if self._ids(h).get(scheme) == want), None)
        if not hit:
            return f"no {self.name} entry for {scheme}-{want}"
        self.call(f"/Items/RemoteSearch/Apply/{item_id}", "POST", hit, ReplaceAllImages="true")
        for _ in range(12):    # the new metadata is fetched in the background
            time.sleep(5)
            if self._ids(self._full(item_id)).get(scheme) == want:
                return "fixed"
        return f"matched, but {self.name} still shows the old id after 60 s"

    def logos(self, lib, kind):
        """Each title with its logo: `url` is None without one, and changes when the image does."""
        for it in self._items(lib, kind, "ProductionYear,OriginalTitle", EnableImageTypes="Logo"):
            tag = (it.get("ImageTags") or {}).get("Logo")
            yield {"id": it["Id"], "title": it.get("Name"), "year": it.get("ProductionYear"), "aka": it.get("OriginalTitle"),
                   "url": f"/Items/{it['Id']}/Images/Logo?" + urllib.parse.urlencode({"tag": tag}) if tag else None}

    def logo_choices(self, item_id):
        """Addresses of the logos the server's image providers offer for the title."""
        return [im["Url"] for im in self.call(f"/Items/{item_id}/RemoteImages", Type="Logo").get("Images") or []
                if im.get("Url")]

    def pick_logo(self, item_id, url):
        """The server downloads the logo and keeps it: a refresh only replaces images when asked to."""
        self.call(f"/Items/{item_id}/RemoteImages/Download", "POST", Type="Logo", ImageUrl=url)

    def image(self, path):
        """Bytes of an image the server itself serves."""
        req = urllib.request.Request(self.url + path, headers=self._headers())
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.read()

    POSTER = re.compile(r"/Items/[0-9A-Za-z-]{1,64}/Images/Primary\?tag=[0-9A-Za-z]{1,64}")

    def poster(self, thumb):
        """A title's poster, made small by the server itself; None for an address that isn't a poster's."""
        if not isinstance(thumb, str) or not self.POSTER.fullmatch(thumb):
            return None
        return fetch_image(f"{self.url}{thumb}&" + urllib.parse.urlencode(
            {"maxWidth": POSTER_W, "maxHeight": POSTER_H, "quality": 85}), self._headers())


class Emby(Jellyfin):
    kind, name = "emby", "Emby"

    def _headers(self):
        return {"X-Emby-Token": self.key}

    @staticmethod
    def _tags(item):
        """Emby gives an item's tags as TagItems ({"Name": ..}); Tags is only there on some answers."""
        return [t["Name"] for t in item.get("TagItems") or [] if t.get("Name")] or list(item.get("Tags") or [])

    def _set_tags(self, item, tags):
        item["Tags"] = tags
        item["TagItems"] = [{"Name": t} for t in tags]   # the list Emby saves


SERVERS = ((Plex, "PLEX", "TOKEN"), (Jellyfin, "JELLYFIN", "API_KEY"), (Emby, "EMBY", "API_KEY"))
SETTINGS = "PLEX_URL and PLEX_TOKEN, JELLYFIN_URL and JELLYFIN_API_KEY, or EMBY_URL and EMBY_API_KEY"


def from_env(env):
    """The one server the settings describe, or None. MEDIA_SERVER (plex|jellyfin|emby) picks when several are set."""
    want = env.get("MEDIA_SERVER", "").lower()
    ready = []
    for cls, prefix, secret in SERVERS:
        url, key = env.get(f"{prefix}_URL", "").rstrip("/"), env.get(f"{prefix}_{secret}", "")
        if url and key and want in ("", cls.kind):
            ready.append(cls(url, key))
    return ready[0] if len(ready) == 1 else None
