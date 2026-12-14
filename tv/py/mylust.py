# -*- coding: utf-8 -*-
"""mylust HTML spider for TVBox / OK影視。

站方 https://mylust.com/（KVS 模板）。列表在
div.list-videos 下的 .item：連結 /videos/{id}/{slug}/，
標題 img alt，封面 img data-jpg，片長 .duration。
分類走 /{cid}/{pg}/（最佳為 /best/，無翻頁，第 2 頁起回空）；
搜尋走 /search/?q={wd}（原 xbpq 設定檔用的第三方搜尋域名
bzqiqr.2284.me 已失效，改用站內搜尋）。
詳情頁有多個 <source>（1080p／720p／360p 的 mp4，get_file
連結含時效 token，須現取現用；HEAD 會 302，驗證須用帶
Referer 的 GET）。
"""
import re
import time

import requests

try:
    from base.spider import Spider as BaseSpider
except ImportError:
    class BaseSpider:
        pass


class Spider(BaseSpider):
    SITE = "https://mylust.com"
    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.8",
        "Referer": "https://mylust.com/",
    }
    # 分類 id → 顯示用繁體名；best 無翻頁
    CATEGORIES = (
        ("latest-updates", "最新"),
        ("most-popular", "最多"),
        ("top-rated", "排行"),
        ("most-commented", "熱議"),
        ("most-favourited", "收藏"),
        ("4k", "4K"),
        ("best", "最佳"),
    )

    def __init__(self):
        super().__init__()
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)

    def init(self, extend="{}"):
        return None

    def getName(self):
        return "mylust"

    def homeContent(self, filter):
        classes = [{"type_id": cid, "type_name": name}
                   for cid, name in self.CATEGORIES]
        return {"class": classes,
                "list": self._list_page(self.SITE + "/"),
                "parse": 0, "jx": 0}

    def homeVideoContent(self):
        return {"list": self._list_page(self.SITE + "/"),
                "parse": 0, "jx": 0}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page(pg)
        tid = str(tid or "latest-updates").strip()
        if tid not in ("latest-updates", "most-popular", "top-rated",
                       "most-commented", "most-favourited", "4k", "best"):
            tid = "latest-updates"
        if tid == "best":
            # /best/ 無翻頁，/best/2/ 回 404。
            if page > 1:
                return {"page": page, "pagecount": 1, "limit": 0,
                        "total": 0, "list": [], "parse": 0, "jx": 0}
            url = "%s/best/" % self.SITE
        else:
            url = "%s/%s/%d/" % (self.SITE, tid, page)
        html = self._fetch(url)
        items = self._parse_list(html) if html else []
        return {"page": page, "pagecount": 9999, "limit": 0, "total": 0,
                "list": items, "parse": 0, "jx": 0}

    def searchContent(self, key, quick, pg="1"):
        page = self._page(pg)
        url = "%s/search/?q=%s" % (
            self.SITE, requests.utils.quote(str(key or "")))
        if page > 1:
            url += "&page=%d" % page
        html = self._fetch(url)
        items = self._parse_list(html) if html else []
        return {"page": page, "pagecount": 9999, "limit": 0, "total": 0,
                "list": items, "parse": 0, "jx": 0}

    def detailContent(self, ids):
        if not ids:
            return {"list": [], "parse": 0, "jx": 0}
        url = self._abs_url(str(ids[0]).strip())
        html = self._fetch(url)
        if not html:
            return {"list": [], "parse": 0, "jx": 0}
        title = ""
        m = re.search(r"<title>([^<]+)</title>", html)
        if m:
            title = m.group(1).strip()
            title = re.sub(r"\s*\|\s*MyLust\.com\s*$", "", title)
        parts = []
        for src, label in re.findall(
                r'<source[^>]*src="([^"]+)"[^>]*title="([^"]+)"', html):
            parts.append((label.strip(), src.strip()))
        if not parts:
            # 備援：title 在 src 之後的寫法
            for label, src in re.findall(
                    r'<source[^>]*title="([^"]+)"[^>]*src="([^"]+)"', html):
                parts.append((label.strip(), src.strip()))
        # 個別舊片可能缺高畫質檔（回 410）：用 Range 請求逐一驗證，
        # 只保留可播的畫質，維持原順序（高畫質在前）。同時記下
        # 當次 session cookie，播放時須帶上（無 cookie 會回 410）。
        self._play_cookies = "; ".join(
            "%s=%s" % (c.name, c.value) for c in self.session.cookies)
        play_parts = []
        for label, src in parts:
            if self._playable(src):
                play_parts.append("%s$%s" % (label, src))
        if not play_parts:
            return {"list": [], "parse": 0, "jx": 0}
        return {"list": [{
            "vod_id": str(ids[0]),
            "vod_name": title,
            "vod_pic": "",
            "vod_content": title,
            "vod_remarks": "",
            "vod_play_from": "mylust",
            "vod_play_url": "#".join(play_parts),
        }], "parse": 0, "jx": 0}

    def playerContent(self, flag, id, vipFlags):
        url = str(id or "")
        if not url:
            return {"parse": 0, "playUrl": "", "url": ""}
        header = {"User-Agent": self.HEADERS["User-Agent"],
                  "Referer": self.SITE + "/"}
        # get_file 會驗 session cookie（無 cookie 直接回 410）；
        # detailContent 已把當次 session 的 cookie 記在 self 上。
        if getattr(self, "_play_cookies", ""):
            header["Cookie"] = self._play_cookies
        return {"parse": 0, "playUrl": "", "url": url,
                "header": header}

    def isVideoFormat(self, url):
        u = str(url or "").lower()
        return u.endswith(".m3u8") or ".m3u8?" in u or u.endswith(".mp4") \
            or ".mp4?" in u

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.session.close()

    def _playable(self, url):
        # Range 請求只取 2 bytes 驗證檔案存在，避免下載整部影片。
        # HEAD 會 302 且無參考價值，改用帶 Referer 的 Range GET。
        try:
            resp = self.session.get(
                url, timeout=15, stream=True,
                headers={"Range": "bytes=0-1"})
            ok = resp.status_code in (200, 206)
            resp.close()
            return ok
        except requests.RequestException:
            return False

    def _list_page(self, url):
        html = self._fetch(url)
        return self._parse_list(html) if html else []

    def _fetch(self, url):
        for attempt in range(3):
            try:
                resp = self.session.get(url, timeout=25)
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

    def _parse_list(self, html):
        items = []
        if not html:
            return items
        # 只取 list-videos 區塊內的 .item，避免導覽列的 .item 混入。
        m = re.search(r'class="list-videos[^"]*"[^>]*>(.*?)'
                      r'<div class="(?:pagination|footer)',
                      html, re.S)
        block = m.group(1) if m else html
        for chunk in re.split(r'<div class="item', block)[1:]:
            am = re.search(r'<a\s+href="([^"]*?/videos/\d+/[^"]*)"', chunk)
            if not am:
                continue
            href = am.group(1)
            title = ""
            tm = re.search(r'<img[^>]*alt="([^"]+)"', chunk)
            if tm:
                title = tm.group(1).strip()
            if not title:
                tm = re.search(r'title="([^"]+)"', chunk)
                title = tm.group(1).strip() if tm else ""
            pic = ""
            im = re.search(r'<img[^>]*data-jpg="([^"]+)"', chunk)
            if not im:
                im = re.search(r'<img[^>]*src="([^"]+)"', chunk)
            if im:
                pic = im.group(1)
            remarks = ""
            dm = re.search(r'class="duration">([^<]+)<', chunk)
            if dm:
                remarks = dm.group(1).strip()
            items.append({
                "vod_id": href,
                "vod_name": title,
                "vod_pic": pic,
                "vod_remarks": remarks,
            })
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
