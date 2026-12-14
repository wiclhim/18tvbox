# -*- coding: utf-8 -*-
"""91porn_asia：WordPress 站，詳情頁 meta itemprop contentUrl 即直連 mp4。

來源：tv/XYQHiker/91porn_asia.json 改寫。
實測注意：分類頁與搜尋有時回 HTTP 500，但頁面內容仍正常、有文章列表，
因此只要解析得到文章就視為成功，不以狀態碼為準。
分類連結中的簡體路徑（如 /category/国产/）是站方網址原樣，必須保持不變。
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
    HOST = "https://91porn.asia"
    UA = ("Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 "
          "(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36")
    HEADERS = {"User-Agent": UA, "Accept-Language": "zh-TW,zh;q=0.9",
               "Referer": HOST + "/"}
    # (顯示名, 分類路徑)；路徑為站方原樣
    CATEGORIES = [
        ("最新", "/"), ("Onlyfans", "/category/onlyfans-zh/"),
        ("中出", "/category/中出/"), ("中國", "/category/中国-zh/"),
        ("人妻", "/category/人妻/"), ("制服誘惑", "/category/制服诱惑/"),
        ("國產AV", "/category/国产/"), ("多P", "/category/多p/"),
        ("女友", "/category/女友/"), ("巨乳", "/category/巨乳/"),
        ("無碼", "/category/无码/"), ("日本 JAV", "/category/jav-zh/"),
        ("未分類", "/category/未分类/"), ("歐美", "/category/欧美/"),
        ("素人", "/category/素人/"), ("標籤分類", "/tag/3p/"),
    ]

    def __init__(self):
        super().__init__()
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)

    def init(self, extend="{}"):
        return None

    def getName(self):
        return "91porn_asia"

    def isVideoFormat(self, url):
        return str(url or "").lower().endswith(".mp4")

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.session.close()

    def homeContent(self, filter):
        classes = [{"type_id": path, "type_name": name}
                   for name, path in self.CATEGORIES]
        return {"class": classes, "filters": {},
                "list": self._list(self.HOST + "/zh"),
                "parse": 0, "jx": 0}

    def homeVideoContent(self):
        return {"list": self._list(self.HOST + "/zh"), "parse": 0, "jx": 0}

    def categoryContent(self, tid, pg, filter, extend):
        path = str(tid or "/")
        page = int(pg) if str(pg).isdigit() else 1
        url = self.HOST + "/zh" + path
        if page > 1:
            url = url.rstrip("/") + "/page/%d/" % page
        videos = self._list(url)
        return {"page": page, "pagecount": 9999, "limit": len(videos) or 20,
                "total": 999999, "list": videos, "parse": 0, "jx": 0}

    def searchContent(self, key, quick, pg="1"):
        key = str(key or "").strip()
        if not key:
            return {"page": 1, "pagecount": 1, "limit": 20, "total": 0,
                    "list": [], "parse": 0, "jx": 0}
        videos = self._list(self.HOST + "/zh/?s=" +
                            urllib.parse.quote(key))
        return {"page": pg, "pagecount": 9999, "limit": len(videos) or 20,
                "total": 999999, "list": videos, "parse": 0, "jx": 0}

    def detailContent(self, ids):
        if not ids:
            return {"list": [], "parse": 0, "jx": 0}
        url = str(ids[0]).strip()
        if not url.startswith("http"):
            url = self.HOST + url
        try:
            resp = self.session.get(url, timeout=20)
        except requests.RequestException:
            return {"list": [], "parse": 0, "jx": 0}
        # 有些詳情頁回 500，但仍帶有完整的影片中繼資料。
        if resp.status_code not in (200, 500) or not resp.content:
            return {"list": [], "parse": 0, "jx": 0}
        root = etree.HTML(resp.content.decode("utf-8", "replace"))
        if root is None:
            return {"list": [], "parse": 0, "jx": 0}
        title = self._meta(root, "property", "og:title")
        if not title:
            title = self._clean(root.xpath("string(//title)"))
        pic = self._meta(root, "property", "og:image")
        desc = self._meta(root, "name", "description")
        mp4 = root.xpath("//meta[@itemprop='contentUrl']/@content")
        if not mp4 or not mp4[0].startswith(("https://", "http://")):
            return {"list": [], "parse": 0, "jx": 0}
        play_url = "播放$" + urllib.parse.quote(mp4[0], safe=":/?&=%+@,;-._~")
        vod = {"vod_id": url, "vod_name": title, "vod_pic": pic,
               "vod_content": desc, "vod_play_from": "91porn_asia",
               "vod_play_url": play_url}
        return {"list": [vod], "parse": 0, "jx": 0}

    def playerContent(self, flag, id, vipFlags):
        url = str(id or "")
        if not url:
            return {"parse": 0, "playUrl": "", "url": ""}
        return {"parse": 0, "playUrl": "", "url": url,
                "header": {"User-Agent": self.UA, "Referer": self.HOST + "/"}}

    def _list(self, url):
        # 站方偶爾回 500 但內容正常：重試一次，有文章就接受
        html = ""
        for _ in range(2):
            try:
                resp = self.session.get(url, timeout=20)
                html = resp.text
                if resp.status_code < 500 or "article" in html:
                    break
            except requests.RequestException:
                return []
        if not html:
            return []
        root = etree.HTML(html)
        videos = []
        for art in root.xpath("//*[@id='main']//article"):
            a = art.xpath(".//a[@title][@href]")
            if not a:
                continue
            title = (a[0].get("title") or "").strip()
            href = a[0].get("href") or ""
            img = art.xpath('.//img/@data-src') or art.xpath('.//img/@src')
            pic = img[0] if img else ""
            views = self._clean("".join(
                art.xpath(".//*[contains(@class,'views')]//text()")))
            dur = self._clean("".join(
                art.xpath(".//*[contains(@class,'duration')]//text()")))
            remarks = " ".join(x for x in (views, dur) if x)
            if title and href:
                videos.append({"vod_id": href, "vod_name": title,
                               "vod_pic": pic, "vod_remarks": remarks})
        return videos

    def _meta(self, root, attr, value):
        tags = root.xpath("//meta[@%s='%s']/@content" % (attr, value))
        return tags[0].strip() if tags else ""

    @staticmethod
    def _clean(text):
        return re.sub(r"\s+", " ", text or "").strip()
