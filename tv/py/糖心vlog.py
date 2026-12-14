# -*- coding: utf-8 -*-
"""糖心vlog HTML spider for TVBox / OK影視。

站方 https://tangxinvlog.pro 是 Astro 靜態站（伺服器直出 HTML）：
- 首頁／全部作品 /videos/：video-grid 內的 .video-card（連結
  /videos/{id}/、標題、封面 t.5gcdn.xyz、片長、博主）
- 博主 /artists/：單頁 91 位博主，artist-card（頭像／部數／粉絲數）；
  點進博主主頁列出該博主全部作品
- 標籤 /tags/{tag}/：同樣是 video-card 列表（未列為分類）
- 搜尋是前端 JS 查 /search-index.json（1749 筆索引，欄位
  [id, 標題, 博主, 標籤[], 片長, 媒體目錄, 描述]），本 spider
  直接抓索引、按站方 JS 的計分規則在本地篩選
- 詳情頁 <video id="player" data-src=".../index.m3u8">，
  實測 m3u8 HEAD/GET 皆 200（AES-128 HLS，播放器可播）

改寫自 tv/xbpq/糖心vlog.json（飛魚規則）。
"""
import re
import time
import unicodedata

import requests

try:
    from base.spider import Spider as BaseSpider
except ImportError:
    class BaseSpider:
        pass


