# -*- coding: utf-8 -*-
"""清單只保留影片編號，正片與畫質以原站播放器為準。"""
import time
from html.parser import HTMLParser
from urllib.parse import parse_qs, quote, urljoin, urlsplit

import requests

try:
    from base.spider import Spider as BaseSpider
except ImportError:
    class BaseSpider:
        pass


class _Cards(HTMLParser):
    """逐張讀取卡片，避免不同影片的標題、縮圖相互錯配。"""

    def __init__(self, origin):
        super().__init__(convert_charrefs=True)
        self.origin = origin
        self.items = []
        self.seen = set()
        self.card = None
        self.field = None

    def _finish(self):
        card = self.card
        self.card = self.field = None
        if not card or not card.get("vid") or card["vid"] in self.seen:
            return
        title = " ".join(card["title"].split()) or card.get("alt", "").strip()
        if not title:
            return
        vid = card["vid"]
        self.seen.add(vid)
        self.items.append({"vod_id": vid, "vod_name": title,
                           "vod_pic": card.get("pic", ""),
                           "vod_remarks": card["duration"].strip()})

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        classes = (a.get("class") or "").split()
        if "video-item-container" in classes:
            self._finish()
            self.card = {"title": "", "duration": ""}
        if tag == "a" and "/watch" in (a.get("href") or ""):
            target = urlsplit(a["href"])
            if target.path.rstrip("/").endswith("/watch"):
                vid = parse_qs(target.query).get("v", [""])[0]
                if vid.isdigit():
                    if self.card and self.card.get("vid") not in (None, vid):
                        self._finish()
                    if self.card is None:
                        self.card = {"title": "", "duration": ""}
                    self.card["vid"] = vid
                    self.card["alt"] = a.get("title") or self.card.get("alt", "")
        if self.card is None:
            return
        if tag == "img" and ("main-thumb" in classes or "pic" not in self.card):
            src = a.get("data-src") or a.get("data-original") or a.get("src")
            if src:
                self.card["pic"] = urljoin(self.origin, src)
            if a.get("alt"):
                self.card["alt"] = a["alt"]
        if "title" in classes or "home-rows-videos-title" in classes:
            self.field = ("title", tag)
        elif "duration" in classes:
            self.field = ("duration", tag)

    def handle_data(self, text):
        if self.field and self.card:
            self.card[self.field[0]] += text

    def handle_endtag(self, tag):
        if self.field and tag == self.field[1]:
            self.field = None

    def close(self):
        super().close()
        self._finish()


