# -*- coding: utf-8 -*-
"""ACG漫畫網。依站方播放器的方式選擇畫質並載入 HLS 子清單。"""
from html import unescape
from urllib.parse import parse_qs, quote, urljoin, urlsplit, urlunsplit
import re
import time

import requests

try:
    from base.spider import Spider as BaseSpider
except ImportError:
    class BaseSpider:
        pass


class Spider(BaseSpider):
    SITE = "https://www.acgmhaa.com"
    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.8",
        "Referer": "https://www.acgmhaa.com/",
    }
    # 分類 id（網址路徑）→ 顯示用繁體名
    CATEGORIES = (
        ("hanime", "最新裡番番劇"),
        ("gif", "最新H動畫"),
    )
    PAGE_SIZE = 27

    def __init__(self):
        super().__init__()
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)
        self._recent = {}

    def init(self, extend="{}"):
        return None

    def getName(self):
        return "ACG漫畫網"

    def homeContent(self, filter):
        classes = [{"type_id": cid, "type_name": name}
                   for cid, name in self.CATEGORIES]
        return {"class": classes,
                "list": self._list_page(self.SITE + "/hanime/"),
                "parse": 0, "jx": 0}

    def homeVideoContent(self):
        return {"list": self._list_page(self.SITE + "/hanime/"),
                "parse": 0, "jx": 0}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page(pg)
        tid = str(tid or "hanime").strip()
        if tid not in ("hanime", "gif"):
            tid = "hanime"
        url = "%s/%s/index-%d.html" % (self.SITE, tid, page)
        html = self._fetch(url)
        items = self._parse_list(html) if html else []
        return {"page": page,
                "pagecount": self._pagecount(html, tid) if html else page,
                "limit": self.PAGE_SIZE, "total": 0,
                "list": items, "parse": 0, "jx": 0}

    def searchContent(self, key, quick, pg="1"):
        # 本站搜尋表單本身忽略關鍵字，/?q= 回傳內容與首頁相同，
        # 無法實現關鍵字搜尋，誠實回空，不拿未篩選的清單充數。
        return {"page": 1, "pagecount": 1, "limit": 0, "total": 0,
                "list": [], "parse": 0, "jx": 0}

    @staticmethod
    def _variant(master, child):
        # 對應站方 player-init 的 HLS 清單請求。只傳給同來源的子清單，
        # 不改寫已帶參數的簽名，也不把主清單的參數傳給分段或其他主機。
        parent = urlsplit(master)
        target = urlsplit(urljoin(master, child))
        if (target.scheme != "https" or target.netloc != parent.netloc
                or not target.path.lower().endswith(".m3u8")):
            return ""
        if parent.query and "m" not in parse_qs(target.query, keep_blank_values=True):
            params = [target.query, parent.query, "from=" + quote(parent.path, safe="")]
            target = target._replace(query="&".join(p for p in params if p))
        return urlunsplit(target._replace(fragment=""))

    def _streams(self, master, referer):
        host = urlsplit(master).hostname or ""
        if not master.startswith("https://") or not host.endswith(".acgnngca.com"):
            return {}
        try:
            r = self.session.get(master, headers={"Referer": referer, "Origin": self.SITE},
                                 timeout=10, allow_redirects=False)
        except requests.RequestException:
            return {}
        if r.status_code != 200:
            return {}
        lines = r.content.decode("utf-8-sig", "replace").strip().splitlines()
        if not lines or lines[0].strip() != "#EXTM3U":
            return {}
        streams = {}
        quality = None
        for line in lines[1:]:
            line = line.strip()
            if line.startswith("#EXTINF:"):
                return {"auto": master}
            if line.startswith("#EXT-X-STREAM-INF:"):
                m = re.search(r'RESOLUTION=\d+x(\d+)|NAME="(\d+)[Pp]"', line)
                quality = (m.group(1) or m.group(2)) if m else "auto"
            elif quality and line and not line.startswith("#"):
                link = self._variant(master, line)
                if link:
                    streams.setdefault(quality, link)
                quality = None
        return streams

    def _choices(self, path, page=None):
        # 詳情頁與播放請求間短暫共用結果，歷史紀錄只保存路徑與畫質。
        cached = self._recent.get(path)
        if page is None and cached and time.monotonic() - cached[0] < 30:
            return cached[1]
        if page is None:
            page = self._fetch(self.SITE + path)
        master = self._master_url(page)
        streams = self._streams(master, self.SITE + path) if master else {}
        if streams:
            self._recent = {path: (time.monotonic(), streams)}
        return streams

    def detailContent(self, ids):
        path = urlsplit(str(ids[0])).path if ids else ""
        if not re.fullmatch(r"/(?:hanime|gif)/\d+\.html", path):
            return {"list": []}
        page = self._fetch(self.SITE + path)
        if not page:
            return {"list": []}
        title = unescape(self._title(page))
        poster = re.search(r'<video[^>]*poster="([^"]+)"', page)
        streams = self._choices(path, page)
        if not streams:
            return {"list": []}
        # 手機優先使用 720P，其他畫質保留為可選項。
        levels = sorted(streams, key=lambda q: (q != "720", -int(q) if q.isdigit() else 0))
        parts = []
        for q in levels:
            label = q + "P" if q.isdigit() else "自動"
            parts.append(label + "$" + path + "@" + q)
        return {"list": [{
            "vod_id": path, "vod_name": title,
            "vod_pic": urljoin(self.SITE, unescape(poster.group(1))) if poster else "",
            "vod_content": title, "vod_remarks": "",
            "vod_play_from": "ACG漫畫網", "vod_play_url": "#".join(parts),
        }]}

    def playerContent(self, flag, id, vipFlags):
        value = str(id or "")
        path, _, q = value.rpartition("@")
        page = self.SITE + "/"
        url = ""
        if re.fullmatch(r"/(?:hanime|gif)/\d+\.html", path):
            page = self.SITE + path
            url = self._choices(path).get(q, "")
        elif value.startswith("https://"):
            # 相容舊的播放紀錄，避免直接交給手機不完整的主清單。
            choices = self._streams(value, page)
            url = choices.get("720") or next(iter(choices.values()), "")
        return {"parse": 0, "playUrl": "", "url": url,
                "header": {"User-Agent": self.HEADERS["User-Agent"],
                           "Referer": page, "Origin": self.SITE},
                "contentType": "application/vnd.apple.mpegurl"}

    def isVideoFormat(self, url):
        u = str(url or "").lower()
        return u.endswith(".m3u8") or ".m3u8?" in u or u.endswith(".mp4")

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
                resp = self.session.get(url, timeout=15)
            except requests.RequestException:
                time.sleep(1 + attempt)
                continue
            if resp.status_code in (401, 403, 429):
                return ""
            if resp.status_code != 200:
                time.sleep(1 + attempt)
                continue
            text = resp.content.decode("utf-8", "replace")
            if "Attention Required" in text or "cf-challenge" in text:
                return ""
            return text
        return ""

    def _parse_list(self, html):
        items = []
        if not html:
            return items
        # 以 <div class="grid-item"> 切塊，避免巢狀 div 讓非貪婪匹配提前結束。
        chunks = re.split(r'<div class="grid-item">', html)
        for chunk in chunks[1:]:
            m = re.search(r'<a\s+href="([^"]+)"[^>]*>', chunk)
            if not m:
                continue
            href = m.group(1)
            title = ""
            tm = re.search(r'<span class="title">([^<]+)</span>', chunk)
            if tm:
                title = tm.group(1).strip()
            if not title:
                am = re.search(r'title="([^"]+)"', chunk)
                title = am.group(1).strip() if am else ""
            pic = ""
            im = re.search(r'<img[^>]*src="([^"]+)"', chunk)
            if im:
                pic = urljoin(self.SITE, unescape(im.group(1)))
            remarks = []
            for cls in ("media", "time", "view"):
                sm = re.search(r'<span class="%s[^"]*">([^<]+)</span>' % cls,
                               chunk)
                if sm and sm.group(1).strip():
                    remarks.append(sm.group(1).strip())
            items.append({
                "vod_id": href,
                "vod_name": unescape(title),
                "vod_pic": pic,
                "vod_remarks": " ".join(remarks),
            })
        return items

    def _pagecount(self, html, tid="hanime"):
        nums = [int(n) for n in re.findall(
            r'/%s/index-(\d+)\.html' % re.escape(tid), html or "")]
        if nums:
            return max(nums)
        return 9999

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
        # 去掉站名後綴，只留影片標題。
        return title.split("-")[0].strip() if "-" in title else title

    def _master_url(self, html):
        if not html:
            return ""
        m = re.search(r'masterUrl:\s*"([^"]+)"', html)
        if not m:
            m = re.search(r'(https?://[^\s"\'\\]+\.m3u8[^\s"\'\\]*)', html)
            if not m:
                return ""
            return unescape(m.group(1))
        url = m.group(1).replace("\\/", "/").replace("\\u0026", "&")
        return unescape(url)
