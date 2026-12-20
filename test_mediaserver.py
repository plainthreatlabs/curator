"""Tests for the media server classes, against canned answers (no server needed). Run them like test_curator:

    python -B -m unittest -v test_mediaserver
"""

import http.server
import os
import ssl
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from unittest import mock

import mediaserver as ms


class Trust(unittest.TestCase):
    """CA_FILE: a certificate of your own is trusted as well, and the check itself stays on."""

    def tearDown(self):
        urllib.request.install_opener(None)         # back to urllib's own

    def test_a_file_that_is_no_certificate_is_refused(self):
        with self.assertRaises(OSError):
            ms.trust("/nonexistent/ca.pem")
        with tempfile.NamedTemporaryFile("w", suffix=".pem", delete=False) as f:
            f.write("not a certificate\n")
        self.addCleanup(os.remove, f.name)
        with self.assertRaises(OSError):
            ms.trust(f.name)

    def test_certificates_are_still_checked(self):
        bundle = next((p for p in (ssl.get_default_verify_paths().cafile, "/etc/ssl/certs/ca-certificates.crt",
                                   "/etc/ssl/cert.pem") if p and os.path.isfile(p)), None)
        if not bundle:
            self.skipTest("no certificate file on this machine to try it with")
        ms.trust(bundle)
        ctx = [h._context for h in urllib.request._opener.handlers if isinstance(h, urllib.request.HTTPSHandler)]
        self.assertEqual(len(ctx), 1)
        self.assertEqual((ctx[0].verify_mode, ctx[0].check_hostname), (ssl.CERT_REQUIRED, True))


class Fake:
    """Stands in for one server's call(): answers from a table and records what was sent."""

    def __init__(self, answers):
        self.answers, self.sent = answers, []

    def __call__(self, path, method="GET", body=None, **params):
        self.sent.append((method, path, body, params))
        return self.answers.get((method, path.split("?")[0]), {})


JPEG = b"\xff\xd8\xff\xe0" + b"0" * 100


class Answer:
    """Stands in for urlopen's answer: the bytes it gives, read with a limit as fetch_image reads."""

    def __init__(self, data):
        self.data = data

    def read(self, n=-1):
        return self.data if n < 0 else self.data[:n]

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class Posters(unittest.TestCase):
    """A title keeps its poster's address; the poster is fetched small, only from the server's own poster
    address, with a short timeout, and only when it really is a picture of a sensible size."""

    def fetch(self, server, thumb, data=JPEG):
        with mock.patch.object(ms.NO_REDIRECTS, "open", return_value=Answer(data)) as op:
            out = server.poster(thumb)
        return out, op

    def test_plex_keeps_the_address_and_lets_plex_make_it_small(self):
        plex = ms.Plex("http://p:32400", "tok")
        self.assertEqual(plex.title({"ratingKey": "5", "thumb": "/library/metadata/5/thumb/1700"})["thumb"],
                         "/library/metadata/5/thumb/1700")
        out, op = self.fetch(plex, "/library/metadata/5/thumb/1700")
        self.assertEqual(out, JPEG)
        req, kw = op.call_args[0][0], op.call_args[1]
        self.assertTrue(req.full_url.startswith("http://p:32400/photo/:/transcode?width=240&height=360"))
        self.assertIn("url=%2Flibrary%2Fmetadata%2F5%2Fthumb%2F1700", req.full_url)
        self.assertEqual(req.get_header("X-plex-token"), "tok")
        self.assertEqual(kw["timeout"], ms.POSTER_TIMEOUT)

    def test_jellyfin_keeps_the_address_of_its_primary_image(self):
        jf = ms.Jellyfin("http://j:8096", "key")
        it = {"Id": "abc123", "Type": "Movie", "ImageTags": {"Primary": "f00d"}}
        self.assertEqual(jf.title(it)["thumb"], "/Items/abc123/Images/Primary?tag=f00d")
        self.assertIsNone(jf.title({"Id": "abc123", "Type": "Movie"})["thumb"])         # no poster on the server
        out, op = self.fetch(jf, "/Items/abc123/Images/Primary?tag=f00d")
        self.assertEqual(out, JPEG)
        self.assertEqual(op.call_args[0][0].full_url,
                         "http://j:8096/Items/abc123/Images/Primary?tag=f00d&maxWidth=240&maxHeight=360&quality=85")

    def test_only_a_posters_own_address_is_fetched(self):
        plex, jf = ms.Plex("http://p:32400", "tok"), ms.Jellyfin("http://j:8096", "key")
        for server, thumb in ((plex, "/library/sections/1/all"), (plex, "http://evil.example/x.jpg"),
                              (plex, "/library/metadata/5/thumb/../../../x"), (plex, None), (jf, "/Users"),
                              (jf, "/Items/abc/Images/Primary?tag=1&api_key=x"), (jf, "//evil.example/a")):
            out, op = self.fetch(server, thumb)
            self.assertIsNone(out, thumb)
            op.assert_not_called()

    def test_what_is_not_a_picture_or_too_big_is_refused(self):
        plex = ms.Plex("http://p:32400", "tok")
        for data in (b"<html>login</html>", b"\xff\xd8\xff" + b"0" * ms.POSTER_MAX):
            with self.assertRaises(ValueError):
                self.fetch(plex, "/library/metadata/5/thumb", data)
        self.assertEqual(ms.image_type(b"\x89PNG\r\n\x1a\n...."), "image/png")
        self.assertEqual(ms.image_type(b"RIFF\0\0\0\0WEBPVP8 "), "image/webp")
        self.assertIsNone(ms.image_type(b"<svg"))


