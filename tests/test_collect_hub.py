"""離線測試採集整合的公開 TVBox 介面，禁止接觸外部來源。"""
import importlib.util
import json
from pathlib import Path
import threading
import unittest
from unittest.mock import patch

import requests

spec = importlib.util.spec_from_file_location(
    "hub", Path(__file__).resolve().parents[1] / "tv/py/collect_hub.py")
hub = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hub)


def item(vid, title="Demo", year="2024", **extra):
    return dict(vod_id=vid, vod_name=title, vod_year=year, **extra)


def page(*rows, pg=1, count=1):
    return {"page": pg, "pagecount": count, "list": list(rows)}


class Response:
    def __init__(self, data, status=200):
        self.status_code = status
        self.data = data if isinstance(data, bytes) else json.dumps(data).encode()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        pass

    def iter_content(self, size):
        yield self.data


class HubTests(unittest.TestCase):
    def setUp(self):
        guard = patch.object(requests.Session, 'send', side_effect=AssertionError("unexpected HTTP"))
        guard.start()
        self.addCleanup(guard.stop)
        self.s = hub.Spider()
        self.s.init()
        self.addCleanup(self.s.destroy)
        self.tabs = {"all": ("全部來源", (141, 143))}
        tabs = patch.object(hub, 'TABS', self.tabs)
        tabs.start()
        self.addCleanup(tabs.stop)

    def test_home_search_and_filters(self):
        calls = []

        def get(code, **params):
            calls.append((code, params))
            if code == 141:
                return page(item(6, "Demo [HD]"), item(7, "Demo", "1999"), item(8, "Demo 第2集"))
            return page(item("1", "ＤＥＭＯ", vod_pic="//img.example/test.jpg"), item(2, "Demo 第1集"))

        self.s._request = get
        result = self.s.homeContent(True)
        self.assertEqual(len(result["filters"]["all"][0]["value"]), 3)
        self.assertEqual(result["list"], self.s.homeVideoContent()["list"])
        self.assertEqual(len(calls), 2)
        self.assertEqual(len(result["list"]), 4)
        self.assertEqual(result["list"][0]["vod_remarks"], "2 個來源")
        self.assertEqual(result["list"][0]["vod_pic"], "https://img.example/test.jpg")
        self.assertEqual(len(self.s.searchContent("A&B +中文", False)["list"]), 4)
        self.assertTrue(all(p["wd"] == "A&B +中文" for _, p in calls[-2:]))
        self.assertEqual(self.s.searchContent("   ", True)["list"], [])
        selected = self.s.categoryContent("all", 1, True, {"source": "143"})
        self.assertEqual(len(selected["list"]), 2)

    def test_multiple_sources_lines_episodes_and_history(self):
        def get(code, **params):
            if "ids" not in params:
                return page(item(code))
            self.assertEqual(params["ids"], str(code))
            if code == 141:
                return page(item(code, vod_play_from="web$$$hd",
                                 vod_play_url="頁面$https://a.example/watch$$$1$https://a.example/1.m3u8?a=x$y&b=+%2B#2$//a.example/2.mp4"))
            return page(item(code, vod_play_url="1$https://b.example/1.m3u8#2$https://b.example/2.m3u8"))

        self.s._request = get
        token = self.s.searchContent("Demo", True)["list"][0]["vod_id"]
        self.s.init()
        vod = self.s.detailContent([token])["list"][0]
        lines = vod["vod_play_url"].split("$$$")
        self.assertEqual(len(vod["vod_play_from"].split("$$$")), 3)
        self.assertEqual([len(line.split("#")) for line in lines], [2, 2, 1])
        play = self.s.playerContent("", lines[0].split("#")[0].split("$")[1], [])
        self.assertEqual(play["url"], "https://a.example/1.m3u8?a=x$y&b=+%2B")
        self.assertEqual(play["parse"], 0)
        self.assertEqual(self.s.playerContent("", lines[-1].split("$")[1], [])["parse"], 1)

    def test_partial_detail_failure(self):
        self.s._request = lambda code, **p: page(item(code))
        token = self.s.homeVideoContent()["list"][0]["vod_id"]

        def get(code, **params):
            if code == 141:
                raise requests.Timeout()
            return page(item(143, vod_play_url="1$https://b.example/play.mp4"))

        self.s._request = get
        vod = self.s.detailContent([token])["list"][0]
        self.assertEqual(vod["vod_play_from"], hub.SOURCES[143][0])
        self.assertTrue(vod["vod_play_url"])
        self.s._request = lambda code, **p: page(item(code, "Different", vod_play_url="1$https://a.example/x.mp4"))
        self.assertFalse(self.s.detailContent([token])["list"][0]["vod_play_url"])

    def test_mixed_page_sizes_and_cross_page_duplicates(self):
        self.s.PAGE_SIZE = 2
        def get(code, **p):
            if code == 141:
                return page(item(1, "A"), item(2, "B"), item(3, "C"))
            if p["pg"] == 1:
                return page(item(7, "A"), count=2)
            return page(item(8, "C"), item(9, "D"), pg="2", count="2")

        self.s._request = get
        for word in ("", "title"):
            def fetch(pg):
                if word:
                    return self.s.searchContent(word, False, str(pg))
                return self.s.categoryContent('all', pg, False, {})
            first = fetch(1)
            second = fetch(2)
            self.assertEqual([v["vod_name"] for v in first["list"] + second["list"]], list("ABCD"))
            self.assertEqual(second["list"][0]["vod_remarks"], "2 個來源")
            self.assertEqual(second["pagecount"], 2)
            self.assertEqual(fetch(3)["list"], [])

    def test_timeout_does_not_block_other_sources(self):
        self.s.LIST_TIMEOUT = .25
        released = threading.Event()
        self.addCleanup(released.set)

        def get(code, **params):
            if code == 141:
                released.wait(4)
            return page(item(code, str(code)))

        self.s._request = get
        self.assertEqual([v["vod_name"] for v in self.s.homeVideoContent()["list"]], ["143"])
        released.set()
        self.s.PAGE_SIZE = 1
        self.assertEqual(self.s.categoryContent("all", 2, False, {})["list"][0]["vod_name"], "141")

    def test_old_card_picks_up_later_matches(self):
        self.s.PAGE_SIZE = 2
        def get(code, **p):
            if "ids" in p:
                return page(item(code, "A", vod_play_url="播放$https://a.example/%s.mp4" % code))
            if code == 141:
                return page(item(141, "A"))
            if p["pg"] == 1:
                return page(item(1, "B"), count=2)
            return page(item(143, "A"), item(2, "C"), pg=2, count=2)

        self.s._request = get
        first = self.s.homeVideoContent()["list"][0]
        second = self.s.categoryContent("all", 2, False, {})["list"]
        self.assertEqual([v["vod_name"] for v in second], ["C"])
        vod = self.s.detailContent([first["vod_id"]])["list"][0]
        self.assertEqual(len(vod["vod_play_from"].split("$$$")), 2)

    def test_legacy_xml_catalog(self):
        body = (b'<rss><list page="1" pagecount="2"><video><id>3</id><name>Test</name>'
                b'<dl><dd flag="hd"><![CDATA[1$https://a.example/v.m3u8]]></dd></dl>'
                b'</video></list></rss>')
        with patch.object(requests, "get", return_value=Response(body)):
            data = self.s._request(176, ac="detail")
            self.assertEqual(data["pagecount"], "2")
            self.assertEqual(data["list"][0]["vod_play_url"], "1$https://a.example/v.m3u8")

    def test_http_errors_bad_payloads_and_cooldown(self):
        for code, bad in enumerate([Response(b"login", 403), Response(b"<html>"),
                                    Response(b"not json"), Response({"list": "bad"}),
                                    Response(b"", 429), requests.Timeout()], 141):
            with patch.object(requests, "get", side_effect=[bad]) as get:
                self.assertIsNone(self.s._request(code, ac="detail"))
                self.assertIsNone(self.s._request(code, ac="detail"))
                self.assertEqual(get.call_count, 1)
        with patch.object(requests, "get", return_value=Response(page(item(1)))):
            self.assertEqual(self.s._request(147, ac="detail")["list"][0]["vod_id"], 1)

    def test_native_category_ids_and_no_duplicate_ac(self):
        self.tabs["all"] = ("全部", (155,))
        listing = {"class": [{"type_id": 38, "type_name": "短剧"}, {"type_id": 8, "type_name": "伦理片"}],
                   "list": []}
        with patch.object(requests, "get", side_effect=[Response(listing), Response(page(item(1)))]) as get:
            self.assertEqual(len(self.s.homeVideoContent()["list"]), 1)
            self.assertNotIn("?", get.call_args.args[0])
            self.assertEqual(get.call_args.kwargs["params"], {"ac": "detail", "pg": 1, "t": "8"})

    def test_malformed_token_and_unsafe_urls(self):
        self.assertEqual(self.s.detailContent(["!"])["list"], [])
        self.assertFalse(self.s.playerContent("", "?", [])["url"])
        for url in ("file:///etc/passwd", "javascript:alert(1)", "http://127.0.0.1/file"):
            self.assertFalse(self.s.playerContent("", hub._pack(url), [])["url"])


if __name__ == "__main__":
    unittest.main()