class Spider(BaseSpider):
    SITE = "https://tangxinvlog.pro"
    MEDIA = "https://t.5gcdn.xyz/videos"
    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.8",
        "Referer": "https://tangxinvlog.pro/",
    }
    # 分類 id（網址路徑）→ 顯示用繁體名
    CATEGORIES = (
        ("videos", "全部作品"),
        ("artists", "博主"),
    )
    PAGE_SIZE = 24
    SEARCH_PAGE_SIZE = 24

    def __init__(self):
        super().__init__()
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)
        self._index = None
        self._index_at = 0

    def init(self, extend="{}"):
        return None

    def getName(self):
        return "糖心vlog"

    def homeContent(self, filter):
        classes = [{"type_id": cid, "type_name": name}
                   for cid, name in self.CATEGORIES]
        return {"class": classes,
                "list": self._list_page(self.SITE + "/"),
                "parse": 0, "jx": 0}

    def homeVideoContent(self):
        return {"list": self._list_page(self.SITE + "/videos/"),
                "parse": 0, "jx": 0}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page(pg)
        tid = str(tid or "videos").strip()
        if tid == "artists":
            # 博主頁只有一頁（91 位），第 2 頁起回空。
            if page > 1:
                return {"page": page, "pagecount": 1, "limit": 0,
                        "total": 0, "list": [], "parse": 0, "jx": 0}
            html = self._fetch(self.SITE + "/artists/")
            items = self._parse_artists(html) if html else []
            return {"page": 1, "pagecount": 1, "limit": len(items),
                    "total": len(items), "list": items,
                    "parse": 0, "jx": 0}
        if tid != "videos":
            tid = "videos"
        url = self.SITE + "/videos/" if page == 1 else \
            "%s/videos/%d/" % (self.SITE, page)
        html = self._fetch(url)
        items = self._parse_videos(html) if html else []
        return {"page": page,
                "pagecount": 73, "limit": self.PAGE_SIZE, "total": 1749,
                "list": items, "parse": 0, "jx": 0}

    def searchContent(self, key, quick, pg="1"):
        # 站方搜尋是前端 JS 查 /search-index.json，本 spider 照站方
        # 計分規則在本地篩選；關鍵字原樣傳，不做繁簡轉換。
        page = self._page(pg)
        key = (key or "").strip()
        if not key:
            return {"page": 1, "pagecount": 1, "limit": 0, "total": 0,
                    "list": [], "parse": 0, "jx": 0}
        index = self._search_index()
        if not index:
            return {"page": 1, "pagecount": 1, "limit": 0, "total": 0,
                    "list": [], "parse": 0, "jx": 0}
        kws = self._norm(key).split()
        scored = []
        for order, entry in enumerate(index):
            if len(entry) < 7:
                continue
            title = self._norm(entry[1])
            artist = self._norm(entry[2])
            tags = [self._norm(t) for t in (entry[3] or [])]
            desc = self._norm(entry[6])
            score = 0
            for kw in kws:
                s = 0
                if artist == kw:
                    s += 8
                elif kw in artist:
                    s += 3
                if kw in tags:
                    s += 6
                elif any(kw in t for t in tags):
                    s += 2
                if kw in title:
                    s += 4
                if s == 0 and kw in desc:
                    s += 1
                if s == 0:
                    score = 0
                    break
                score += s
            if score > 0:
                scored.append((score, order, entry))
        scored.sort(key=lambda x: (-x[0], x[1]))
        total = len(scored)
        start = (page - 1) * self.SEARCH_PAGE_SIZE
        page_entries = scored[start:start + self.SEARCH_PAGE_SIZE]
        items = [self._index_item(e) for _, _, e in page_entries]
        pagecount = max(1, -(-total // self.SEARCH_PAGE_SIZE))
        return {"page": page, "pagecount": pagecount,
                "limit": self.SEARCH_PAGE_SIZE, "total": total,
                "list": items, "parse": 0, "jx": 0}

    def detailContent(self, ids):
        if not ids:
            return {"list": [], "parse": 0, "jx": 0}
        vid = str(ids[0]).strip()
        if vid.startswith("artist:"):
            return self._artist_detail(vid[len("artist:"):])
        url = "%s/videos/%s/" % (self.SITE, vid)
        html = self._fetch(url)
        if not html:
            return {"list": [], "parse": 0, "jx": 0}
        title = ""
        m = re.search(r"<h1[^>]*>([^<]+)</h1>", html)
        if m:
            title = m.group(1).strip()
        play_url = ""
        m = re.search(r'<video[^>]*data-src="([^"]+)"', html)
        if m:
            play_url = m.group(1)
        if not play_url:
            return {"list": [], "parse": 0, "jx": 0}
        pic = ""
        m = re.search(r'<video[^>]*data-poster="([^"]+)"', html)
        if m:
            pic = m.group(1)
        artist = ""
        m = re.search(r'<a href="/artists/[^"]+"[^>]*>([^<]+?)\s*全部作品</a>',
                      html)
        if m:
            artist = m.group(1).strip()
        duration = ""
        m = re.search(r"<time[^>]*>[^<]*</time>\s*<span[^>]*>([^<]+)</span>",
                      html)
        if m:
            duration = m.group(1).strip()
        tags = re.findall(
            r'<a class="tag-link"[^>]*>([^<]+)</a>', html)
        content = title
        m = re.search(r'<div class="video-desc"[^>]*>([^<]+)', html)
        if m:
            content = m.group(1).strip()
        return {"list": [{
            "vod_id": vid,
            "vod_name": title,
            "vod_pic": pic,
            "vod_actor": artist,
            "vod_remarks": duration,
            "vod_content": content,
            "vod_tag": "、".join(tags),
            "vod_play_from": "糖心vlog",
            "vod_play_url": "高清$" + play_url,
        }], "parse": 0, "jx": 0}

    def playerContent(self, flag, id, vipFlags):
        url = str(id or "").strip()
        if not url:
            return {"parse": 0, "playUrl": "", "url": ""}
        if url.endswith(".m3u8") or ".m3u8?" in url:
            return {"parse": 0, "playUrl": "", "url": url,
                    "header": {"User-Agent": self.HEADERS["User-Agent"],
                               "Referer": self.SITE + "/"}}
        # 博主頁的劇集連結是影片頁網址，先抓詳情頁取出 m3u8。
        html = self._fetch(url)
        if html:
            m = re.search(r'<video[^>]*data-src="([^"]+)"', html)
            if m:
                url = m.group(1)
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

    # -- 內部工具 --

    def _artist_detail(self, href):
        """博主詳情：把該博主的作品列為劇集，點劇集經 playerContent
        解析 m3u8 播放。"""
        html = self._fetch(self.SITE + href)
        if not html:
            return {"list": [], "parse": 0, "jx": 0}
        items = self._parse_videos(html)
        if not items:
            return {"list": [], "parse": 0, "jx": 0}
        name = href.strip("/").split("/")[-1]
        try:
            from urllib.parse import unquote
            name = unquote(name)
        except Exception:
            pass
        play_url = "#".join(
            "%s$%s/videos/%s/" % (it["vod_name"], self.SITE, it["vod_id"])
            for it in items)
        return {"list": [{
            "vod_id": "artist:" + href,
            "vod_name": name,
            "vod_pic": "",
            "vod_remarks": "%d 部作品" % len(items),
            "vod_content": "%s 的全部作品" % name,
            "vod_play_from": "糖心vlog",
            "vod_play_url": play_url,
        }], "parse": 0, "jx": 0}

    def _list_page(self, url):
        html = self._fetch(url)
        return self._parse_videos(html) if html else []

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
            return resp.content.decode("utf-8", "replace")
        return ""

    def _fetch_json(self, url):
        for attempt in range(3):
            try:
                resp = self.session.get(url, timeout=25)
            except requests.RequestException:
                time.sleep(1 + attempt)
                continue
            if resp.status_code != 200:
                time.sleep(1 + attempt)
                continue
            try:
                return resp.json()
            except ValueError:
                return None
        return None

    def _search_index(self):
        # 索引 331KB，10 分鐘內重用，TVBox 每次搜尋不重抓。
        if self._index is not None and time.time() - self._index_at < 600:
            return self._index
        data = self._fetch_json(self.SITE + "/search-index.json")
        if isinstance(data, list):
            self._index = data
            self._index_at = time.time()
            return data
        return None

    @staticmethod
    def _norm(s):
        return unicodedata.normalize("NFKC", str(s or "")).lower()

    def _index_item(self, entry):
        vid, title, artist, _tags, duration, media_dir = entry[:6]
        return {
            "vod_id": vid,
            "vod_name": title,
            "vod_pic": "%s/%s/cover.jpg" % (self.MEDIA, media_dir),
            "vod_actor": artist,
            "vod_remarks": duration or "",
        }

    def _parse_videos(self, html):
        items = []
        if not html:
            return items
        chunks = re.split(r'<a class="video-card"', html)
        for chunk in chunks[1:]:
            m = re.search(r'href="(/videos/([0-9a-f]+)/)"', chunk)
            if not m:
                continue
            vid = m.group(2)
            title = ""
            tm = re.search(r'title="([^"]+)"', chunk)
            if tm:
                title = tm.group(1).strip()
            if not title:
                hm = re.search(r'<h3 class="title">([^<]+)</h3>', chunk)
                title = hm.group(1).strip() if hm else ""
            if not title:
                continue
            pic = ""
            im = re.search(r'<img[^>]*src="([^"]+)"', chunk)
            if im:
                pic = im.group(1)
            artist = ""
            am = re.search(r'<div class="meta">\s*<span>([^<]+)</span>',
                          chunk)
            if am:
                artist = am.group(1).strip()
            remarks = []
            qm = re.search(r'<span class="quality">([^<]+)</span>', chunk)
            if qm:
                remarks.append(qm.group(1).strip())
            dm = re.search(r'<span class="duration">([^<]+)</span>', chunk)
            if dm:
                remarks.append(dm.group(1).strip())
            items.append({
                "vod_id": vid,
                "vod_name": title,
                "vod_pic": pic,
                "vod_actor": artist,
                "vod_remarks": " ".join(remarks),
            })
        return items

    def _parse_artists(self, html):
        items = []
        if not html:
            return items
        chunks = re.split(r'<a class="artist-card"', html)
        for chunk in chunks[1:]:
            m = re.search(r'href="(/artists/[^"]+/)"', chunk)
            if not m:
                continue
            href = m.group(1)
            name = ""
            nm = re.search(r'<div class="name">([^<]+)</div>', chunk)
            if nm:
                name = nm.group(1).strip()
            if not name:
                continue
            pic = ""
            im = re.search(r'<img[^>]*src="([^"]+)"', chunk)
            if im:
                pic = im.group(1)
                if pic.startswith("/"):
                    pic = self.SITE + pic
            stats = re.findall(r'<div class="stat">([^<]+)</div>', chunk)
            items.append({
                "vod_id": "artist:" + href,
                "vod_name": name,
                "vod_pic": pic,
                "vod_remarks": " ".join(s.strip() for s in stats),
            })
        return items

    @staticmethod
    def _page(pg):
        try:
            return max(1, int(pg))
        except (TypeError, ValueError):
            return 1
