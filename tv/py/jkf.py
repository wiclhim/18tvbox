# -*- coding: utf-8 -*-
"""捷克論壇（JKF）JSON API spider for TVBox / OK影視。

站方 https://jkforum.net/ 已改為 Nuxt 3，列表走 JSON API：
  列表：/api/jkf-forum/v1/Article/{boardId}?tab=0&sortingType=1
        &isQueryPin=true&Offset={(pg-1)*40}&Limit=40
  搜尋：/api/jkf-forum/v1/ArticleSearch?keyword={wd}&tab=0
        &sortingType=1&Offset={(pg-1)*40}&Limit=40&boardId=1091
        （不加 boardId 會搜到新聞版等非影片文章；限 1091 亞洲板
        後 32–40/40 筆含影片）
文章的 medias 陣列裡 type=2 是影片，source 是附件 id，播放連結
就是 https://jkforum.net/attachment/{source}（302 到 CDN 的
m3u8，實測回 200）；封面同理走 /attachment/{gridImageId}。
沒有可用的單篇文章 API，detailContent 用不到額外請求：列表
與搜尋把 id／標題／封面／影片附件 id 以 base64 JSON 編進
vod_id，detailContent 解開即組出播放清單。
列表只收 videoCount>0 的文章，搜尋只收含 type=2 media 的文章，
確保每筆都可播。
"""
import base64
import json
import re
import time

import requests

try:
    from base.spider import Spider as BaseSpider
except ImportError:
    class BaseSpider:
        pass


class Spider(BaseSpider):
    SITE = "https://jkforum.net"
    API = "https://jkforum.net/api/jkf-forum/v1"
    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36",
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.8",
        "Referer": "https://jkforum.net/",
    }
    # 分類 boardId → 顯示用繁體名。原設定檔另有 1087 歐美、1400 動漫，
    # 但實測這兩板第 1 頁 40 篇 videoCount 皆為 0，medias 只有
    # type=1 圖片、無站內影片（屬外連貼文），無法以 py 重現播放，
    # 故不列入分類；僅 1091 亞洲板有站內影片。
    CATEGORIES = (
        ("1091", "亞洲"),
    )
    PAGE_SIZE = 40
    # 搜尋限定在 1091 亞洲板，否則會混入新聞版等非影片文章。
    SEARCH_BOARD = "1091"

    def __init__(self):
        super().__init__()
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)

    def init(self, extend="{}"):
        return None

    def getName(self):
        return "捷克論壇"

    def homeContent(self, filter):
        classes = [{"type_id": cid, "type_name": name}
                   for cid, name in self.CATEGORIES]
        return {"class": classes,
                "list": self._board_page("1091", 1),
                "parse": 0, "jx": 0}

    def homeVideoContent(self):
        return {"list": self._board_page("1091", 1),
                "parse": 0, "jx": 0}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page(pg)
        tid = str(tid or "1091").strip()
        if tid != "1091":
            tid = "1091"
        items = self._board_page(tid, page)
        return {"page": page, "pagecount": 9999, "limit": self.PAGE_SIZE,
                "total": 0, "list": items, "parse": 0, "jx": 0}

    def searchContent(self, key, quick, pg="1"):
        page = self._page(pg)
        offset = (page - 1) * self.PAGE_SIZE
        url = ("%s/ArticleSearch?keyword=%s&tab=0&sortingType=1"
               "&Offset=%d&Limit=%d&boardId=%s" % (
                   self.API, requests.utils.quote(str(key or "")),
                   offset, self.PAGE_SIZE, self.SEARCH_BOARD))
        data = self._fetch_json(url)
        articles = []
        total = 0
        if data:
            content = data.get("content") or {}
            articles = content.get("articles") or []
            paging = data.get("paging") or {}
            total = paging.get("count") or 0
        items = [self._article_item(a) for a in articles]
        items = [it for it in items if it]
        return {"page": page,
                "pagecount": max(1, (total + self.PAGE_SIZE - 1)
                                 // self.PAGE_SIZE) if total else 9999,
                "limit": self.PAGE_SIZE, "total": total,
                "list": items, "parse": 0, "jx": 0}

    def detailContent(self, ids):
        if not ids:
            return {"list": [], "parse": 0, "jx": 0}
        info = self._decode_id(str(ids[0]).strip())
        if not info or not info.get("videos"):
            return {"list": [], "parse": 0, "jx": 0}
        parts = []
        for i, src in enumerate(info["videos"]):
            parts.append("第%d集$%s/attachment/%s"
                         % (i + 1, self.SITE, src))
        return {"list": [{
            "vod_id": str(ids[0]),
            "vod_name": info.get("title", ""),
            "vod_pic": info.get("pic", ""),
            "vod_content": info.get("title", ""),
            "vod_remarks": "",
            "vod_play_from": "捷克論壇",
            "vod_play_url": "#".join(parts),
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
        return u.endswith(".m3u8") or ".m3u8?" in u or u.endswith(".mp4")

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.session.close()

    def _board_page(self, board_id, page):
        offset = (page - 1) * self.PAGE_SIZE
        url = ("%s/Article/%s?tab=0&sortingType=1&isQueryPin=true"
               "&Offset=%d&Limit=%d" % (
                   self.API, board_id, offset, self.PAGE_SIZE))
        data = self._fetch_json(url)
        if not data:
            return []
        content = data.get("content") or {}
        articles = content.get("articles") or []
        items = [self._article_item(a) for a in articles]
        return [it for it in items if it]

    def _article_item(self, art):
        # 列表 API 有 videoCount；搜尋 API 沒有，改看 medias 有無 type=2。
        videos = [str(m.get("source")) for m in (art.get("medias") or [])
                  if m.get("type") == 2 and m.get("source")]
        if "videoCount" in art:
            if not art.get("videoCount"):
                return None
        elif not videos:
            return None
        if not videos:
            return None
        title = (art.get("title") or "").strip()
        if not title:
            return None
        pic = ""
        grid = art.get("gridImageId")
        if grid:
            pic = "%s/attachment/%s" % (self.SITE, grid)
        vid = self._encode_id({
            "id": art.get("id"),
            "title": title,
            "pic": pic,
            "videos": videos,
        })
        return {
            "vod_id": vid,
            "vod_name": title,
            "vod_pic": pic,
            "vod_remarks": art.get("categoryName") or "",
        }

    def _encode_id(self, info):
        raw = json.dumps(info, ensure_ascii=False).encode("utf-8")
        return base64.urlsafe_b64encode(raw).decode("ascii")

    def _decode_id(self, vid):
        try:
            raw = base64.urlsafe_b64decode(vid.encode("ascii"))
            return json.loads(raw.decode("utf-8"))
        except Exception:
            return None

    def _fetch_json(self, url):
        for attempt in range(3):
            try:
                resp = self.session.get(url, timeout=20)
            except requests.RequestException:
                time.sleep(1 + attempt)
                continue
            if resp.status_code != 200:
                time.sleep(1 + attempt)
                continue
            try:
                return resp.json()
            except ValueError:
                time.sleep(1 + attempt)
                continue
        return None

    def _page(self, pg):
        try:
            return max(1, int(pg))
        except (TypeError, ValueError):
            return 1
