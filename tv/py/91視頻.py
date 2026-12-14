# -*- coding: utf-8 -*-
"""91視頻 HTML spider for TVBox / OK影視。

站方 https://xjtu.lzdneurf.cc（原 xbpq 設定檔的
/category/cate28/、__ARCHIVE_PLAYER__ 規則已失效，站方
已改版）：影片連結為 /videos/{id}/，卡片在
ul.video-items 下的 li.video-item（標題為 img alt、
封面 img data-src）；分類為 /videos/category/{code}/{pg}/；
搜尋 /videos/search/{kw}/ 會轉到 /videos/tag/{kw}/，
翻頁 /videos/tag/{kw}/{pg}/。
詳情頁隱藏的 <video id="player" src="https://91spx.com
/videos/webm/{id}.webm"> 即為播放連結（實測 200，
video/webm），直接播放。
"""
import re
import time
import urllib.parse

import requests
from urllib.parse import quote, urlsplit

try:
    from base.spider import Spider as BaseSpider
except ImportError:
    class BaseSpider:
        pass


class Spider(BaseSpider):
    SITE = "https://xjtu.lzdneurf.cc"
    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.8",
        "Referer": "https://xjtu.lzdneurf.cc/",
    }
    # 分類 code（/videos/category/{code}/）→ 顯示用繁體名
    CATEGORIES = (
        ("gczp", "國產自拍"),
        ("gccm", "國產傳媒"),
        ("gtsj", "經典三級"),
        ("kbtj", "捆綁調教"),
        ("awlq", "暗網獵奇"),
        ("zjmw", "醉酒迷玩"),
        ("hwyz", "戶外野戰"),
        ("thjx", "按摩探花"),
        ("cos", "Cosplay"),
        ("jdjk", "酒店監控"),
        ("zscp", "真實廁拍"),
        ("jtcd", "街頭抄底"),
        ("aihl", "AI換臉"),
        ("aimj", "AI漫劇"),
        ("aicrdj", "AI成人短劇"),
        ("rbav", "日本AV"),
        ("fklw", "瘋狂老外"),
        ("91yc", "91原創"),
        ("hjll", "海角亂倫"),
        ("whhl", "網紅黑料"),
        ("fcb", "反差婊"),
        ("gyds", "街頭搭訕"),
        ("hdm", "H動漫"),
    )
    PAGE_SIZE = 24

    def __init__(self):
        super().__init__()
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)

    def _pic_proxy(self):
        base = self.getProxyUrl()
        if 'siteKey=' not in base:
            base += ('&' if '?' in base else '?') + 'siteKey=' + quote('csp_xbpq_91视频', safe='')
        return base

    @staticmethod
    def _image_response(data):
        if not data:
            return [502, 'text/plain', b'Empty cover']
        for signature, mime in ((b'\xff\xd8\xff', 'image/jpeg'), (b'\x89PNG', 'image/png'),
                                (b'GIF8', 'image/gif'), (b'RIFF', 'image/webp')):
            if data.startswith(signature) and (signature != b'RIFF' or data[8:12] == b'WEBP'):
                return [200, mime, data]
        return [502, 'text/plain', b'Invalid cover']

    _COVER_HOSTS = ('pic.hfdqcn.cn', 'pic.biacea.cn')

    def _cover(self, url):
        if not url or urlsplit(url).hostname not in self._COVER_HOSTS:
            return url or ''
        return self._pic_proxy() + '&type=cover&url=' + quote(url, safe='')

    def _load_cover(self, url):
        try:
            target = urlsplit(url)
            if target.scheme != 'https' or target.netloc not in self._COVER_HOSTS:
                return [400, 'text/plain', b'Invalid URL']
            res = requests.get(url, headers=self.HEADERS, timeout=10, allow_redirects=False)
            res.raise_for_status()
            data = res.content
            if self._image_response(data)[0] != 200:
                from Crypto.Cipher import AES
                from Crypto.Util.Padding import unpad
                cipher = AES.new(b'f5d965df75336270', AES.MODE_CBC, b'97b60394abc2fbe1')
                data = unpad(cipher.decrypt(data), AES.block_size)
            return self._image_response(data)
        except (requests.RequestException, ValueError, ImportError):
            return [502, 'text/plain', b'Cover unavailable']

    def localProxy(self, param):
        if param.get('type') == 'cover':
            return self._load_cover(param.get('url', ''))
        return None

    def init(self, extend="{}"):
        return None

    def getName(self):
        return "91視頻"

    def homeContent(self, filter):
        classes = [{"type_id": cid, "type_name": name}
                   for cid, name in self.CATEGORIES]
        return {"class": classes,
                "list": self._parse_videos(self._fetch(self.SITE + "/")),
                "parse": 0, "jx": 0}

    def homeVideoContent(self):
        return {"list": self._parse_videos(self._fetch(self.SITE + "/")),
                "parse": 0, "jx": 0}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page(pg)
        tid = str(tid or "gczp").strip()
        codes = [c for c, _ in self.CATEGORIES]
        if tid not in codes:
            tid = "gczp"
        url = "%s/videos/category/%s/%d/" % (self.SITE, tid, page)
        html = self._fetch(url)
        items = self._parse_videos(html) if html else []
        return {"page": page, "pagecount": 9999,
                "limit": self.PAGE_SIZE, "total": 0,
                "list": items, "parse": 0, "jx": 0}

    def searchContent(self, key, quick, pg="1"):
        key = (key or "").strip()
        if not key:
            return {"page": 1, "pagecount": 1, "limit": 0, "total": 0,
                    "list": [], "parse": 0, "jx": 0}
        page = self._page(pg)
        enc = urllib.parse.quote(key)
        if page <= 1:
            url = "%s/videos/tag/%s/" % (self.SITE, enc)
        else:
            url = "%s/videos/tag/%s/%d/" % (self.SITE, enc, page)
        html = self._fetch(url)
        items = self._parse_videos(html) if html else []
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
            r'<meta property="og:image" content="([^"]+)"', html)
        if m:
            pic = m.group(1)
        play_url = ""
        m = re.search(
            r'<video[^>]*id="player"[^>]*src="([^"]+)"', html)
        if m:
            play_url = m.group(1)
        if not play_url:
            m = re.search(
                r'(https?://[^\s"\'\\]+/videos/webm/\d+\.webm)', html)
            if m:
                play_url = m.group(1)
        if not play_url:
            return {"list": [], "parse": 0, "jx": 0}
        if not pic:
            m = re.search(
                r'<video[^>]*id="player"[^>]*poster="([^"]+)"', html)
            if m:
                pic = m.group(1)
        return {"list": [{
            "vod_id": str(ids[0]),
            "vod_name": title,
            "vod_pic": self._cover(pic),
            "vod_content": title,
            "vod_remarks": "",
            "vod_play_from": "91視頻",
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
        return (u.endswith(".webm") or u.endswith(".m3u8")
                or ".m3u8?" in u or u.endswith(".mp4"))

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

    def _parse_videos(self, html):
        items = []
        if not html:
            return items
        seen = set()
        # 以 /videos/{id}/ 連結切塊，逐塊取標題（img alt）與封面。
        chunks = re.split(r'href="(/videos/\d+/)"', html)
        for i in range(1, len(chunks) - 1, 2):
            href = chunks[i]
            if href in seen:
                continue
            chunk = chunks[i + 1][:3000]
            nxt = chunk.find('href="/videos/')
            if nxt > 0:
                chunk = chunk[:nxt]
            title = ""
            am = re.search(r'<img[^>]*alt="([^"]+)"', chunk)
            if am:
                title = am.group(1).strip()
            if not title:
                continue
            pic = ""
            im = re.search(r'<img[^>]*data-src="([^"]+)"', chunk)
            if im:
                pic = im.group(1)
            if not pic:
                im = re.search(r'<img[^>]*src="([^"]+)"', chunk)
                if im and "poster_loading" not in im.group(1):
                    pic = im.group(1)
            seen.add(href)
            items.append({"vod_id": href, "vod_name": title,
                          "vod_pic": self._cover(pic), "vod_remarks": ""})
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
        if " | 91视频" in title:
            title = title.split(" | 91视频")[0].strip()
        if title.endswith("高清成人视频在线看"):
            title = title[:-len("高清成人视频在线看")].strip()
        if title.endswith("高清"):
            title = title[:-len("高清")].strip()
        return title
