"""以模擬頁面檢查 OK 影視清單、選集及拒絕存取時的行為。"""
import importlib.util
from pathlib import Path
import unittest
from unittest.mock import Mock, patch
from urllib.parse import quote

import requests


def spider(name):
    path = Path(__file__).resolve().parents[1] / "tv" / "py" / (name + ".py")
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    instance = module.Spider()
    instance.init("")
    return instance


def response(html="", status=200):
    return Mock(content=html.encode(), status_code=status, url="https://site.example/")


class ChannelRepairs(unittest.TestCase):
    def setUp(self):
        guard = patch.object(requests.Session, "send", side_effect=AssertionError("unexpected HTTP"))
        guard.start()
        self.addCleanup(guard.stop)

    def test_card_link_and_thumbnail(self):
        media = "https://cdn.example/video.m3u8?key=x%2By&a=$test"
        cover = "https://img.example/cover.jpg"
        path = "/html/dcdc/test.html?v=" + quote(media, safe="") + "&amp;b=" + quote(cover, safe="")
        html = '<a class="vodbox big" href="%s"><p>標題</p><img src="loading.gif"></a>' % path
        for name in ("一個區", "九個區"):
            with self.subTest(name=name), patch("requests.get", return_value=response(html * 2)) as get:
                s = spider(name)
                home = s.homeContent(False)
                self.assertEqual(len(home["list"]), 1)
                card = home["list"][0]
                self.assertEqual(card["vod_pic"], cover)
                self.assertEqual(s.categoryContent(home["class"][0]["type_id"], "1", False, {})["list"], [card])
                self.assertEqual(s.homeVideoContent()["list"], [card])
                self.assertEqual(get.call_count, 1)
                detail = s.detailContent([card["vod_id"]])["list"][0]
                self.assertEqual(detail["vod_name"], "標題")
                line = detail["vod_play_url"]
                self.assertEqual(line.count("$"), 1)
                self.assertNotIn("#", line)
                self.assertEqual(spider(name).playerContent("", line.split("$")[1], [])["url"], media)
                self.assertEqual(get.call_count, 1)

    def test_numeric_favorites_and_preview(self):
        for name in ("一個區", "九個區"):
            with self.subTest(name=name), patch("requests.get") as get:
                s = spider(name)
                token = s.DOMAIN + "_1_123"
                preview = "https://cdn.example/preview.m3u8?300&sig=123"
                get.return_value = response()
                get.return_value.json.return_value = {"retcode": 3, "data": {
                    "httpurl_preview": preview, "httpurl": "https://cdn.example/other.m3u8"}}
                self.assertEqual(s.playerContent("", token, [])["url"], preview)
                self.assertTrue(get.call_args.args[0].endswith("/reqplay/123"))
                get.return_value = response(status=504)
                self.assertFalse(s.playerContent("", token, [])["url"])

    def test_page_fallback_is_only_for_temporary_errors(self):
        s = spider("一個區")
        path = "/html/dcdc/item.html?m=25&b=cover.jpg"
        token = "page_" + quote(path, safe="")
        with patch("requests.get", return_value=response(status=504)):
            result = s.playerContent("", token, [])
            self.assertEqual((result["parse"], result["url"]), (1, s.host + path))
        with patch("requests.get", return_value=response(status=403)) as get:
            self.assertEqual(s.playerContent("", token, [])["url"], "")
            self.assertEqual(get.call_count, 1)
            self.assertEqual(s.detailContent(["page_//invalid.example/html/a?m=1"])["list"], [])

    def test_airav_listing_and_details(self):
        s = spider("airav_io")
        self.addCleanup(s.destroy)
        card = '<div class="oneVideo"><a href="/video?hid=1"><img alt="標題" data-src="/pic.jpg"></a></div>'
        media = "https://media.example/hlsredirect/test.m3u8?k=1&b=2"
        detail = '<meta property="og:title" content="標題"><video src="%s"></video>' % media
        s.session.get = Mock(side_effect=[response(card * 2), response(detail)])
        items = s.homeContent(False)["list"]
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["vod_pic"], s.HOST + "/pic.jpg")
        self.assertEqual(s.categoryContent("1", "1", False, {})["list"], items)
        vod = s.detailContent([items[0]["vod_id"]])["list"][0]
        self.assertEqual(s.playerContent("", vod["vod_play_url"].split("$")[1], [])["url"], media)
        self.assertEqual(s.session.get.call_count, 2)

    def test_live_room_snapshot_and_old_id(self):
        s = spider("bongacams_live")
        self.addCleanup(s.destroy)
        card = ('<a href="/room" data-esid="edge" data-chathost="host" data-gender="female">'
                '<img alt="Room" data-src="//img.example/a.jpg"></a>')
        s.session.get = Mock(side_effect=[response(card), response("")])
        items = s.homeContent(False)["list"]
        self.assertEqual(s.categoryContent("female", "1", False, {})["list"], items)
        self.assertNotIn("|", items[0]["vod_id"])
        vod = s.detailContent([s.HOST + "/room|old|host"])["list"][0]
        line = vod["vod_play_url"].split("$")[1]
        self.assertIn("edge.bcvcdn.com", s.playerContent("", line, [])["url"])
        self.assertEqual(s.session.get.call_count, 1)
        s._recent_rooms = (-100, [])
        self.assertEqual(s.playerContent("", line, [])["url"], "")

    def test_mixed_articles_and_video_tokens(self):
        s = spider("91黑料網")
        self.addCleanup(s.destroy)
        card = '<article><a href="/archives/%d/"><span class="post-card-title">文章</span></a></article>'
        html = "<article><video data-playback-index='1' controls data-playback-cid='234'></video></article>"
        s.session.get = Mock(side_effect=[response(card % 1 + card % 2), response("<article>文字</article>"),
                                          response(html * 2)])
        s.session.post = Mock(return_value=response())
        s.session.post.return_value.json.return_value = {"code": 0, "data": {"streams": {"main": "/a.m3u8?k=1"}}}
        items = s.homeContent(False)["list"]
        self.assertEqual([i["vod_id"] for i in items], ["/archives/2/"])
        self.assertEqual(s.homeVideoContent()["list"], items)
        vod = s.detailContent([items[0]["vod_id"]])["list"][0]
        self.assertEqual(vod["vod_play_url"], "播放$article_234_1_2")
        s.session.post.assert_not_called()
        for token in ("article_234_1_2", "article:234:1:2"):
            self.assertEqual(s.playerContent("", token, [])["url"], "https://site.example/a.m3u8?k=1")
        self.assertEqual(s.session.post.call_args.kwargs["json"], {"cid": 234, "index": 1})

    def test_public_rooms_only_and_standard_hls(self):
        s = spider("StripChat直播帶票")
        self.addCleanup(s.destroy)
        listing = response()
        listing.json.return_value = {"models": [
            {"id": 1, "status": "public", "username": "one"},
            {"id": 2, "status": "public", "groupShowType": "ticket"},
            {"id": 3, "status": "groupShow"},
            {"id": 4, "status": "private"},
        ]}
        s.session.get = Mock(side_effect=[listing, response(status=403)])
        self.assertEqual([x["vod_id"] for x in s.homeContent(False)["list"]], ["1"])
        self.assertEqual(len(s.detailContent(["1", "2", "3", "4"])["list"]), 1)
        self.assertEqual(s.playerContent("", "2", [])["url"], "")
        self.assertEqual(s.playerContent("", "https://invalid.example/x.m3u8", [])["url"], "")
        self.assertTrue(s.playerContent("", "1", [])["url"].endswith("/1_auto.m3u8"))
        self.assertEqual(s.session.get.call_count, 1)
        s._pages.clear()
        self.assertEqual(s.playerContent("", "1", [])["url"], "")

    def test_denial_stops_listing_requests(self):
        for name in ("airav_io", "bongacams_live", "91黑料網", "StripChat直播帶票"):
            with self.subTest(name=name):
                s = spider(name)
                self.addCleanup(s.destroy)
                s.session.get = Mock(return_value=response(status=403))
                self.assertEqual(s.homeContent(False)["list"], [])
                self.assertEqual(s.session.get.call_count, 1)


if __name__ == "__main__":
    unittest.main()
