# -*- coding: utf-8 -*-
"""亞色影庫 HTML spider for TVBox / OK影視。

站方 https://www.yasetube.com/ ，列表為伺服器直出 HTML：
首頁／分類頁的影片卡片在 #main 下的 article 裡（標題取 a 的
title 屬性、連結 a href、封面 img data-src、觀看／評分在
.views／.rating-bar span）。詳情頁的完整影片是
<meta itemprop="contentUrl"> 裡的直連 mp4，實測 HEAD 200。

分類網址：{站}/{分類路徑}/page/{頁}?filter={排序}；
搜尋：/?s={關鍵字}。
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
    SITE = "https://www.yasetube.com"
    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.8",
        "Referer": "https://www.yasetube.com/",
    }
    # 分類路徑 → 顯示用繁體名
    CATEGORIES = (
        ("", "全部"),
        ("/video/category/fc2-ppv", "FC2 PPV"),
        ("/video/category/me", "Mesubuta系列"),
        ("/video/category/milf", "MILF人妻無碼"),
        ("/video/category/dalu", "偷拍自拍"),
        ("/video/category/madou", "品牌傳媒"),
        ("/video/category/nvce", "女廁偷拍"),
        ("/video/category/hj", "海角系列"),
        ("/video/tag/00%e5%90%8e", "標籤分類"),
    )
    SORTS = (("latest", "最新"), ("popular", "熱門"),
             ("most-viewed", "觀看次數"), ("random", "隨機"))
    PAGE_SIZE = 20

    def __init__(self):
        super().__init__()
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)

    def init(self, extend="{}"):
        return None

    def getName(self):
        return "亞色影庫"

    def homeContent(self, filter):
        classes = [{"type_id": cid, "type_name": name}
                   for cid, name in self.CATEGORIES]
        filters = {}
        sort_values = [{"n": label, "v": value} for value, label in self.SORTS]
        for cid, _ in self.CATEGORIES:
            filters[cid] = [{"key": "by", "name": "排序", "value": sort_values}]
        return {"class": classes, "filters": filters,
                "list": self._list_page(self.SITE + "/"),
                "parse": 0, "jx": 0}

    def homeVideoContent(self):
        return {"list": self._list_page(self.SITE + "/"),
                "parse": 0, "jx": 0}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page(pg)
        tid = str(tid or "").strip()
        sort = "latest"
        if isinstance(extend, dict):
            sort = extend.get("by") or sort
        if tid and tid not in [c[0] for c in self.CATEGORIES]:
            tid = ""
        if tid:
            url = "%s%s/page/%d?filter=%s" % (self.SITE, tid, page, sort)
        else:
            url = "%s/page/%d/" % (self.SITE, page) if page > 1 else self.SITE + "/"
        html = self._fetch(url)
        items = self._parse_list(html) if html else []
        return {"page": page, "pagecount": 9999 if items else page,
                "limit": self.PAGE_SIZE, "total": 0,
                "list": items, "parse": 0, "jx": 0}

    def searchContent(self, key, quick, pg="1"):
        key = str(key or "").strip()
        if not key:
            return {"page": 1, "pagecount": 1, "limit": 0, "total": 0,
                    "list": [], "parse": 0, "jx": 0}
        from urllib.parse import quote
        html = self._fetch(self.SITE + "/?s=" + quote(key))
        items = self._parse_list(html) if html else []
        return {"page": 1, "pagecount": 1, "limit": len(items), "total": 0,
                "list": items, "parse": 0, "jx": 0}

    def detailContent(self, ids):
        if not ids:
            return {"list": [], "parse": 0, "jx": 0}
        url = self._abs_url(str(ids[0]).strip())
        html = self._fetch(url)
        if not html:
            return {"list": [], "parse": 0, "jx": 0}
        play_url = self._content_url(html)
        if not play_url:
            return {"list": [], "parse": 0, "jx": 0}
        title = self._title(html)
        pic = ""
        m = re.search(r'<meta property="og:image" content="([^"]+)"', html)
        if m:
            pic = m.group(1)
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
            "vod_play_from": "亞色影庫",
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
        return str(url or "").lower().endswith(".mp4")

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
        chunks = re.split(r'<article\b', html)
        for chunk in chunks[1:]:
            m = re.search(r'<a\s+[^>]*href="([^"]+)"[^>]*title="([^"]*)"', chunk)
            if not m:
                m = re.search(r'<a\s+[^>]*title="([^"]*)"[^>]*href="([^"]+)"', chunk)
                if not m:
                    continue
                href, title = m.group(2), m.group(1)
            else:
                href, title = m.group(1), m.group(2)
            title = title.strip()
            if not title or not href:
                continue
            pic = ""
            im = (re.search(r'<img[^>]*\sdata-src="([^"]+)"', chunk)
                  or re.search(r'\sdata-main-thumb="([^"]+)"', chunk)
                  or re.search(r'<img[^>]*\ssrc="([^"]+)"', chunk))
            if im:
                pic = im.group(1)
            remarks = []
            vm = re.search(r'class="views"[^>]*>([^<]+)<', chunk)
            if vm and vm.group(1).strip():
                remarks.append("👁" + vm.group(1).strip())
            rm = re.search(r'class="rating-bar"[^>]*>.*?<span[^>]*>([^<]+)</span>',
                           chunk, re.S)
            if rm and rm.group(1).strip():
                remarks.append("👍" + rm.group(1).strip())
            items.append({
                "vod_id": href,
                "vod_name": title,
                "vod_pic": pic,
                "vod_remarks": " ".join(remarks),
            })
        return items

    @staticmethod
    def _content_url(html):
        m = re.search(r'itemprop="contentUrl"\s+content="([^"]+\.mp4[^"]*)"',
                      html or "")
        if m:
            return m.group(1)
        m = re.search(r'(https?://[^\s"\'\\]+\.mp4[^\s"\'\\]*)', html or "")
        return m.group(1) if m else ""

    @staticmethod
    def _title(html):
        m = re.search(r'<title>([^<]+)</title>', html or "")
        if not m:
            return ""
        return m.group(1).strip().split(" - ")[0].strip()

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
