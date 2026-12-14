# -*- coding: utf-8 -*-
"""52av2：首頁／搜尋走 bad.news（影片直連 Twitter CDN），分類走 52av.one 論壇。

來源：tv/XYQHiker/52av2.json（52av論壇2-XYQHiker）改寫。
實測注意：
- bad.news 列表、詳情頁的 <video class="my-videos"> 自帶 data-source 直連
  m3u8/mp4；抓 twimg 連結時不要帶 bad.news 的 Referer（會回 403）。
- 論壇分類 fid=88（自拍偷拍二區）會被導到登入頁，故分類只留 67、64。
- 論壇帖子本身只有圖片附件、沒有可播影片，詳情只回標題／圖片，不回播放連結。
"""
import re
import urllib.parse

import requests
from lxml import etree

try:
    from base.spider import Spider as BaseSpider
except ImportError:
    class BaseSpider:
        pass


class Spider(BaseSpider):
    BAD = "https://bad.news"
    FORUM = "https://www.52av.one"
    UA = ("Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 "
          "(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36")
    HEADERS = {"User-Agent": UA, "Accept-Language": "zh-TW,zh;q=0.9"}

    # fid -> [(typeid, 顯示名)]，取自設定檔篩選數據
    CLASS_FILTERS = {
        "67": [("", "全部"), ("102", "自拍偷拍"), ("245", "航空1"),
               ("244", "歐美18歲|Teenage"), ("382", "華語AV"), ("246", "航空2"),
               ("128", "亞洲無碼"), ("129", "歐美無碼"), ("130", "中文字幕"),
               ("132", "微乳貧乳"), ("133", "桃尻美臀"), ("131", "美乳巨乳"),
               ("134", "企劃單體"), ("135", "AV女優"), ("140", "清純美少女"),
               ("139", "個人撮影"), ("138", "天然無暇"), ("137", "投稿素人"),
               ("136", "幼齒蘿莉"), ("142", "花嫁若妻"), ("141", "熟女人妻"),
               ("143", "夫妻交換"), ("144", "風俗孃"), ("145", "可愛童顏"),
               ("148", "制服學生服"), ("147", "女子大生"), ("146", "女子校生"),
               ("252", "潮吹噴汁"), ("164", "家教教師"), ("163", "搜查官"),
               ("162", "溫泉旅行"), ("161", "不倫亂倫"), ("160", "近親相姦"),
               ("159", "凌辱虐待SM"), ("158", "輪姦強姦生姦"), ("152", "顏射口射"),
               ("151", "淫亂淫蕩"), ("150", "催眠洗腦"), ("149", "野外露出"),
               ("153", "中出內射"), ("154", "癡漢癡女"), ("157", "調教奴隸"),
               ("156", "約束束縛監禁"), ("155", "亂交雜交"), ("166", "援交少女"),
               ("165", "視訊女郎"), ("170", "人妖"), ("169", "女女同戀"),
               ("167", "男扮女裝"), ("168", "男男同戀"), ("174", "辦公OL"),
               ("173", "美腿絲襪"), ("172", "角色扮演"), ("171", "性感妖艶"),
               ("175", "性感護士"), ("176", "成人動漫"), ("177", "無露寫真")],
        "64": [("", "全部"), ("250", "自拍"), ("251", "偷拍"), ("322", "直播")],
    }

    def __init__(self):
        super().__init__()
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)

    def init(self, extend="{}"):
        return None

    def getName(self):
        return "52av2"

    def isVideoFormat(self, url):
        u = str(url or "").lower()
        return u.endswith(".mp4") or ".m3u8" in u

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.session.close()

    def homeContent(self, filter):
        classes = [{"type_id": "67", "type_name": "華語A片"},
                   {"type_id": "64", "type_name": "自拍偷拍一區"}]
        filters = {}
        for fid, options in self.CLASS_FILTERS.items():
            filters[fid] = [{"key": "class", "name": "分類",
                             "value": [{"v": v, "n": n} for v, n in options]}]
        return {"class": classes, "filters": filters,
                "list": self._bad_list(self.BAD + "/search/q-学生"),
                "parse": 0, "jx": 0}

    def homeVideoContent(self):
        return {"list": self._bad_list(self.BAD + "/search/q-学生"),
                "parse": 0, "jx": 0}

    def categoryContent(self, tid, pg, filter, extend):
        fid = str(tid or "67")
        cls = ""
        if isinstance(extend, dict):
            cls = extend.get("class") or ""
        url = (self.FORUM + "/forum.php?mod=forumdisplay&fid=" + fid +
               "&filter=typeid&typeid=" + urllib.parse.quote(cls) +
               "&page=" + str(pg) + "&mobile=2")
        try:
            resp = self.session.get(url, timeout=20)
        except requests.RequestException:
            return {"page": pg, "pagecount": 9999, "limit": 20,
                    "total": 999999, "list": [], "parse": 0, "jx": 0}
        if resp.status_code >= 400 or "logging&action=login" in resp.url:
            return {"page": pg, "pagecount": 9999, "limit": 20,
                    "total": 999999, "list": [], "parse": 0, "jx": 0}
        root = etree.HTML(resp.content)
        videos = []
        for li in root.xpath("//*[contains(@class,'threadlist')]"
                             "//li[not(.//script)]"):
            a = li.xpath(".//a[@href]")
            if not a:
                continue
            title = self._clean("".join(
                li.xpath(".//*[contains(@class,'vk_threadlist_pic_title')]//text()")))
            if not title:
                title = self._clean(a[0].xpath("string(.)"))
            href = a[0].get("href") or ""
            img = li.xpath(".//img[@src]")
            pic = self._abs(self.FORUM, img[0].get("src")) if img else ""
            by = self._clean("".join(li.xpath(".//*[contains(@class,'by')]//text()")))
            if title and href:
                videos.append({"vod_id": self._abs(self.FORUM, href),
                               "vod_name": title, "vod_pic": pic,
                               "vod_remarks": by})
        return {"page": pg, "pagecount": 9999, "limit": len(videos) or 20,
                "total": 999999, "list": videos, "parse": 0, "jx": 0}

    def searchContent(self, key, quick, pg="1"):
        key = str(key or "").strip()
        if not key:
            return {"page": 1, "pagecount": 1, "limit": 20, "total": 0,
                    "list": [], "parse": 0, "jx": 0}
        videos = self._bad_list(self.BAD + "/search/q-" +
                                urllib.parse.quote(key))
        return {"page": pg, "pagecount": 9999, "limit": len(videos) or 20,
                "total": 999999, "list": videos, "parse": 0, "jx": 0}

    def detailContent(self, ids):
        if not ids:
            return {"list": [], "parse": 0, "jx": 0}
        url = str(ids[0]).strip()
        if not url.startswith("http"):
            url = self.BAD + url
        try:
            resp = self.session.get(url, timeout=20)
        except requests.RequestException:
            return {"list": [], "parse": 0, "jx": 0}
        if resp.status_code >= 400:
            return {"list": [], "parse": 0, "jx": 0}
        root = etree.HTML(resp.content)
        title = self._meta(root, "property", "og:title")
        if not title:
            title = self._clean(root.xpath("string(//title)"))
        pic = self._meta(root, "property", "og:image")
        desc = self._clean("".join(root.xpath(
            "//*[contains(@class,'desc')]//text()")))
        play_url = ""
        if "bad.news" in url:
            streams = []
            for video in root.xpath("//video[contains(@class,'my-videos')]"):
                src = video.get("data-source") or ""
                poster = video.get("poster") or ""
                if src and src not in streams:
                    streams.append(src)
                if not pic and poster:
                    pic = poster
            if streams:
                # 優先列出站方提供的 MP4，保留其餘格式供播放器選用。
                streams.sort(key=lambda u: not u.split("?", 1)[0].lower().endswith(".mp4"))
                play_url = "#".join("影片%d$%s" % (i, u) for i, u in enumerate(streams, 1))
        else:
            # 論壇帖子：只有圖片附件，沒有可播影片
            img = root.xpath("//img[contains(@src,'mod=image')]/@src")
            if img and not pic:
                pic = self._abs(self.FORUM, img[0])
        vod = {"vod_id": url, "vod_name": title, "vod_pic": pic,
               "vod_content": desc, "vod_play_from": "52av2",
               "vod_play_url": play_url}
        return {"list": [vod], "parse": 0, "jx": 0}

    def playerContent(self, flag, id, vipFlags):
        url = str(id or "")
        if not url:
            return {"parse": 0, "playUrl": "", "url": ""}
        # twimg 直連不要帶 Referer，否則回 403
        return {"parse": 0, "playUrl": "", "url": url,
                "header": {"User-Agent": self.UA}}

    def _bad_list(self, url):
        try:
            resp = self.session.get(url, timeout=20)
        except requests.RequestException:
            return []
        if resp.status_code >= 400:
            return []
        root = etree.HTML(resp.content)
        videos = []
        for table in root.xpath("//*[@id='item-container']//table"):
            link = table.xpath(".//h3/a[@href]")
            if not link:
                continue
            href = link[0].get("href") or ""
            if not href.startswith("/t/"):
                continue
            title = self._clean(link[0].xpath("string(.)"))
            video = table.xpath(".//video[contains(@class,'my-videos')]")
            pic = ""
            if video:
                pic = video[0].get("poster") or ""
            remarks = self._clean("".join(
                table.xpath(".//*[contains(@class,'ct-time')]//text()")))
            if title:
                videos.append({"vod_id": self.BAD + href,
                               "vod_name": title, "vod_pic": pic,
                               "vod_remarks": remarks})
        return videos

    def _meta(self, root, attr, value):
        tags = root.xpath("//meta[@%s='%s']/@content" % (attr, value))
        return tags[0].strip() if tags else ""

    @staticmethod
    def _clean(text):
        return re.sub(r"\s+", " ", text or "").strip()

    @staticmethod
    def _abs(base, url):
        if not url:
            return ""
        return urllib.parse.urljoin(base + "/", url)
