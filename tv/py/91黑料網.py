# -*- coding: utf-8 -*-
"""91黑料網 HTML spider for TVBox / OK影視。

站方主域名會輪換（隨機子域名＋多個備用域名）：發布頁
https://91heilw.github.io/publish.js 列出子域名與後綴域名，
入口頁 https://chigua91.net/ 與 https://active.cosqugir.cc
會轉到當前主站。spider 每次先解析當前可用主站（快取於
本次實例內），再抓內容。

內容分兩種：
- 吃瓜文章（/archives/{id}/）：列表卡片為 article 內的
  span.post-card-title；分類 /category/{slug}/{pg}/；
  搜尋 /search/{kw}/（會轉到 /tag/{kw}/）。文章內若有
  <video data-playback-cid data-playback-index>，播放走
  POST /playback {cid, index} → data.streams.main（m3u8，
  實測 200）；沒有影片的文章誠實回空（不硬湊播放連結）。
- 成人短劇（/video/{id}/）：/drama/ 索引頁以 JSON-LD
  ItemList 列出劇名與連結，翻頁 /drama/page/{pg}/；
  詳情頁內嵌 drama-data JSON 列出各集 episode_id，
  播放走 GET /action/drama/play?episode_id={id} →
  data.url（m3u8，實測 200），在 playerContent 內解析，
  避免詳情一次打幾十個 API。
"""
import json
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
    LANDING = "https://chigua91.net/"
    ACTIVE = "https://active.cosqugir.cc/"
    PUBLISH_JS = "https://91heilw.github.io/publish.js?20240903"
    FALLBACKS = ("https://91heiliao.net", "https://91heilw.com",
                 "https://91hlw17.net")
    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.8",
    }
    # 分類 slug（/category/{slug}/）→ 顯示用繁體名
    CATEGORIES = (
        ("jinr-chigua", "今日吃瓜"),
        ("xiaoyuan-baoliao", "校園爆料"),
        ("mingxing-chigua", "明星吃瓜"),
        ("wanghong-heiliao", "網紅黑料"),
        ("meiri-dasai", "每日大賽"),
        ("lunli-dagua", "倫理大瓜"),
        ("shehui-shijian", "社會事件"),
        ("ai-yuanchuang", "AI原創"),
        ("91-tanhua", "91探花"),
        ("cunzhi-dasai", "村支大賽"),
        ("heiliao-bikan", "黑料必看"),
        ("91-yingshi", "91影視"),
        ("91-jinman", "91禁漫"),
        ("fancha-heiliao", "反差黑料"),
        ("lieqi-zhongkou", "獵奇重口"),
        ("drama", "成人短劇"),
    )
    PAGE_SIZE = 25

    def __init__(self):
        super().__init__()
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)
        self._base = None

    def _pic_proxy(self):
        base = self.getProxyUrl()
        if 'siteKey=' not in base:
            base += ('&' if '?' in base else '?') + 'siteKey=' + quote('csp_xbpq_91黑料网.json', safe='')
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
        return "91黑料網"

    def homeContent(self, filter):
        base = self._resolve_base()
        classes = [{"type_id": cid, "type_name": name}
                   for cid, name in self.CATEGORIES]
        return {"class": classes,
                "list": self._parse_articles(
                    self._fetch(base + "/")) if base else [],
                "parse": 0, "jx": 0}

    def homeVideoContent(self):
        base = self._resolve_base()
        return {"list": self._parse_dramas(
            self._fetch(base + "/drama/")) if base else [],
            "parse": 0, "jx": 0}

    def categoryContent(self, tid, pg, filter, extend):
        base = self._resolve_base()
        if not base:
            return {"page": 1, "pagecount": 1, "limit": 0, "total": 0,
                    "list": [], "parse": 0, "jx": 0}
        page = self._page(pg)
        tid = str(tid or "jinr-chigua").strip()
        codes = [c for c, _ in self.CATEGORIES]
        if tid not in codes:
            tid = "jinr-chigua"
        if tid == "drama":
            url = "%s/drama/" % base if page <= 1 else \
                "%s/drama/page/%d/" % (base, page)
            html = self._fetch(url)
            items = self._parse_dramas(html) if html else []
        else:
            url = "%s/category/%s/" % (base, tid) if page <= 1 else \
                "%s/category/%s/%d/" % (base, tid, page)
            html = self._fetch(url)
            items = self._parse_articles(html) if html else []
        return {"page": page, "pagecount": 9999,
                "limit": self.PAGE_SIZE, "total": 0,
                "list": items, "parse": 0, "jx": 0}

    def searchContent(self, key, quick, pg="1"):
        base = self._resolve_base()
        key = (key or "").strip()
        if not key or not base:
            return {"page": 1, "pagecount": 1, "limit": 0, "total": 0,
                    "list": [], "parse": 0, "jx": 0}
        page = self._page(pg)
        enc = urllib.parse.quote(key)
        if page <= 1:
            url = "%s/search/%s/" % (base, enc)
        else:
            url = "%s/tag/%s/%d/" % (base, enc, page)
        html = self._fetch(url)
        items = self._parse_articles(html) if html else []
        return {"page": page, "pagecount": 9999,
                "limit": self.PAGE_SIZE, "total": 0,
                "list": items, "parse": 0, "jx": 0}

    def detailContent(self, ids):
        if not ids:
            return {"list": [], "parse": 0, "jx": 0}
        base = self._resolve_base()
        if not base:
            return {"list": [], "parse": 0, "jx": 0}
        path = str(ids[0]).strip()
        url = path if path.startswith("http") else base + path
        html = self._fetch(url)
        if not html:
            return {"list": [], "parse": 0, "jx": 0}
        title = self._title(html)
        pic = ""
        m = re.search(
            r'<meta property="og:image" content="([^"]+)"', html)
        if m:
            pic = m.group(1)
        if "/archives/" in url:
            play_lines = self._article_play_lines(base, url, html)
            if not play_lines:
                return {"list": [], "parse": 0, "jx": 0}
            return {"list": [{
                "vod_id": str(ids[0]),
                "vod_name": title,
                "vod_pic": self._cover(pic),
                "vod_content": title,
                "vod_remarks": "",
                "vod_play_from": "91黑料網",
                "vod_play_url": "#".join(play_lines),
            }], "parse": 0, "jx": 0}
        # 短劇：從 drama-data JSON 取各集，播放連結在
        # playerContent 內以 episode_id 解析。
        episodes = self._drama_episodes(html)
        if not episodes:
            m = re.search(r'href="(/video/\d+/episode/1/)"', html)
            if m:
                html2 = self._fetch(base + m.group(1))
                episodes = self._drama_episodes(html2) if html2 else []
        if not episodes:
            return {"list": [], "parse": 0, "jx": 0}
        lines = ["第%s集$dr:%s" % (no, eid) for eid, no in episodes]
        return {"list": [{
            "vod_id": str(ids[0]),
            "vod_name": title,
            "vod_pic": self._cover(pic),
            "vod_content": title,
            "vod_remarks": "",
            "vod_play_from": "91黑料網",
            "vod_play_url": "#".join(lines),
        }], "parse": 0, "jx": 0}

    def playerContent(self, flag, id, vipFlags):
        token = str(id or "")
        base = self._resolve_base()
        if token.startswith("dr:") and base:
            try:
                resp = self.session.get(
                    "%s/action/drama/play?episode_id=%s" % (
                        base, token[3:]),
                    headers={"Referer": base + "/"}, timeout=20)
                data = resp.json().get("data") or {}
                url = data.get("url") or ""
                if url:
                    return {"parse": 0, "playUrl": "", "url": url,
                            "header": {
                                "User-Agent":
                                    self.HEADERS["User-Agent"],
                                "Referer": base + "/"}}
            except (requests.RequestException, ValueError):
                pass
            return {"parse": 0, "playUrl": "", "url": ""}
        if re.fullmatch(r"article:\d+:\d+:\d+", token) and base:
            _, cid, index, post = token.split(":")
            page = base + "/archives/" + post + "/"
            return {"parse": 0, "playUrl": "", "url": self._article_stream(base, page, cid, index),
                    "header": {"User-Agent": self.HEADERS["User-Agent"], "Referer": page}}
        if not token:
            return {"parse": 0, "playUrl": "", "url": ""}
        return {"parse": 0, "playUrl": "", "url": token,
                "header": {"User-Agent": self.HEADERS["User-Agent"],
                           "Referer": (base + "/") if base else ""}}

    def isVideoFormat(self, url):
        u = str(url or "").lower()
        return u.endswith(".m3u8") or ".m3u8?" in u or u.endswith(".mp4")

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.session.close()

    # -- 內部方法 ----------------------------------------------------
    def _resolve_base(self):
        if self._base:
            return self._base
        candidates = []
        # 1. 入口頁找主站連結（cosqugir.cc 的隨機子域名入口），跟隨跳轉。
        try:
            resp = self.session.get(self.LANDING, timeout=15)
            for href in re.findall(
                    r'href="(https?://[^"]+)"', resp.text):
                if "cosqugir.cc" in href:
                    candidates.append(href.rstrip("/"))
        except requests.RequestException:
            pass
        # 2. active 入口（跟隨跳轉到隨機子域名主站）。
        candidates.append(self.ACTIVE.rstrip("/"))
        # 3. 發布頁 publish.js 的隨機子域名組合。
        try:
            resp = self.session.get(self.PUBLISH_JS, timeout=15)
            subs = re.findall(
                r"var subdomains = \[(.*?)\];", resp.text, re.S)
            urls = re.findall(r"var urls=\[(.*?)\];", resp.text, re.S)
            if subs and urls:
                sub_list = re.findall(r"'([a-z]+)'", subs[0])
                url_list = re.findall(r"'([a-z0-9.-]+\.[a-z]+)'",
                                      urls[0])
                for dom in url_list:
                    for sub in sub_list[:3]:
                        candidates.append(
                            "https://%s.%s" % (sub, dom))
        except requests.RequestException:
            pass
        candidates.extend(self.FALLBACKS)
        seen = set()
        for cand in candidates:
            if cand in seen:
                continue
            seen.add(cand)
            try:
                resp = self.session.get(cand + "/", timeout=15)
                final = resp.url.rstrip("/")
                # 必須是真正的主站（有文章卡片）；入口／發布頁
                # 也含「91黑料网」字樣，不能只憑站名判斷。
                if resp.status_code == 200 and (
                        "post-card-title" in resp.text):
                    self._base = final
                    return self._base
            except requests.RequestException:
                continue
        return ""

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

    def _parse_articles(self, html):
        items = []
        if not html:
            return items
        seen = set()
        for chunk in re.split(r'<article', html)[1:]:
            m = re.search(r'href="(/archives/\d+/)"', chunk)
            if not m:
                continue
            href = m.group(1)
            if href in seen:
                continue
            tm = re.search(
                r'<span class="post-card-title">([^<]+)</span>', chunk)
            if not tm:
                continue
            title = tm.group(1).strip()
            if not title:
                continue
            pic = ""
            im = re.search(
                r'<img[^>]*data-drama-src="([^"]+)"', chunk)
            if im:
                pic = im.group(1)
            if not pic:
                im = re.search(r'<img[^>]*src="([^"]+)"', chunk)
                if im and "list_placeholder" not in im.group(1):
                    pic = im.group(1)
            seen.add(href)
            items.append({"vod_id": href, "vod_name": title,
                          "vod_pic": self._cover(pic), "vod_remarks": ""})
        return items

    def _parse_dramas(self, html):
        items = []
        if not html:
            return items
        seen = set()
        # 先用 JSON-LD ItemList（劇名＋連結齊全）。
        for name, url in re.findall(
                r'"name":"([^"]+)","position":\d+,"url":"'
                r'(https?://[^"]+/video/\d+/)"', html):
            m = re.search(r'/video/(\d+)/', url)
            if not m:
                continue
            path = "/video/%s/episode/1/" % m.group(1)
            if path in seen:
                continue
            seen.add(path)
            items.append({"vod_id": path, "vod_name": name,
                          "vod_pic": "", "vod_remarks": ""})
        if items:
            # 補封面：drama-card 區塊的 data-drama-src 按順序對應。
            pics = re.findall(
                r'data-drama-src="([^"]+)"',
                re.search(r'drama-grid.*', html, re.S).group(0)
                if re.search(r'drama-grid.*', html, re.S) else "")
            for i, pic in enumerate(pics[:len(items)]):
                items[i]["vod_pic"] = self._cover(pic)
            return items
        return items

    def _article_play_lines(self, base, url, html):
        """文章內每支影片各取一條播放連結。"""
        lines = []
        tags = re.findall(
            r'<video[^>]*data-playback-cid="(\d+)"'
            r'[^>]*data-playback-index="(\d+)"', html)
        post = re.search(r"/archives/(\d+)", url)
        for idx, (cid, vindex) in enumerate(tags):
            label = "播放" if len(tags) == 1 else "第%d段" % (idx + 1)
            token = ("article:%s:%s:%s" % (cid, vindex, post.group(1)) if post
                     else self._article_stream(base, url, cid, vindex))
            if token:
                lines.append("%s$%s" % (label, token))
        return lines

    def _article_stream(self, base, url, cid, index):
        # 站方連結有時效，只在選取影片後請求該段。
        try:
            resp = self.session.post(
                base + "/playback", json={"cid": int(cid), "index": int(index)},
                headers={"Referer": url, "Content-Type": "application/json"}, timeout=20)
            resp.raise_for_status()
            body = resp.json()
            if body.get("code") == 0:
                return ((body.get("data") or {}).get("streams") or {}).get("main") or ""
        except (requests.RequestException, ValueError, AttributeError):
            pass
        return ""

    def _drama_episodes(self, html):
        episodes = []
        if not html:
            return episodes
        m = re.search(
            r'<script id="drama-data" type="application/json">(.*?)'
            r'</script>', html, re.S)
        if not m:
            return episodes
        try:
            data = json.loads(m.group(1))
        except ValueError:
            return episodes
        for ep in data.get("episodes") or []:
            try:
                episodes.append((int(ep["id"]),
                                 int(ep.get("episode_no") or 0)))
            except (KeyError, TypeError, ValueError):
                continue
        return episodes

    def _page(self, pg):
        try:
            return max(1, int(pg))
        except (TypeError, ValueError):
            return 1

    def _title(self, html):
        m = re.search(r'<title>([^<]+)</title>', html or "")
        if not m:
            return ""
        title = m.group(1).strip()
        if " - 91黑料网" in title:
            title = title.split(" - 91黑料网")[0].strip()
        elif "在线观看" in title:
            title = title.split("在线观看")[0].strip()
        return title
