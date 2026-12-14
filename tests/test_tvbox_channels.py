"""TVBox 頻道離線測試。所有網頁及播放清單都由測試提供。"""
import importlib.util
from pathlib import Path
import unittest
from unittest.mock import Mock, patch
from urllib.parse import parse_qs, urlsplit


def load_spider(name):
    path = Path(__file__).resolve().parents[1] / "tv" / "py" / (name + ".py")
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    spider = module.Spider()
    spider.init("")
    spider.session.get = Mock(side_effect=AssertionError("unexpected request"))
    return spider


def response(text, status=200):
    return Mock(content=text.encode("utf-8"), status_code=status)


class HanimeTests(unittest.TestCase):
    CARD = """
        <div class="video-item-container"><a href="/watch?v=123&amp;x=1">
        <img class="main-thumb" src="loading.gif" data-src="//images.example/a.jpg">
        <span class="duration">05:14</span><div class="title">A &amp; B</div></a></div>
    """
    PLAYER = """
        <video><source src="/other.mp4" size="1080"></video>
        <video id="player"><source src="/jmpres/ad.mp4" size="480">
        <source src="https://cdn.example/movie.mp4?a=1&amp;b=2" size="720"></video>
    """

    def test_listing_player_and_history(self):
        for name in ("Hanime", "hanime1_me"):
            with self.subTest(name=name):
                s = load_spider(name)
                self.addCleanup(s.destroy)
                s._get = Mock(side_effect=[self.CARD * 2, self.PLAYER, self.PLAYER.replace("b=2", "b=3")])
                items = s.homeContent(False)["list"]
                self.assertEqual(len(items), 1)
                self.assertEqual(items[0]["vod_name"], "A & B")
                self.assertEqual(items[0]["vod_remarks"], "05:14")
                self.assertEqual(items[0]["vod_pic"], "https://images.example/a.jpg")
                self.assertEqual(s.homeVideoContent()["list"], items)
                self.assertEqual(s._get.call_count, 1)
                data = s.detailContent([items[0]["vod_id"]])["list"][0]
                self.assertEqual(data["vod_play_url"], "720P$123@720")
                self.assertEqual(s.playerContent("", "123@720", [])["url"],
                                 "https://cdn.example/movie.mp4?a=1&b=2")
                old = s.HOST + "/watch?v=123|720"
                s.last_player = ("123", -100, s.last_player[2])
                self.assertEqual(s.playerContent("", old, [])["url"],
                                 "https://cdn.example/movie.mp4?a=1&b=3")

    def test_failure_and_empty_search(self):
        s = load_spider("Hanime")
        self.addCleanup(s.destroy)
        calls = []

        def fetch(url, headers):
            calls.append(url)
            return response("denied", 403)

        s.fetch = fetch
        status = s.categoryContent("latest_rank", "1", False, {})
        self.assertIn("403", status["list"][0]["vod_name"])
        self.assertEqual(status["pagecount"], 1)
        self.assertEqual(len(calls), 1)
        s.fetch = lambda url, headers: response("<html></html>")
        self.assertEqual(s.searchContent("no results", False)["list"], [])


class AcgTests(unittest.TestCase):
    MASTER = "https://test.acgnngca.com/movie/master.m3u8?m=A%2BB&ts=23"
    VARIANTS = """#EXTM3U
#EXT-X-STREAM-INF:BANDWIDTH=3000,RESOLUTION=1920x1080
hd/index.m3u8?m=own
#EXT-X-STREAM-INF:BANDWIDTH=2000,RESOLUTION=1280x720
sd/index.m3u8
#EXT-X-STREAM-INF:BANDWIDTH=1000,RESOLUTION=854x480
https://other.example/index.m3u8
"""

    def setUp(self):
        self.s = load_spider("ACG漫畫網")
        self.addCleanup(self.s.destroy)

    def test_select_media_playlist(self):
        s = self.s
        s._fetch = Mock(return_value='masterUrl: "' + self.MASTER + '"')
        s.session.get = Mock(return_value=response(self.VARIANTS))
        page = "/hanime/928630.html"
        detail = s.detailContent([page])["list"][0]
        self.assertEqual(detail["vod_play_url"], "720P$" + page + "@720#1080P$" + page + "@1080")
        link = s.playerContent("", page + "@720", [])
        self.assertEqual(link["parse"], 0)
        self.assertEqual(link["contentType"], "application/vnd.apple.mpegurl")
        target = urlsplit(link["url"])
        self.assertEqual(target.path, "/movie/sd/index.m3u8")
        self.assertEqual(parse_qs(target.query), {"m": ["A+B"], "ts": ["23"],
                                                 "from": ["/movie/master.m3u8"]})
        original = s.playerContent("", page + "@1080", [])
        self.assertEqual(urlsplit(original["url"]).query, "m=own")
        self.assertEqual(s.session.get.call_count, 1)
        self.assertEqual(s.playerContent("", self.MASTER, [])["url"], link["url"])
        with patch.object(s, "_streams", return_value={"720": "new.m3u8"}):
            s._recent[page] = (-100, {})
            self.assertEqual(s.playerContent("", page + "@720", [])["url"], "new.m3u8")

    def test_do_not_forward_error_pages(self):
        for result in (response("denied", 403), response("<html>error</html>")):
            self.s.session.get = Mock(return_value=result)
            self.assertFalse(self.s.playerContent("", self.MASTER, [])["url"])
            self.assertEqual(self.s.session.get.call_count, 1)
        self.assertFalse(self.s.playerContent("", "https://other.example/bad.m3u8", [])["url"])
        self.assertEqual(self.s.session.get.call_count, 1)


if __name__ == "__main__":
    unittest.main()
