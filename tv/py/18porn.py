# -*- coding: utf-8 -*-
"""18porn HTML spider for TVBox / OK影視。

站方 https://iwant-sex.com/（18porn.cc）：列表卡片為
div.col-sm-6.col-md-4.col-lg-4，連結 /video/{id}.html，
標題 span.video-title、封面 img data-src、片長 .duration；
分類：影片 /videos/?sortby=newest&page={pg}、臺灣
/categories/?c=20&page={pg}、自拍 /categories/?c=1&page={pg}；
搜尋 /search/?search_query={wd}&page={pg}。
詳情頁 player.src({src: 'https://iwant-sex.com/videos/{id}/{id}.m3u8'})
即為播放連結（實測 cdn 域名亦可，沿用站方給的連結）。
原設定檔的「分類／標籤」二級目錄是站內分類索引頁（非影片
列表），py 版不列入分類，僅保留三個影片分類。
"""
import re
import time
import urllib.parse

import requests

try:
    from base.spider import Spider as BaseSpider
except ImportError:
    class BaseSpider:
        pass


class Spider(BaseSpider):
    SITE = "https://iwant-sex.com"
    SITE_KEY = "csp_xbpq_18porn"
    THUMB = re.compile(r"(?:webp/)?[A-Za-z0-9_-]+\.(?:png|jpe?g|webp)(?:\.webp)?", re.I)
    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.8",
        "Referer": "https://iwant-sex.com/",
    }
    CATEGORIES = (
        ("videos", "影片"),
        ("20", "臺灣"),
        ("1", "自拍"),
    )
    PAGE_SIZE = 30

    def __init__(self):
        super().__init__()
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)

    def _cover(self, url):
        if not url:
            return ""
        # 有些播放器不解析圖片網址後的 #Referer，改由頻道送出來源標頭。
        source = urllib.parse.urlsplit(urllib.parse.urljoin(self.SITE + "/", url))
        folder = "/images/thumbnail/"
        if source.hostname != "iwant-sex.com" or not source.path.startswith(folder):
            return url
        thumb = source.path[len(folder):]
        if not self.THUMB.fullmatch(thumb):
            return url
        proxy = self.getProxyUrl() if hasattr(self, "getProxyUrl") else ""
        if not proxy:
            return source.geturl() + "#Referer$" + self.HEADERS["Referer"]
        params = {"type": "cover", "thumb": thumb}
        if "siteKey=" not in proxy:
            params["siteKey"] = self.SITE_KEY
        return proxy + ("&" if "?" in proxy else "?") + urllib.parse.urlencode(params)

    def localProxy(self, param):
        thumb = param.get("thumb") or ""
        if param.get("type") != "cover" or not self.THUMB.fullmatch(thumb):
            return [400, "text/plain", b"Invalid thumbnail"]
        # 僅接受本站縮圖路徑。WebP 不可用時再讀取原圖。
        candidates = [thumb]
        if thumb.startswith("webp/") and thumb.endswith(".webp") and self.THUMB.fullmatch(thumb[5:-5]):
            candidates.append(thumb[5:-5])
        for name in candidates:
            url = self.SITE + "/images/thumbnail/" + name
            try:
                resp = self.session.get(url, headers={"Referer": self.SITE + "/", "Accept": "image/*"},
                                        timeout=10, allow_redirects=False)
            except requests.RequestException:
                continue
            if resp.status_code != 200:
                continue
            data = resp.content
            # 來源的 .png 檔也可能實際為 JPEG。
            if data.startswith(b"RIFF") and data[8:12] == b"WEBP":
                return [200, "image/webp", data]
            if data.startswith(b"\xff\xd8\xff"):
                return [200, "image/jpeg", data]
            if data.startswith(b"\x89PNG\r\n\x1a\n"):
                return [200, "image/png", data]
        return [502, "text/plain", b"Thumbnail unavailable"]

    def init(self, extend="{}"):
        return None

    def getName(self):
        return "18porn"

    def homeContent(self, filter):
        classes = [{"type_id": cid, "type_name": name}
                   for cid, name in self.CATEGORIES]
        return {"class": classes,
                "list": self._parse_cards(self._fetch(self.SITE + "/")),
                "parse": 0, "jx": 0}

    def homeVideoContent(self):
        return {"list": self._parse_cards(self._fetch(self.SITE + "/")),
                "parse": 0, "jx": 0}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page(pg)
        tid = str(tid or "videos").strip()
        if tid == "videos":
            url = "%s/videos/?sortby=newest&page=%d" % (self.SITE, page)
        elif tid in ("20", "1"):
            url = "%s/categories/?c=%s&page=%d" % (self.SITE, tid, page)
        else:
            url = "%s/videos/?sortby=newest&page=%d" % (self.SITE, page)
        html = self._fetch(url)
        items = self._parse_cards(html) if html else []
        return {"page": page, "pagecount": 9999,
                "limit": self.PAGE_SIZE, "total": 0,
                "list": items, "parse": 0, "jx": 0}

    def searchContent(self, key, quick, pg="1"):
        key = (key or "").strip()
        if not key:
            return {"page": 1, "pagecount": 1, "limit": 0, "total": 0,
                    "list": [], "parse": 0, "jx": 0}
        page = self._page(pg)
        url = "%s/search/?search_query=%s&page=%d" % (
            self.SITE, urllib.parse.quote(key), page)
        html = self._fetch(url)
        items = self._parse_cards(html) if html else []
        return {"page": page, "pagecount": 9999,
                "limit": self.PAGE_SIZE, "total": 0,
                "list": items, "parse": 0, "jx": 0}

    def detailContent(self, ids):
        if not ids:
            return {"list": [], "parse": 0, "jx": 0}
        url = self._abs_url(str(ids[0]).strip())
        html = self._fetch(url)
        if not html:
            return {"list": [], "parse": 0, "jx": 0}
        title = self._title(html)
        pic = ""
        m = re.search(
            r'<meta\s+property="og:image"\s+content="([^"]+)"', html)
        if m:
            pic = m.group(1)
        play_url = ""
        m = re.search(r"player\.src\(\{\s*src:\s*'([^']+)'", html)
        if m:
            play_url = m.group(1)
        if not play_url:
            m = re.search(
                r'(https?://[^\s"\'\\]+\.m3u8[^\s"\'\\]*)', html)
            if m:
                play_url = m.group(1)
        if not play_url:
            return {"list": [], "parse": 0, "jx": 0}
        return {"list": [{
            "vod_id": str(ids[0]),
            "vod_name": title,
            "vod_pic": self._cover(pic),
            "vod_content": title,
            "vod_remarks": "",
            "vod_play_from": "18porn",
            "vod_play_url": "高清$" + play_url,
        }], "parse": 0, "jx": 0}

    def playerContent(self, flag, id, vipFlags):
        url = str(id or "")
        if not url:
            return {"parse": 0, "playUrl": "", "url": ""}
        return {"parse": 0, "playUrl": "", "url": url,
                "header": {"User-Agent": self.HEADERS["User-Agent"],
                           "Referer": self.SITE + "/"}}

    def isVideoFormat(self, url):
        u = str(url or "").lower()
        return u.endswith(".m3u8") or ".m3u8?" in u or u.endswith(".mp4")

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.session.close()

    # -- 內部方法 ----------------------------------------------------
    def _fetch(self, url):
        for attempt in range(3):
            try:
                resp = self.session.get(url, timeout=20)
            except requests.RequestException:
                time.sleep(1 + attempt)
                continue
            if resp.status_code != 200:
                time.sleep(1 + attempt)
                continue
            text = resp.text or ""
            if "Attention Required" in text or "cf-challenge" in text:
                time.sleep(1 + attempt)
                continue
            return text
        return ""

    def _parse_cards(self, html):
        items = []
        if not html:
            return items
        seen = set()
        # 以 /video/{id}.html 連結切塊，逐塊取標題／封面／片長。
        chunks = re.split(r'href="/video/(\d+)\.html"', html)
        # chunks: [前綴, id, 塊, id, 塊, ...]
        for i in range(1, len(chunks) - 1, 2):
            vid = chunks[i]
            if vid in seen:
                continue
            chunk = chunks[i + 1][:3000]
            # 下一張卡片開始前截斷，避免抓到別人的標題。
            nxt = chunk.find('href="/video/')
            if nxt > 0:
                chunk = chunk[:nxt]
            tm = re.search(
                r'<span class="video-title[^>]*>([^<]+)</span>', chunk)
            if not tm:
                continue
            title = tm.group(1).strip()
            if not title:
                continue
            pic = ""
            im = re.search(r'<img[^>]*data-src="([^"]+)"', chunk)
            if im:
                pic = im.group(1)
            remarks = ""
            dm = re.search(
                r'<div class="duration">.*?([\d:]{4,})', chunk, re.S)
            if dm:
                remarks = dm.group(1).strip()
            seen.add(vid)
            items.append({"vod_id": "/video/%s.html" % vid,
                          "vod_name": title,
                          "vod_pic": self._cover(pic),
                          "vod_remarks": remarks})
        return items

    def _page(self, pg):
        try:
            return max(1, int(pg))
        except (TypeError, ValueError):
            return 1

    def _abs_url(self, path):
        if path.startswith("http"):
            return path
        return self.SITE + (path if path.startswith("/") else "/" + path)

    def _title(self, html):
        m = re.search(r'<title>([^<]+)</title>', html or "")
        if not m:
            return ""
        title = m.group(1).strip()
        for sep in (" - 18porn", " | 18porn"):
            if sep in title:
                title = title.split(sep)[0].strip()
        return title
