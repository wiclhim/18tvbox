"""AV01 離線測試。網路回應均由測試提供，不存取站點或影片。"""
import importlib.util
import json
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

import requests

PATH = Path(__file__).resolve().parents[1] / "tv" / "py" / "av01.py"
SPEC = importlib.util.spec_from_file_location("av01", PATH)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def reply(body, status=200, mime="text/html"):
    r = requests.Response()
    r.status_code = status
    if isinstance(body, dict):
        mime = "application/json"
        body = json.dumps(body)
    r.headers["Content-Type"] = mime
    r._content = body.encode("utf-8")
    r._content_consumed = True
    return r


class AV01Test(unittest.TestCase):
    HOME = """
        <a href="/tw/video/12/ab-12?ref=home">
          <img src="/loading.gif" data-src="//images.example/12.webp" alt="主題 &amp; 測試">
          <span class="duration">01:02:03</span>
        </a>
        <a href="/tw/video/12/another-name">重複的影片</a>
        <a href="https://ads.example/tw/video/987/test">其他網站</a>
        <a href="/tw/actress/1/name">演員</a>
        <a href="/tw/video/34/cd-34"><picture>
          <source srcset="/poster.png 1x, /large.png 2x"><img src="data:image/gif,xxx">
        </picture><h3>第二筆</h3></a>
    """
    PAGE = """
        <meta property="og:title" content="測試影片">
        <meta property="og:image" content="/cover.jpg">
        <div id="player"><video controls></video></div>
    """

    def setUp(self):
        self.s = MODULE.Spider()
        self.s.init("")
        self.addCleanup(self.s.destroy)
        self.http = self.s.session.request = Mock(side_effect=AssertionError("unexpected request"))

    def test_home_cards_and_public_page(self):
        self.http.side_effect = [reply(self.HOME), reply(self.PAGE)]
        home = self.s.homeContent(False)
        self.assertEqual([c["type_id"] for c in home["class"]], ["home", "hottest", "latest"])
        self.assertEqual(home["list"], self.s.categoryContent("home", "1", False, {})["list"])
        self.assertEqual(home["list"], self.s.homeVideoContent()["list"])
        self.assertEqual(self.http.call_count, 1)
        first, second = home["list"]
        self.assertEqual(first["vod_id"], "/tw/video/12/ab-12")
        self.assertEqual(first["vod_name"], "主題 & 測試")
        self.assertEqual(first["vod_remarks"], "01:02:03")
        self.assertEqual(first["vod_pic"], "https://images.example/12.webp")
        self.assertEqual(second["vod_pic"], self.s.SITE + "/poster.png")
        detail = self.s.detailContent([first["vod_id"]])["list"][0]
        self.assertEqual(detail["vod_name"], "測試影片")
        self.assertEqual(detail["vod_pic"], self.s.SITE + "/cover.jpg")
        link = self.s.playerContent("AV01", detail["vod_play_url"].split("$")[1], [])
        self.assertEqual(link["url"], self.s.SITE + first["vod_id"])
        self.assertEqual(link["parse"], 1)
        self.assertEqual(self.http.call_count, 2)

    def test_categories_paging_and_translation(self):
        rows = [{"id": 12, "dvd_id": "AB-12", "title": "original", "duration": 3723,
                 "title_translations": {"tw": "繁體標題", "cn": "简体标题"},
                 "thumbnail_url": "/small.webp"}, {"id": 12}, {"id": "../bad"}, None]
        self.http.side_effect = [reply({"data": {"videos": rows, "pagination": {"totalPages": 7}}}),
                                 reply({"videos": rows, "pagination": {"total": 49, "limit": 24}})]
        result = self.s.categoryContent("hottest", "2", False, {})
        self.assertEqual(self.http.call_args.args, ("GET", self.s.API + "types/hottest"))
        self.assertEqual(self.http.call_args.kwargs["params"]["page"], 2)
        self.assertEqual(result["pagecount"], 7)
        self.assertEqual(result["list"], [{"vod_id": "/tw/video/12/ab-12", "vod_name": "AB-12 繁體標題",
                                           "vod_pic": self.s.SITE + "/small.webp", "vod_remarks": "01:02:03"}])
        self.assertEqual(self.s.categoryContent("latest", 1, False, {})["pagecount"], 3)
        self.assertEqual(self.http.call_args.args[1], self.s.API + "types/latest")

    def test_search_and_empty_results(self):
        self.http.side_effect = [reply({"videos": [{"id": 4, "dvd_id": "Q-4"}]}), reply({"videos": []})]
        keyword = "測試 & A+B"
        hit = self.s.searchContent(keyword, False, 3)
        self.assertTrue(hit["list"][0]["vod_pic"].startswith("https://"))
        self.assertEqual(self.http.call_args.args, ("POST", self.s.API + "search"))
        self.assertEqual(self.http.call_args.kwargs["json"],
                         {"query": keyword, "pagination": {"page": 3, "limit": 24}})
        self.assertEqual(self.s.searchContent("no results", False)["list"], [])
        self.assertEqual(self.s.searchContent(" ", False)["list"], [])
        self.assertEqual(self.http.call_count, 2)

    def test_restrictions_do_not_retry_or_create_playback(self):
        for status in (401, 403, 429, 200):
            with self.subTest(status=status):
                self.s.blocked = self.s.home = None
                self.http.reset_mock()
                self.http.side_effect = [reply("<title>Just a moment...</title>", status)]
                notice = self.s.homeContent(False)["list"][0]
                self.assertEqual(notice["vod_id"], "status")
                self.assertIn("驗證" if status == 200 else str(status), notice["vod_name"])
                info = self.s.detailContent(["status"])["list"][0]
                self.assertEqual(info["vod_content"], self.s.HOME)
                self.assertFalse(info["vod_play_url"])
                self.assertEqual(self.s.searchContent("test", False)["list"], [])
                self.assertFalse(self.s.playerContent("", "/tw/video/12/ab-12", [])["url"])
                self.assertEqual(self.http.call_count, 1)
                self.assertFalse(self.http.call_args.kwargs["allow_redirects"])

    def test_blocked_detail_keeps_title_and_copyable_url(self):
        self.http.side_effect = [reply(self.HOME), reply("", 403)]
        item = self.s.homeVideoContent()["list"][0]
        info = self.s.detailContent(item["vod_id"])["list"][0]
        self.assertEqual(info["vod_name"], item["vod_name"])
        self.assertEqual(info["vod_pic"], item["vod_pic"])
        self.assertEqual(info["vod_content"], self.s.SITE + item["vod_id"])
        self.assertIn("403", info["vod_remarks"])
        self.assertFalse(info["vod_play_url"])

    def test_shared_pause_keeps_the_actual_error_and_expires_on_time(self):
        self.http.side_effect = [reply("denied", 403), reply(self.HOME)]
        with patch.object(MODULE.time, "monotonic", return_value=100) as clock:
            first = self.s.homeVideoContent()["list"][0]
            self.assertIn("首頁存取受限（HTTP 403）", first["vod_name"])
            clock.return_value = 159
            self.s.homeVideoContent()
            other = self.s.categoryContent("hottest", 1, False, {})["list"][0]
            self.assertIn("首頁存取受限", other["vod_name"])
            self.assertIn("已暫停連線", other["vod_name"])
            self.assertNotIn("熱門存取受限", other["vod_name"])
            self.assertEqual(self.s.detailContent([first["vod_id"]])["list"][0]["vod_name"], first["vod_name"])
            self.assertEqual(self.s.detailContent([other["vod_id"]])["list"][0]["vod_content"], self.s.HOME)
            self.assertEqual(self.http.call_count, 1)
            clock.return_value = 160
            self.assertEqual(self.s.homeVideoContent()["list"][0]["vod_id"], "/tw/video/12/ab-12")
            self.assertEqual(self.http.call_count, 2)

    def test_block_on_category_does_not_extend_home_pause(self):
        self.http.side_effect = [reply("denied", 403), reply(self.HOME)]
        with patch.object(MODULE.time, "monotonic", return_value=0) as clock:
            self.s.categoryContent("latest", 1, False, {})
            clock.return_value = 59
            notice = self.s.homeContent(False)["list"][0]
            self.assertIn("最新存取受限", notice["vod_name"])
            self.assertEqual(self.http.call_count, 1)
            clock.return_value = 61
            self.assertEqual(len(self.s.homeContent(False)["list"]), 2)
            self.assertEqual(self.http.call_count, 2)

    def test_history_and_validation(self):
        for value in ("https://example.net/tw/video/9/x", "/tw/video/12/%2e%2e",
                      "/tw/video/3/a%2fb", "file:///tw/video/2", "/tw/actress/45", "javascript:bad"):
            self.assertFalse(self.s.playerContent("AV01", value, [])["url"])
        self.http.assert_not_called()
        self.http.side_effect = [reply(self.PAGE), reply("<title>登入</title><div id='player'></div>")]
        self.assertTrue(self.s.playerContent("AV01", "/tw/video/1", [])["url"])
        self.assertFalse(self.s.playerContent("AV01", "/tw/video/2", [])["url"])

    def test_timeout_and_invalid_catalog(self):
        self.http.side_effect = [requests.Timeout(), reply("broken", mime="application/json")]
        self.assertIn("逾時", self.s.homeContent(False)["list"][0]["vod_name"])
        self.assertEqual(self.s.categoryContent("latest", 1, False, {})["list"][0]["vod_id"], "status:latest")
        self.assertIn("逾時", self.s.detailContent(["status"])["list"][0]["vod_name"])


if __name__ == "__main__":
    unittest.main()
