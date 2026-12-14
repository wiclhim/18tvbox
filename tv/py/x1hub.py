"""X1HUB 清單與站方播放頁。"""
import re
from urllib.parse import quote, urljoin, urlsplit

import requests
from bs4 import BeautifulSoup
from base.spider import Spider as BaseSpider


class Spider(BaseSpider):
    HOST = "https://www.x1hub.com"
    CATEGORIES = {"latest-updates": "最新", "top-rated": "評分", "most-popular": "瀏覽最多",
                  "albums": "專輯", "categories": "類別", "models": "演員"}

    def init(self, extend=""):
        self.session = requests.Session()
        self.headers = {"User-Agent": "Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 Chrome/124 Mobile Safari/537.36",
                        "Referer": self.HOST + "/"}
        self.session.headers.update(self.headers)

    def getName(self):
        return "X1HUB"

    def _get(self, path):
        try:
            res = self.session.get(self.HOST + path, timeout=12)
            res.raise_for_status()
            return BeautifulSoup(res.content, "html.parser")
        except requests.RequestException:
            return None

    def _cards(self, path, kind="videos"):
        soup = self._get(path)
        if not soup:
            return []
        items, seen = [], set()
        for card in soup.select(".list-" + kind + " .item"):
            link = card if card.name == "a" else card.select_one("a[href]")
            title, image = card.select_one(".title"), card.select_one("img")
            if not link or not title:
                continue
            url = urlsplit(urljoin(self.HOST, link.get("href", "")))
            if url.netloc != urlsplit(self.HOST).netloc or not url.path.startswith("/" + kind + "/"):
                continue
            if url.path in seen:
                continue
            seen.add(url.path)
            pic = (image.get("data-webp") or image.get("data-original") or image.get("src")) if image else ""
            duration = card.select_one(".duration")
            items.append({"vod_id": url.path, "vod_name": title.get_text(strip=True),
                          "vod_pic": urljoin(self.HOST, pic) if pic else "",
                          "vod_tag": "folder" if kind in ("categories", "models") else "",
                          "vod_remarks": duration.get_text(strip=True) if duration else ""})
        return items

    def homeContent(self, filter):
        return {"class": [{"type_id": k, "type_name": v} for k, v in self.CATEGORIES.items()],
                "list": self.homeVideoContent()["list"]}

    def homeVideoContent(self):
        return {"list": self._cards("/")}

    def categoryContent(self, tid, pg, filter, extend):
        page = max(1, int(pg or 1))
        if tid in self.CATEGORIES:
            path = "/" + tid + "/"
        elif re.fullmatch(r"/(?:categories|models)/[^/?#]+/?", tid):
            path = tid.rstrip("/") + "/"
        else:
            return {"list": [], "page": page, "pagecount": page}
        kind = tid if tid in ("categories", "models", "albums") else "videos"
        rows = self._cards(path if page == 1 else path + str(page) + "/", kind)
        return {"list": rows, "page": page, "pagecount": page + int(bool(rows))}

    def searchContent(self, key, quick, pg="1"):
        page = max(1, int(pg or 1))
        path = "/search/" + quote(key, safe="") + "/?from_videos=" + str(page)
        return {"list": self._cards(path) if key else [], "page": page}

    def detailContent(self, ids):
        if not ids or not re.fullmatch(r"/(?:videos|albums)/[^?#]+", ids[0]):
            return {"list": []}
        page = self._get(ids[0])
        if not page:
            return {"list": []}
        title = page.select_one('meta[property="og:title"]')
        pic = page.select_one('meta[property="og:image"]')
        # 站方的播放器參數不是檔案網址，保留原始播放頁。
        return {"list": [{"vod_id": ids[0], "vod_name": title.get("content", "") if title else self.getName(),
                          "vod_pic": pic.get("content", "") if pic else "",
                          "vod_play_from": self.getName(), "vod_play_url": "開啟原頁$" + self.HOST + ids[0]}]}

    def playerContent(self, flag, id, vipFlags):
        return {"parse": 1, "url": id, "header": self.headers}

    def isVideoFormat(self, url):
        return urlsplit(url).path.lower().endswith((".mp4", ".m3u8"))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.session.close()
