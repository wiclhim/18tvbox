# -*- coding: utf-8 -*-
"""AV01 台灣站。只使用公開清單和站方影片頁，不下載影片。"""
import json
import re
import time
from urllib.parse import quote, unquote, urljoin, urlsplit

import requests
from bs4 import BeautifulSoup

try:
    from base.spider import Spider as BaseSpider
except ImportError:
    class BaseSpider:
        pass


def _text(value):
    return " ".join(value.split()) if isinstance(value, str) else ""


def _number(value, default=0):
    try:
        return max(0, int(value))
    except (TypeError, ValueError, OverflowError):
        return default


def _local(row, name):
    translations = row.get(name + "_translations")
    if isinstance(translations, dict):
        for key in ("tw", "zh-TW", "zh-Hant", "hk", "cn"):
            value = _text(translations.get(key))
            if value:
                return value
    return _text(row.get(name))


def _duration(value):
    if isinstance(value, str) and re.fullmatch(r"(?:\d+:)?\d{1,2}:\d{2}", value):
        return value
    seconds = _number(value)
    if not seconds:
        return ""
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    return ("%02d:" % hours if hours else "") + "%02d:%02d" % (minutes, seconds)


class Spider(BaseSpider):
    SITE = "https://www.av01.media"
    HOME = SITE + "/tw"
    API = SITE + "/api/v1/videos/"
    GROUPS = (("home", "首頁"), ("hottest", "熱門"), ("latest", "最新"))
    LIMIT = 24

    def init(self, extend=""):
        self.session = requests.Session()
        self.session.headers.update({"Accept-Language": "zh-TW,zh;q=0.9"})
        self.cards = {}
        self.home = None
        self.blocked = None
        self.last_detail = None
        self.notices = {}

    def getName(self):
        return "AV01"

    def destroy(self):
        self.session.close()

    def isVideoFormat(self, url):
        return urlsplit(str(url or "")).path.lower().endswith((".mp4", ".m3u8", ".webm"))

    def manualVideoCheck(self):
        return False

    @classmethod
    def _video_path(cls, value):
        """只接受本站的影片路徑，播放代碼不包含外部網址或查詢參數。"""
        try:
            url = urlsplit(urljoin(cls.HOME + "/", _text(value)))
        except ValueError:
            return ""
        if url.scheme != "https" or url.netloc not in ("www.av01.media", "av01.media"):
            return ""
        match = re.fullmatch(r"/(?:tw/)?video/([1-9][0-9]{0,14})(?:/([^/]+))?/?", url.path)
        if not match:
            return ""
        slug = unquote(match.group(2) or "")
        if slug in (".", "..") or re.search(r"[/\\?#\x00-\x1f]", slug):
            return ""
        return "/tw/video/" + match.group(1) + ("/" + quote(slug, safe="-_.") if slug else "")

    @classmethod
    def _image(cls, *values):
        for value in values:
            value = _text(value)
            if not value or re.search(r"(?:placeholder|loading\.gif|blank\.gif)", value, re.I):
                continue
            try:
                uri = urlsplit(urljoin(cls.HOME + "/", value))
                if uri.scheme == "https" and uri.hostname and not uri.username and not uri.password:
                    return uri._replace(fragment="").geturl()
            except ValueError:
                continue
        return ""

    @staticmethod
    def _cover(vid):
        # 清單沒有提供圖片欄位時，沿用站方依編號排列的標準縮圖路徑。
        return "https://static.av01.tv/media/videos/tmb/%s/1.jpg/format=jpeg/wlv=320" % vid

    def _pause(self, url, reason):
        pages = {self.HOME: "首頁", self.API + "search": "搜尋",
                 self.API + "types/hottest": "熱門", self.API + "types/latest": "最新"}
        message = pages.get(url, "影片頁") + reason
        self.blocked = (time.monotonic() + 60, message)
        return None, message

    def _request(self, url, params=None, body=None):
        """拒絕存取時停止，不改用其他來源。避免首頁多個回呼重複要求同一頁。"""
        if self.blocked and time.monotonic() < self.blocked[0]:
            return None, self.blocked[1] + "，已暫停連線"
        api = url.startswith(self.API)
        accept = "application/json" if api else "text/html,application/xhtml+xml"
        try:
            with self.session.request("POST" if body is not None else "GET", url,
                                      params=params, json=body, headers={"Accept": accept},
                                      stream=True, timeout=(4, 8), allow_redirects=False) as response:
                status = response.status_code
                if status in (401, 403, 429):
                    return self._pause(url, "存取受限（HTTP %d）" % status)
                if status != 200:
                    return None, "原站回應 HTTP %d" % status
                mime = response.headers.get("Content-Type", "").lower()
                if mime and not any(x in mime for x in ("html", "json", "text/plain")):
                    return None, "原站未回傳網頁或清單"
                if _number(response.headers.get("Content-Length")) > 5_000_000:
                    return None, "頁面過大"
                data = bytearray()
                for chunk in response.iter_content(32768):
                    data.extend(chunk)
                    if len(data) > 5_000_000:
                        return None, "頁面過大"
        except requests.Timeout:
            return None, "連線逾時"
        except requests.RequestException:
            return None, "原站連線失敗"

        text = data.decode("utf-8-sig", "replace")
        if re.search(r"<title[^>]*>\s*(Just a moment|Attention Required|Access Denied)|"
                     r"cf-chl-widget|/cdn-cgi/challenge-platform/", text, re.I):
            return self._pause(url, "要求驗證")
        if api:
            try:
                result = json.loads(text)
            except ValueError:
                return None, "原站未提供可讀取的清單"
            if isinstance(result, dict):
                result = result.get("data", result)
            if not isinstance(result, dict) or not isinstance(result.get("videos"), list):
                return None, "清單格式不符"
            return result, ""
        soup = BeautifulSoup(text, "html.parser")
        if soup.select_one(".paywall, .login-required, .age-verification, .members-only") or (
            soup.title and re.search(r"^(登入|登录|Sign in|Login|Age verification)",
                                     soup.title.get_text(strip=True), re.I)
        ):
            return None, "請先在原站確認觀看條件"
        return soup, ""

    def _remember(self, items):
        for item in items:
            self.cards[item["vod_id"]] = item
        while len(self.cards) > 192:
            self.cards.pop(next(iter(self.cards)))

    def _html_cards(self, soup):
        found = {}
        for link in soup.select('a[href*="/video/"]'):
            path = self._video_path(link.get("href"))
            if not path:
                continue
            vid = path.split("/")[3]
            img = link.select_one("img")
            heading = link.select_one("h1,h2,h3,h4,h5,h6,.title")
            title = _text(link.get("title")) or _text(link.get("aria-label"))
            if heading and not title:
                title = heading.get_text(" ", strip=True)
            pic = ""
            if img:
                title = title or _text(img.get("alt"))
                source = link.select_one("picture source[srcset]")
                srcset = _text(img.get("data-srcset") or img.get("srcset") or
                               (source.get("srcset") if source else ""))
                pic = self._image(img.get("data-src"), img.get("data-original"), img.get("data-lazy-src"),
                                  srcset.split(" ")[0].rstrip(","), img.get("src"))
            length = link.select_one(".duration,.video-duration,time")
            label = _duration(length.get_text(strip=True)) if length else ""
            title = title or _text(link.get_text(" ", strip=True))
            card = found.setdefault(vid, {"vod_id": path, "vod_name": "", "vod_pic": "", "vod_remarks": ""})
            if title and title != label and not card["vod_name"]:
                card["vod_name"] = title
            card["vod_pic"] = card["vod_pic"] or pic
            card["vod_remarks"] = card["vod_remarks"] or label
        for vid, card in found.items():
            if not card["vod_name"]:
                card["vod_name"] = unquote(card["vod_id"].split("/")[-1]) or vid
            if not card["vod_pic"]:
                card["vod_pic"] = self._cover(vid)
        return list(found.values())

    def _api_cards(self, rows):
        items, seen = [], set()
        for row in rows:
            if not isinstance(row, dict):
                continue
            vid = str(row.get("id", ""))
            if not re.fullmatch(r"[1-9][0-9]{0,14}", vid) or vid in seen:
                continue
            code = _text(row.get("dvd_id") or row.get("dmm_id"))
            slug = _text(row.get("slug")) or code.lower()
            path = self._video_path("/tw/video/" + vid + "/" + quote(slug, safe="-_."))
            if not path:
                path = "/tw/video/" + vid
            title = _local(row, "title") or code or vid
            if code and code.lower() not in title.lower():
                title = code + " " + title
            pic = self._image(*(row.get(k) for k in (
                "thumbnail_url", "cover_url", "poster", "image", "thumbnail", "cover")))
            cached = self.cards.get(path, {})
            items.append({"vod_id": path, "vod_name": title,
                          "vod_pic": pic or cached.get("vod_pic") or self._cover(vid),
                          "vod_remarks": _duration(row.get("duration")) or code})
            seen.add(vid)
        return items

    def _notice(self, message, tid="home"):
        key = "status" if tid == "home" else "status:" + tid
        self.notices[key] = message
        return {"vod_id": key, "vod_name": "AV01 " + message, "vod_pic": "",
                "vod_remarks": "原站網址在簡介"}

    def _home(self):
        if self.home and time.monotonic() < self.home[0]:
            return self.home[1]
        soup, error = self._request(self.HOME)
        rows = self._html_cards(soup) if soup is not None else []
        if rows:
            self._remember(rows)
        else:
            rows = [self._notice(error or "首頁未提供影片清單")]
        # 暫停中的回呼不能把同一個錯誤重新快取到暫停期限以後。
        now = time.monotonic()
        expiry = now + (45 if not error else 10)
        if error and self.blocked and now < self.blocked[0]:
            expiry = self.blocked[0]
        self.home = (expiry, rows)
        return rows

    def homeContent(self, filter):
        return {"class": [{"type_id": k, "type_name": name} for k, name in self.GROUPS],
                "list": self._home()}

    def homeVideoContent(self):
        return {"list": self._home()}

    def _listing(self, tid, pg, key=""):
        page = max(1, _number(pg))
        empty = {"page": page, "pagecount": page, "limit": self.LIMIT, "total": 0, "list": []}
        if tid == "home" and page == 1:
            items = self._home()
            return dict(empty, list=items, limit=len(items), total=len(items))
        if tid == "search" and key:
            data, error = self._request(self.API + "search", {"lang": "tw"},
                                        {"query": key, "pagination": {"page": page, "limit": self.LIMIT}})
        elif tid in ("latest", "hottest"):
            data, error = self._request(self.API + "types/" + tid, {"page": page, "limit": self.LIMIT})
        else:
            return empty
        if error:
            if page == 1 and tid != "search":
                empty["list"] = [self._notice(error, tid)]
            return empty
        items = self._api_cards(data["videos"])
        self._remember(items)
        pagination = data.get("pagination")
        meta = pagination if isinstance(pagination, dict) else {}
        count = _number(meta.get("total"))
        limit = _number(meta.get("limit")) or self.LIMIT
        pages = _number(meta.get("totalPages") or meta.get("total_pages"))
        if not pages and count:
            pages = (count + limit - 1) // limit
        if not pages:
            pages = page + int(len(data["videos"]) >= limit)
        return dict(empty, list=items, total=count, limit=limit, pagecount=max(page, pages) if items else page)

    def categoryContent(self, tid, pg, filter, extend):
        return self._listing(tid, pg)

    def searchContent(self, key, quick, pg="1", extend=None):
        return self._listing("search", pg, _text(key))

    def detailContent(self, ids):
        value = ids if isinstance(ids, str) else (ids[0] if ids else "")
        if value in ("status", "status:hottest", "status:latest"):
            message = self.notices.get(value, "請從分類重新載入")
            return {"list": [{"vod_id": value, "vod_name": self.getName() + " " + message,
                              "vod_remarks": "長按簡介複製網址", "vod_content": self.HOME,
                              "vod_play_from": "", "vod_play_url": ""}]}
        path = self._video_path(value)
        if not path:
            return {"list": []}
        self.last_detail = None
        page = self.SITE + path
        card = self.cards.get(path, {})
        info = {"vod_id": path, "vod_name": card.get("vod_name") or unquote(path.split("/")[-1]),
                "vod_pic": card.get("vod_pic", ""), "vod_remarks": card.get("vod_remarks", ""),
                "vod_content": page, "vod_play_from": "", "vod_play_url": ""}
        soup, error = self._request(page)
        if error:
            info["vod_remarks"] = error
            return {"list": [info]}

        def meta(name):
            field = soup.select_one('meta[property="' + name + '"]')
            return _text(field.get("content")) if field else ""

        heading = soup.select_one("h1")
        info["vod_name"] = meta("og:title") or (heading.get_text(" ", strip=True) if heading else "") or info["vod_name"]
        poster = soup.select_one("video[poster]")
        info["vod_pic"] = self._image(meta("og:image"), poster.get("poster") if poster else "", info["vod_pic"])
        if soup.select_one('video, #player, .video-player, iframe[src*="/embed/"]') or meta("og:type").startswith("video"):
            info.update(vod_play_from="AV01", vod_play_url="原站播放$" + path)
            self.last_detail = (path, time.monotonic())
        else:
            info["vod_remarks"] = "未找到播放器，原站網址在簡介"
        return {"list": [info]}

    def playerContent(self, flag, id, vipFlags):
        # 交給 OK影視處理公開播放頁。僅接受本站影片，不將原站連結交給外部解析服務。
        path = self._video_path(id)
        if not path or (self.blocked and time.monotonic() < self.blocked[0]):
            return {"parse": 0, "url": ""}
        # 歷史紀錄可能直接進入播放，重新確認同一頁面仍提供播放器。
        previous = self.last_detail
        if not previous or previous[0] != path or time.monotonic() - previous[1] >= 60:
            details = self.detailContent([path])["list"]
            if not details or not details[0].get("vod_play_url"):
                return {"parse": 0, "url": ""}
        return {"parse": 1, "jx": 0, "playUrl": "", "url": self.SITE + path}