class RedirectingServer(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.startswith("/elsewhere"):
            RedirectingServer.followed_with = self.headers.get("X-Plex-Token")
            self.send_response(200)
            self.end_headers()
            self.wfile.write(JPEG)
            return
        self.send_response(302)
        self.send_header("Location", f"http://127.0.0.1:{self.server.server_port}/elsewhere")
        self.end_headers()

    def log_message(self, *a):
        pass


class Redirects(unittest.TestCase):
    def test_a_poster_request_is_not_redirected_with_the_key(self):
        RedirectingServer.followed_with = None
        srv = http.server.HTTPServer(("127.0.0.1", 0), RedirectingServer)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            plex = ms.Plex(f"http://127.0.0.1:{srv.server_port}", "tok")
            with self.assertRaises(urllib.error.HTTPError):
                plex.poster("/library/metadata/5/thumb/1")
            self.assertIsNone(RedirectingServer.followed_with)
        finally:
            srv.shutdown()
            srv.server_close()


class Choosing(unittest.TestCase):
    def test_one_server_from_the_settings(self):
        self.assertIsNone(ms.from_env({}))
        self.assertIsNone(ms.from_env({"PLEX_URL": "http://p:32400"}))                     # no token
        self.assertEqual(ms.from_env({"PLEX_URL": "http://p:32400/", "PLEX_TOKEN": "t"}).url, "http://p:32400")
        self.assertEqual(ms.from_env({"JELLYFIN_URL": "http://j:8096", "JELLYFIN_API_KEY": "k"}).kind, "jellyfin")
        self.assertEqual(ms.from_env({"EMBY_URL": "http://e:8096", "EMBY_API_KEY": "k"}).name, "Emby")

    def test_two_servers_need_a_choice(self):
        both = {"PLEX_URL": "http://p", "PLEX_TOKEN": "t", "JELLYFIN_URL": "http://j", "JELLYFIN_API_KEY": "k"}
        self.assertIsNone(ms.from_env(both))
        self.assertEqual(ms.from_env({**both, "MEDIA_SERVER": "Jellyfin"}).kind, "jellyfin")
        self.assertIsNone(ms.from_env({**both, "MEDIA_SERVER": "emby"}))


class PlexTitles(unittest.TestCase):
    META = {"ratingKey": "42", "guid": "plex://movie/abc", "title": "Balloon Day", "year": 2014, "contentRating": "PG",
            "studio": "Lanternlight", "summary": "A trip by balloon.", "Genre": [{"tag": "Animation"}, {"tag": "Family"}],
            "Label": [{"tag": "Ai-kids"}], "Guid": [{"id": "imdb://tt0900001"}, {"id": "tmdb://900001"}]}

    def test_title(self):
        t = ms.Plex.title(self.META)
        self.assertEqual((t["id"], t["key"], t["title"], t["year"], t["rating"]), ("42", "plex://movie/abc", "Balloon Day", 2014, "PG"))
        self.assertEqual((t["genres"], t["studio"], t["labels"]), (["Animation", "Family"], "Lanternlight", ["Ai-kids"]))
        self.assertEqual(t["ids"], {"imdb": "tt0900001", "tmdb": "900001"})

    def test_bare_title(self):
        t = ms.Plex.title({"ratingKey": "7"})
        self.assertEqual((t["key"], t["rating"], t["genres"], t["studio"], t["summary"], t["ids"]),
                         ("rk:7", None, [], None, None, {}))

    def test_labels_are_removed_then_added(self):
        p = ms.Plex("http://p", "t")
        p.call = Fake({})
        p.set_labels("3", "tv", {"id": "9"}, add=["kids"], remove=["Not-kids"])
        self.assertEqual([s[3] for s in p.call.sent],
                         [{"type": 2, "id": "9", "label[].tag.tag-": "Not-kids"}, {"type": 2, "id": "9", "label[0].tag.tag": "kids"}])
        p.set_summary("3", "episode", "11", "text", False)
        self.assertEqual(p.call.sent[-1][3], {"type": 4, "id": "11", "summary.value": "text", "summary.locked": 0})


class PlexChecks(unittest.TestCase):
    def test_what_the_match_check_reads(self):
        p = ms.Plex("http://p", "t")
        movie = {"ratingKey": "1", "guid": "plex://movie/a", "title": "Balloon Day", "year": 2014, "Guid": [{"id": "tmdb://900001"}],
                 "contentRating": "G", "thumb": "/library/metadata/1/thumb/5",
                 "Media": [{"Part": [{"file": "/m/Movies/Balloon Day (2014)/a.mkv"}, {"file": "/m/Movies/Balloon Day (2014)/b.mkv"}]},
                           {"Part": [{"file": "/m/Movies/Harbour Street (2003)/c.mkv"}]}]}       # two folders: Plex merged two films
        p.call = Fake({("GET", "/library/sections/3/all"): {"Metadata": [movie]}})
        self.assertEqual(list(p.matched("3", "movie")), [
            {"id": "1", "title": "Balloon Day", "year": 2014, "folders": ["/m/Movies/Balloon Day (2014)", "/m/Movies/Harbour Street (2003)"],
             "ids": {"tmdb": "900001"}, "stale": False, "rating": "G", "thumb": "/library/metadata/1/thumb/5"}])
        show = {"ratingKey": "2", "guid": "com.plexapp.agents.thetvdb://1", "title": "Tiny Tractors"}
        p.call = Fake({("GET", "/library/sections/4/all"): {"Metadata": [show]},
                       ("GET", "/library/metadata/2"): {"Metadata": [{"Location": [{"path": "/m/TV Shows/Tiny Tractors"}]}]}})
        got = next(iter(p.matched("4", "tv")))
        self.assertEqual((got["folders"], got["ids"], got["stale"]), (["/m/TV Shows/Tiny Tractors"], {}, True))   # an old agent's match

    def test_fix_match_and_logos(self):
        p = ms.Plex("http://p", "t")
        p.language = "de-DE"
        p.call = Fake({("GET", "/library/metadata/1/matches"): {}})
        self.assertEqual(p.rematch("1", "tv", "tvdb", "900003"), "no Plex entry for tvdb-900003")
        self.assertEqual(p.call.sent[0][3], {"manual": 1, "agent": "tv.plex.agents.series", "language": "de-DE", "title": "tvdb-900003"})
        p.call = Fake({("GET", "/library/sections/3/all"): {"Metadata": [
            {"ratingKey": "1", "title": "Pip", "year": 2009, "originalTitle": "Pip", "Image": [{"type": "clearLogo", "url": "/l/1"}]},
            {"ratingKey": "2", "title": "Harbour Street"}]},
            ("GET", "/library/metadata/1/clearLogos"): {"Metadata": [{"key": "/l/1", "selected": True}, {"key": "https://i/2.png"}]}})
        self.assertEqual([(i["id"], i["url"], i["aka"]) for i in p.logos("3", "movie")], [("1", "/l/1", "Pip"), ("2", None, None)])
        self.assertEqual(p.logo_choices("1"), ["https://i/2.png"])


class JellyfinChecks(unittest.TestCase):
    def test_what_the_match_check_reads(self):
        j = ms.Jellyfin("http://j", "k")
        j.call = Fake({("GET", "/Items"): {"TotalRecordCount": 2, "Items": [
            {"Id": "a", "Name": "Balloon Day", "ProductionYear": 2014, "Path": "/media/Movies/Balloon Day (2014)/Balloon Day.mkv",
             "ProviderIds": {"Tmdb": "900001", "Imdb": ""}, "OfficialRating": "PG", "ImageTags": {"Primary": "t 1"}},
            {"Id": "b", "Name": "Home video"}]}})
        self.assertEqual(list(j.matched("lib", "movie")), [
            {"id": "a", "title": "Balloon Day", "year": 2014, "folders": ["/media/Movies/Balloon Day (2014)"], "ids": {"tmdb": "900001"},
             "stale": False, "rating": "PG", "thumb": "/Items/a/Images/Primary?tag=t+1"},
            {"id": "b", "title": "Home video", "year": None, "folders": [], "ids": {}, "stale": False, "rating": None, "thumb": None}])
        self.assertEqual(j.call.sent[0][3]["Fields"], "Path,ProviderIds,ProductionYear,OfficialRating")   # Emby: only when asked
        j.call = Fake({("GET", "/Items"): {"Items": [{"Id": "c", "Name": "Tiny Tractors", "Path": "/media/TV Shows/Tiny Tractors (2018)"}]}})
        shows = list(j.matched("lib", "tv"))
        self.assertEqual([s["folders"] for s in shows], [["/media/TV Shows/Tiny Tractors (2018)"]])   # a show's path is its folder
        # shows are also read from the library's own folder (Jellyfin hides one of two shows with the same
        # ids from the full listing), and a show both listings return is given once
        self.assertEqual([c[3]["Recursive"] for c in j.call.sent], ["true", "false"])

    def test_identify_applies_only_the_hit_with_the_id(self):
        for cls in (ms.Jellyfin, ms.Emby):
            s = cls("http://s", "k")
            s._user = "u1"
            other, right = {"Name": "Pip!", "ProviderIds": {"Tmdb": "1"}}, {"Name": "Pip", "ProviderIds": {"Tmdb": "900002"}}
            s.call = Fake({("POST", "/Items/RemoteSearch/Movie"): [other]})
            self.assertEqual(s.rematch("b", "movie", "tmdb", "900002"), f"no {s.name} entry for tmdb-900002")
            self.assertEqual(len(s.call.sent), 1)                                        # nothing applied
            s.call = Fake({("POST", "/Items/RemoteSearch/Movie"): [other, right],
                           ("GET", "/Users/u1/Items/b"): {"Id": "b", "ProviderIds": {"Tmdb": "900002"}}})
            with mock.patch.object(ms.time, "sleep"):                                    # the wait for the new metadata
                self.assertEqual(s.rematch("b", "movie", "tmdb", "900002"), "fixed")
            self.assertEqual(s.call.sent[0][2], {"SearchInfo": {"ProviderIds": {"Tmdb": "900002"}}, "ItemId": "b"})
            self.assertEqual(s.call.sent[1], ("POST", "/Items/RemoteSearch/Apply/b", right, {"ReplaceAllImages": "true"}))

    def test_logos(self):
        j = ms.Jellyfin("http://j", "k")
        j.call = Fake({("GET", "/Items"): {"Items": [
            {"Id": "a", "Name": "Pip", "ProductionYear": 2009, "OriginalTitle": "Pip", "ImageTags": {"Logo": "t 1"}},
            {"Id": "b", "Name": "Harbour Street", "ImageTags": {}}]},
            ("GET", "/Items/a/RemoteImages"): {"Images": [{"Url": "https://i/1.png"}, {"Url": "https://i/2.svg"}, {}]}})
        self.assertEqual([(i["id"], i["url"]) for i in j.logos("lib", "movie")], [("a", "/Items/a/Images/Logo?tag=t+1"), ("b", None)])
        self.assertEqual(j.call.sent[0][3]["EnableImageTypes"], "Logo")
        self.assertEqual(j.logo_choices("a"), ["https://i/1.png", "https://i/2.svg"])
        j.pick_logo("a", "https://i/1.png")
        self.assertEqual(j.call.sent[-1], ("POST", "/Items/a/RemoteImages/Download", None, {"Type": "Logo", "ImageUrl": "https://i/1.png"}))


class JellyfinTitles(unittest.TestCase):
    MOVIE = {"Id": "aa11", "Type": "Movie", "Name": "Balloon Day", "ProductionYear": 2014, "OfficialRating": "PG",
             "Genres": ["Animation"], "Studios": [{"Name": "Lanternlight", "Id": "s1"}], "Overview": "A trip by balloon.",
             "Tags": ["ai-kids"], "ProviderIds": {"Tmdb": "900001", "Imdb": "tt0900001", "TmdbCollection": ""}}

    def server(self, cls=ms.Jellyfin, item=None):
        s = cls("http://j", "k")
        s._user = "u1"
        s.call = Fake({("GET", "/Users/u1/Items/aa11"): dict(item or self.MOVIE, LockedFields=["Genres"])})
        return s

    def test_title_and_its_key(self):
        t = ms.Jellyfin("http://j", "k").title(self.MOVIE)
        self.assertEqual((t["id"], t["key"], t["title"], t["year"], t["rating"]), ("aa11", "movie:tmdb:900001", "Balloon Day", 2014, "PG"))
        self.assertEqual((t["genres"], t["studio"], t["summary"], t["labels"]), (["Animation"], "Lanternlight", "A trip by balloon.", ["ai-kids"]))
        self.assertEqual(t["ids"], {"tmdb": "900001", "imdb": "tt0900001"})

    def test_show_key_prefers_tvdb_and_falls_back_to_the_item(self):
        j = ms.Jellyfin("http://j", "k")
        show = {"Id": "bb22", "Type": "Series", "Name": "Tiny Tractors", "ProviderIds": {"Tmdb": "900004", "Tvdb": "900003"}}
        self.assertEqual(j.title(show)["key"], "tv:tvdb:900003")
        self.assertEqual(j.title({"Id": "cc33", "Type": "Movie", "Name": "Home video"})["key"], "jellyfin:cc33")
        self.assertEqual(ms.Emby("http://e", "k").title({"Id": "5", "Type": "Movie"})["key"], "emby:5")

    def test_labels_change_the_tags_and_keep_the_rest(self):
        j = self.server()
        j.set_labels("lib", "movie", {"id": "aa11"}, add=["kids", "AI-Kids"], remove=["not-kids"])
        method, path, body, _ = j.call.sent[-1]
        self.assertEqual((method, path), ("POST", "/Items/aa11"))
        self.assertEqual(body["Tags"], ["ai-kids", "kids"])          # no second copy in another case
        self.assertEqual((body["Name"], body["LockedFields"]), ("Balloon Day", ["Genres", "Tags"]))   # a refresh can't drop ours
        self.assertNotIn("TagItems", body)

    def test_refresh_reads_the_metadata_of_new_folders(self):
        for cls in (ms.Jellyfin, ms.Emby):       # without the modes a title that was just moved in has no rating
            s = self.server(cls)
            s.refresh("lib")
            self.assertEqual(s.call.sent[-1], ("POST", "/Items/lib/Refresh", None, {
                "Recursive": "true", "MetadataRefreshMode": "Default", "ImageRefreshMode": "Default"}))

    def test_emby_also_sends_tag_items(self):
        e = self.server(ms.Emby)
        e.set_labels("lib", "movie", {"id": "aa11"}, remove=["AI-KIDS"], add=["ai-not-kids"])
        body = e.call.sent[-1][2]
        self.assertEqual((body["Tags"], body["TagItems"]), (["ai-not-kids"], [{"Name": "ai-not-kids"}]))
        self.assertEqual(e._headers(), {"X-Emby-Token": "k"})

    def test_emby_reads_tag_items(self):
        e = self.server(ms.Emby, {"Id": "aa11", "Type": "Movie", "Name": "Balloon Day", "TagItems": [{"Name": "balloon", "Id": 3}]})
        self.assertEqual(e.title({"Id": "1", "Type": "Movie", "TagItems": [{"Name": "ai-kids", "Id": 9}]})["labels"], ["ai-kids"])
        e.set_labels("lib", "movie", {"id": "aa11"}, add=["ai-kids"])
        self.assertEqual(e.call.sent[-1][2]["Tags"], ["balloon", "ai-kids"])       # the tags it already had stay

    def test_summary_is_locked_and_unlocked(self):
        j = self.server()
        j.set_summary("lib", "movie", "aa11", "Parent tip: x\n\nA trip by balloon.", True)
        body = j.call.sent[-1][2]
        self.assertEqual((body["Overview"], body["LockedFields"]), ("Parent tip: x\n\nA trip by balloon.", ["Genres", "Overview"]))
        j.call.answers[("GET", "/Users/u1/Items/aa11")] = body
        j.set_summary("lib", "movie", "aa11", "A trip by balloon.", False)
        self.assertEqual(j.call.sent[-1][2]["LockedFields"], ["Genres"])

    def test_listing_is_paged_and_filtered(self):
        j = ms.Jellyfin("http://j", "k")
        pages = [{"Items": [self.MOVIE, {"Id": "2", "Type": "Movie", "Name": "Harbour Street"}], "TotalRecordCount": 3},
                 {"Items": [{"Id": "3", "Type": "Movie", "Name": "Pip"}], "TotalRecordCount": 3}]
        starts = []

        def call(path, method="GET", body=None, **params):
            starts.append(params["StartIndex"])
            return pages[len(starts) - 1]
        j.call = call
        self.assertEqual([t["title"] for t in j.titles("lib", "movie", page_size=2)], ["Balloon Day", "Harbour Street", "Pip"])
        self.assertEqual(starts, [0, 2])
        starts.clear()
        self.assertEqual([t["id"] for t in j.titles("lib", "movie", only="harbour street", page_size=2)], ["2"])


if __name__ == "__main__":
    unittest.main()
