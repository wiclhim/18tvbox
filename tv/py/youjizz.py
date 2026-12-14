# -*- coding: utf-8 -*-
"""youjizz：詳情頁內嵌 JSON 有各清晰度直連 mp4，取最高清晰度播放。

來源：tv/XYQHiker/youjizz.json 改寫。
實測注意：搜尋參數是 q（/search?q=關鍵字），設定檔的 ?search= 會被導回首頁；
列表縮圖在 img 的 data-original；分類 /categories/<slug>-<頁>.html。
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
    HOST = "https://www.youjizz.com"
    UA = ("Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 "
          "(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36")
    HEADERS = {"User-Agent": UA, "Accept-Language": "zh-TW,zh;q=0.9",
               "Referer": HOST + "/"}
    CATEGORIES = [
        ("最新", "/newest-clips/"), ("熱門", "/most-popular/"),
        ("人氣排行", "/top-rated/"), ("趨勢", "/trending/"),
        ("日本人", "/categories/japanese-"), ("中國人", "/categories/chinese-"),
        ("日本未經審查", "/categories/japanese-uncensored-"),
        ("亞洲人", "/categories/asian-"), ("動漫hentai", "/categories/hentai-"),
        ("媽媽", "/categories/mom-"), ("體內射精", "/categories/creampie-"),
        ("韓國人", "/categories/korean-"),
    ]

    def __init__(self):
        super().__init__()
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)

    def init(self, extend="{}"):
        return None

    def getName(self):
        return "youjizz"

    def isVideoFormat(self, url):
        u = str(url or "").lower()
        return u.endswith(".mp4") or ".m3u8" in u

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.session.close()

    def homeContent(self, filter):
        classes = [{"type_id": path, "type_name": name}
                   for name, path in self.CATEGORIES]
        return {"class": classes, "filters": {},
                "list": self._list(self.HOST + "/random?country=cn"),
                "parse": 0, "jx": 0}

    def homeVideoContent(self):
        return {"list": self._list(self.HOST + "/random?country=cn"),
                "parse": 0, "jx": 0}

    def categoryContent(self, tid, pg, filter, extend):
        path = str(tid or "/newest-clips/")
        page = int(pg) if str(pg).isdigit() else 1
        url = self.HOST + path + "%d.html?country=cn" % page
        videos = self._list(url)
        return {"page": page, "pagecount": 9999, "limit": len(videos) or 20,
                "total": 999999, "list": videos, "parse": 0, "jx": 0}

    def searchContent(self, key, quick, pg="1"):
        key = str(key or "").strip()
        if not key:
            return {"page": 1, "pagecount": 1, "limit": 20, "total": 0,
                    "list": [], "parse": 0, "jx": 0}
        page = int(pg) if str(pg).isdigit() else 1
        if page > 1:
            url = self.HOST + "/search/%s-%d.html" % (
                urllib.parse.quote(key), page)
        else:
            url = self.HOST + "/search?q=" + urllib.parse.quote(key)
        videos = self._list(url)
        return {"page": page, "pagecount": 9999, "limit": len(videos) or 20,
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
        if resp.status_code >= 400:
            return {"list": [], "parse": 0, "jx": 0}
        root = etree.HTML(resp.content)
        title = self._meta(root, "property", "og:title")
        if not title:
            title = self._clean(root.xpath("string(//title)"))
        pic = self._meta(root, "property", "og:image")
        desc = self._meta(root, "name", "description")
        play_url = ""
        best = self._best_stream(resp.text)
        if best:
            label, stream = best
            play_url = "%s$%s" % (label, stream)
        vod = {"vod_id": url, "vod_name": title, "vod_pic": pic,
               "vod_content": desc, "vod_play_from": "youjizz",
               "vod_play_url": play_url}
        return {"list": [vod], "parse": 0, "jx": 0}

    def playerContent(self, flag, id, vipFlags):
        url = str(id or "")
        if not url:
            return {"parse": 0, "playUrl": "", "url": ""}
        return {"parse": 0, "playUrl": "", "url": url,
                "header": {"User-Agent": self.UA, "Referer": self.HOST + "/"}}

    def _best_stream(self, html):
        """取最高清晰度直連 mp4；沒有時退回 master.m3u8。"""
        best_q = -1
        best_url = ""
        for quality, filename in re.findall(
                r'"quality":"(\d+)","filename":"((?:https?:)?(?:\\?/){2}[^"]+)"', html):
            try:
                q = int(quality)
            except ValueError:
                continue
            url = filename.replace("\\/", "/").replace("\\/", "/")
            if url.startswith("//"):
                url = "https:" + url
            if q > best_q:
                best_q, best_url = q, url
        if best_url:
            return ("%dP" % best_q, best_url)
        m3u8 = re.findall(r'"((?:https?:)?(?:\\?/){2}[^"]*master\.m3u8[^"]*)"', html)
        if m3u8:
            url = m3u8[0].replace("\\/", "/")
            if url.startswith("//"):
                url = "https:" + url
            return ("HLS", url)
        return None

    def _list(self, url):
        try:
            resp = self.session.get(url, timeout=20)
        except requests.RequestException:
            return []
        if resp.status_code >= 400:
            return []
        root = etree.HTML(resp.content)
        videos = []
        for thumb in root.xpath("//*[contains(@class,'video-thumb')]"):
            a = thumb.xpath(".//a[contains(@class,'frame')][@href]")
            if not a:
                a = thumb.xpath(".//a[@href]")
            if not a:
                continue
            href = a[0].get("href") or ""
            title = self._clean("".join(
                thumb.xpath(".//*[contains(@class,'video-title')]//text()")))
            if not title:
                title = (a[0].get("title") or "").strip()
            img = (thumb.xpath(".//img/@data-original") or thumb.xpath(".//img/@data-src")
                   or thumb.xpath(".//img/@src"))
            pic = img[0] if img else ""
            if pic.startswith("//"):
                pic = "https:" + pic
            time = self._clean("".join(
                thumb.xpath(".//*[contains(@class,'time')]//text()")))
            if title and href:
                videos.append({"vod_id": self.HOST + href if href.startswith("/")
                               else href,
                               "vod_name": title, "vod_pic": pic,
                               "vod_remarks": time})
        return videos

    def _meta(self, root, attr, value):
        tags = root.xpath("//meta[@%s='%s']/@content" % (attr, value))
        return tags[0].strip() if tags else ""

    @staticmethod
    def _clean(text):
        return re.sub(r"\s+", " ", text or "").strip()