class _Player(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.inside = False
        self.sources = {}
        self.meta = {}

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "meta" and a.get("property") in ("og:title", "og:image"):
            self.meta[a["property"]] = a.get("content") or ""
        if tag == "video":
            self.inside = a.get("id") == "player"
        if self.inside and tag == "source":
            size = a.get("size") or ""
            src = a.get("src") or ""
            url = urlsplit(src)
            if (size.isdigit() and len(size) <= 4 and url.scheme in ("", "https")
                    and url.path.lower().endswith(".mp4") and "/jmpres/" not in url.path):
                self.sources[size] = src

    def handle_endtag(self, tag):
        if tag == "video":
            self.inside = False


class Spider(BaseSpider):
    HOST = "https://hanime1.me"
    INDEX = "https://www.hanime888.com"
    NAME = "Hanime"

    def init(self, extend=""):
        self.session = requests.Session()
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept-Encoding": "gzip, deflate",
            "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.7",
        }
        self.last_error = ""
        self.last_page = None
        self.last_player = None

    def getName(self):
        return self.NAME

    def isVideoFormat(self, url):
        return urlsplit(str(url or "")).path.lower().endswith(".mp4")

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.session.close()

    def _get(self, url):
        host = urlsplit(url).netloc
        headers = dict(self.headers, Referer="https://" + host + "/")
        self.last_error = ""
        try:
            # 相容只接受網址和 headers 的舊版 TVBox fetch。
            if host != urlsplit(self.HOST).netloc and callable(getattr(self, "fetch", None)):
                response = self.fetch(url, headers=headers)
            else:
                response = self.session.get(url, headers=headers, timeout=10)
            if response is None:
                self.last_error = "未收到來源回應"
                return ""
            if response.status_code != 200:
                self.last_error = "HTTP " + str(response.status_code)
                return ""
            text = response.content.decode("utf-8", "replace")
            if "<title>Just a moment" in text or "cf-chl-widget" in text:
                self.last_error = "來源要求驗證"
                return ""
            return text
        except requests.Timeout:
            self.last_error = "連線逾時"
        except requests.exceptions.SSLError:
            self.last_error = "憑證驗證失敗"
        except requests.ConnectionError:
            self.last_error = "無法連線"
        except requests.RequestException as exc:
            self.last_error = type(exc).__name__
        return ""

    def _listing(self, url):
        now = time.monotonic()
        if self.last_page and self.last_page[0] == url and now - self.last_page[1] < 40:
            return self.last_page[2]
        page = self._get(url)
        parser = _Cards(self.INDEX)
        if page:
            parser.feed(page)
            parser.close()
        if parser.items:
            self.last_page = (url, time.monotonic(), parser.items)
        elif "query=" not in url and parse_qs(urlsplit(url).query).get("page", ["1"])[0] == "1":
            error = self.last_error or "頁面未提供影片清單"
            return [{"vod_id": "status", "vod_name": self.NAME + " " + error,
                     "vod_pic": "", "vod_remarks": "連線狀態"}]
        return parser.items

    def homeContent(self, filter):
        classes = [
            {'type_name': '最新上市', 'type_id': 'latest_rank'},
            {'type_name': '裡番', 'type_id': '裡番'},
            {'type_name': '泡麵番', 'type_id': '泡麵番'},
            {'type_name': 'Motion Anime', 'type_id': 'Motion Anime'},
            {'type_name': '3DCG', 'type_id': '3DCG'},
            {'type_name': '2D動畫', 'type_id': '2D動畫'},
            {'type_name': 'AI生成', 'type_id': 'AI生成'},
            {'type_name': 'MMD', 'type_id': 'MMD'},
            {'type_name': 'Cosplay', 'type_id': 'Cosplay'},
            {'type_name': '本日排行', 'type_id': 'daily_rank'},
            {'type_name': '本週排行', 'type_id': 'weekly_rank'},
            {'type_name': '本月排行', 'type_id': 'monthly_rank'}
        ]
        sort_options = [
            {"n": "最新上市", "v": "最新上市"},
            {"n": "最新上傳", "v": "最新上傳"},
            {"n": "本日排行", "v": "本日排行"},
            {"n": "本週排行", "v": "本週排行"},
            {"n": "本月排行", "v": "本月排行"},
            {"n": "觀看次數", "v": "觀看次數"}
        ]
        filters = {}
        for item in classes:
            filters[item['type_id']] = [{"key": "sort", "name": "排序", "value": sort_options}]
        return {'class': classes, 'filters': filters, 'list': self.homeVideoContent()['list']}

    def homeVideoContent(self):
        return {'list': self.categoryContent('latest_rank', '1', False, {}).get('list', [])}

    def categoryContent(self, tid, pg, filter, extend):
        page = max(1, int(pg or 1))
        sort = (extend or {}).get('sort') or '最新上市'

        if str(tid).endswith('_rank'):
            rank_map = {'latest_rank': '最新上市', 'daily_rank': '本日排行', 'weekly_rank': '本週排行', 'monthly_rank': '本月排行'}
            order = sort if tid == 'latest_rank' else rank_map.get(tid, '最新上市')
            url = f"{self.INDEX}/search?sort={quote(order)}&page={page}"
        else:
            # 分類請求必須使用 genre 參數
            url = f"{self.INDEX}/search?genre={quote(tid)}&sort={quote(sort)}&page={page}"

        items = self._listing(url)
        more = bool(items) and items[0]['vod_id'] != 'status'
        return {'list': items, 'page': page, 'pagecount': page + int(more),
                'limit': len(items) or 60, 'total': 0}

    def searchContent(self, key, quick, pg='1', extend=None):
        page = max(1, int(pg or 1))
        url = f'{self.INDEX}/search?query={quote(str(key or ""))}&page={page}'
        items = self._listing(url) if key else []
        return {'list': items, 'page': page, 'pagecount': page + int(bool(items)),
                'limit': len(items), 'total': 0}

    def _player(self, vid):
        if (self.last_player and self.last_player[0] == vid
                and time.monotonic() - self.last_player[1] < 20):
            return self.last_player[2]
        data = _Player()
        page = self._get(self.HOST + "/watch?v=" + vid)
        if page:
            data.feed(page)
            data.close()
            if data.sources:
                self.last_player = (vid, time.monotonic(), data)
        return data

    def detailContent(self, ids):
        value = str(ids[0]) if ids else ""
        prefix = self.HOST + "/watch?v="
        vid = value[len(prefix):] if value.startswith(prefix) else value
        if not vid.isdigit():
            return {"list": []}
        data = self._player(vid)
        if not data.sources:
            return {"list": []}
        levels = sorted(data.sources, key=lambda q: (q != "720", -int(q)))
        episodes = [q + "P$" + vid + "@" + q for q in levels]
        return {"list": [{
            "vod_id": value, "vod_name": data.meta.get("og:title") or vid,
            "vod_pic": data.meta.get("og:image", ""),
            "vod_play_from": self.NAME, "vod_play_url": "#".join(episodes),
        }]}

    def playerContent(self, flag, id, vipFlags):
        value = str(id or "")
        if value.startswith(self.HOST + "/watch?v="):
            value = value[len(self.HOST + "/watch?v="):].replace("|", "@", 1)
        vid, _, q = value.partition("@")
        if not vid.isdigit() or not q.isdigit():
            return {"parse": 0, "url": ""}
        page = self.HOST + "/watch?v=" + vid
        src = self._player(vid).sources.get(q)
        if not src:
            return {"parse": 0, "url": ""}
        return {"parse": 0, "playUrl": "", "url": urljoin(page, src),
                "header": {"User-Agent": self.headers["User-Agent"], "Referer": page}}
