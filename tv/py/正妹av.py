# -*- coding: utf-8 -*-
"""正妹av HTML spider for TVBox / OK影視。

站方 http://goodav17.com/ ，列表為伺服器直出 HTML：
分類／搜尋頁的影片在 #content 下的 .movie 裡（標題取 img
alt、連結 a href /html/{id}/、封面 img src；第一個 .movie
常是 native_ads 廣告，要跳過）。首頁數據開關原本就是關的，
homeContent 直接取最新分類（/1/）。

播放：詳情頁內嵌 ggjav.com 的 embed iframe
/main/embed?u={base64(mp4)}，embed 頁裡有 {mp4}/index.m3u8，
實測 GET 200；直連 mp4 本體會回 400，一定要走 m3u8。

分類網址：/{分類}/{頁}/（最新分類為空，即 /{頁}/）；
搜尋：/search/{關鍵字}/{頁}/。
"""
import base64
import re
import time

import requests

try:
    from base.spider import Spider as BaseSpider
except ImportError:
    class BaseSpider:
        pass


class Spider(BaseSpider):
    SITE = "http://goodav17.com"
    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.8",
        "Referer": "http://goodav17.com/",
    }
    # 分類路徑 → 顯示用繁體名（路徑含簡體字是站方網址原樣，不可轉繁體）
    CATEGORIES = (
        ("", "最新"),
        ("local", "本土自拍"),
        ("vr", "VR"),
        ("type/無碼", "全部分類"),
    )
    # 全部分類下的子分類
    SUB_CATEGORIES = (
        ("type/無碼", "無碼"),
        ("type/人妻", "人妻"),
        ("type/巨乳", "巨乳"),
        ("type/OL", "OL"),
        ("type/潮吹", "潮吹"),
        ("type/中出", "中出"),
        ("type/絲襪", "絲襪"),
        ("type/強迫", "強迫"),
        ("type/教師或家教", "教師或家教"),
        ("type/學生", "學生"),
        ("type/空姐", "空姐"),
        ("type/護士", "護士"),
    )

    def __init__(self):
        super().__init__()
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)

    def init(self, extend="{}"):
        return None

    def getName(self):
        return "正妹av"

    def homeContent(self, filter):
        classes = [{"type_id": cid, "type_name": name}
                   for cid, name in self.CATEGORIES]
        filters = {"type/無碼": [{"key": "cateId", "name": "分類",
                                  "value": [{"n": n, "v": v}
                                            for v, n in self.SUB_CATEGORIES]}]}
        return {"class": classes, "filters": filters,
                "list": self._list_page(self.SITE + "/1/"),
                "parse": 0, "jx": 0}

    def homeVideoContent(self):
        return {"list": self._list_page(self.SITE + "/1/"),
                "parse": 0, "jx": 0}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page(pg)
        tid = str(tid or "").strip()
        if isinstance(extend, dict) and extend.get("cateId"):
            tid = str(extend["cateId"]).strip()
        known = [c[0] for c in self.CATEGORIES] + \
                [c[0] for c in self.SUB_CATEGORIES]
        if tid not in known:
            tid = ""
        if tid:
            url = "%s/%s/%d/" % (self.SITE, tid, page)
        else:
            url = "%s/%d/" % (self.SITE, page)
        html = self._fetch(url)
        items = self._parse_list(html) if html else []
        return {"page": page, "pagecount": 9999 if items else page,
                "limit": 24, "total": 0,
                "list": items, "parse": 0, "jx": 0}

    def searchContent(self, key, quick, pg="1"):
        key = str(key or "").strip()
        if not key:
            return {"page": 1, "pagecount": 1, "limit": 0, "total": 0,
                    "list": [], "parse": 0, "jx": 0}
        from urllib.parse import quote
        page = self._page(pg)
        html = self._fetch(self.SITE + "/search/" + quote(key) + "/%d/" % page)
        items = self._parse_list(html) if html else []
        return {"page": page, "pagecount": 9999 if items else page,
                "limit": len(items), "total": 0,
                "list": items, "parse": 0, "jx": 0}

    def detailContent(self, ids):
        if not ids:
            return {"list": [], "parse": 0, "jx": 0}
        url = self._abs_url(str(ids[0]).strip())
        html = self._fetch(url)
        if not html:
            return {"list": [], "parse": 0, "jx": 0}
        play_url = self._resolve_play_url(html)
        if not play_url:
            return {"list": [], "parse": 0, "jx": 0}
        title = self._title(html)
        pic = ""
        pm = re.search(r'<meta property="og:image" content="([^"]+)"', html)
        if pm:
            pic = pm.group(1)
        vod_type = self._field(html, "類型：")
        year = self._field(html, "更新：")
        return {"list": [{
            "vod_id": str(ids[0]),
            "vod_name": title,
            "vod_pic": pic,
            "vod_type": vod_type,
            "vod_year": year[:4] if year else "",
            "vod_content": title,
            "vod_remarks": "",
            "vod_play_from": "正妹av",
            "vod_play_url": "播放$" + play_url,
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
        return u.endswith(".m3u8") or ".m3u8?" in u

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.session.close()

    def _list_page(self, url):
        html = self._fetch(url)
        return self._parse_list(html) if html else []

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

    def _parse_list(self, html):
        items = []
        if not html:
            return items
        # 注意：影片 div 用單引號 <div class='movie'>，廣告 div 用雙引號
        # <div class="movie native_ads">；以下切法只切到影片 div，廣告
        # 本來就切不到（movie 後面是空格不是引號）。
        chunks = re.split(r'''<div class=["']movie["']''', html)
        for chunk in chunks[1:]:
            # 第一個 .movie 常是 native_ads 廣告，跳過。
            if chunk.lstrip().startswith(" native_ads"):
                continue
            if "native_ads" in chunk[:60]:
                continue
            m = re.search(r'''<a\s+[^>]*href=["']([^"']*?/html/\d+/)["']''',
                          chunk)
            if not m:
                continue
            href = m.group(1)
            title = ""
            pic = ""
            im = re.search(r'''<img[^>]*alt=["']([^"']*)["']''', chunk)
            if im:
                title = im.group(1).strip()
            # 標題前綴「免費線上成人影片,免費線上A片,」是站方固定文字，去掉。
            for prefix in ("免費線上成人影片,免費線上A片,",
                           "免費線上成人影片,免費線上A片"):
                if title.startswith(prefix):
                    title = title[len(prefix):].strip()
                    break
            if not title:
                continue
            pm = re.search(r'''<img[^>]*?\s(?:large_image|src)=["']([^"']+)["']''',
                           chunk)
            if pm:
                pic = pm.group(1)
            items.append({
                "vod_id": href,
                "vod_name": title,
                "vod_pic": pic,
                "vod_remarks": "",
            })
        return items

    def _resolve_play_url(self, html):
        """詳情頁 embed iframe → ggjav embed 頁 → {mp4}/index.m3u8。"""
        m = re.search(
            r'''["']((?:https?:)?//[^"']*?/main/embed\?u=[^"']+)["']''',
            html or "")
        if not m:
            return ""
        embed_url = m.group(1)
        if embed_url.startswith("//"):
            embed_url = "https:" + embed_url
        # 先直接從 embed 頁抓 m3u8。
        embed_html = self._fetch(embed_url)
        if embed_html:
            em = re.search(r'(https?://[^\s"\'\\]+\.m3u8[^\s"\'\\]*)',
                           embed_html)
            if em:
                return em.group(1)
        # 後備：base64 解出 mp4 後補 /index.m3u8。
        tm = re.search(r'[?&]u=([A-Za-z0-9+/=%]+)', embed_url)
        if not tm:
            return ""
        try:
            mp4 = base64.b64decode(tm.group(1)).decode("utf-8")
        except (ValueError, UnicodeDecodeError):
            return ""
        if mp4.startswith("http") and mp4.endswith(".mp4"):
            return mp4 + "/index.m3u8"
        return ""

    @staticmethod
    def _title(html):
        m = re.search(r'<title>([^<]+)</title>', html or "")
        if not m:
            return ""
        title = m.group(1).strip()
        # 標題形如「SONE-852-... - 正妹AV | ...」，去掉站名後綴。
        title = title.split(" - ")[0].strip()
        return title

    @staticmethod
    def _field(html, label):
        m = re.search(re.escape("<p>" + label) + r'(.*?)</p>', html or "", re.S)
        if not m:
            return ""
        return re.sub(r'<[^>]+>', '', m.group(1)).strip()

    @staticmethod
    def _page(value):
        try:
            return max(1, int(value))
        except (TypeError, ValueError):
            return 1

    def _abs_url(self, path):
        if path.startswith("http"):
            return path
        return self.SITE + (path if path.startswith("/") else "/" + path)
