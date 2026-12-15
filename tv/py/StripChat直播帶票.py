# -*- coding: utf-8 -*-
"""StripChat 公開直播。僅顯示站方標記為公開且未開啟售票或團體表演的房間。"""
import time

import requests

try:
    from base.spider import Spider as BaseSpider
except ImportError:
    class BaseSpider:
        pass


class Spider(BaseSpider):
    HOST = "https://zh.stripol.com"
    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:142.0) "
                      "Gecko/20100101 Firefox/142.0",
        "Accept": "application/json, text/plain, */*",
        "Referer": "https://zh.stripol.com/",
    }
    CATEGORIES = (
        ("girls", "女主播"),
        ("couples", "情侶"),
        ("men", "男主播"),
        ("trans", "跨性別"),
    )
    PAGE_SIZE = 60

    def __init__(self):
        super().__init__()
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)
        self._pages = {}

    def init(self, extend="{}"):
        return None

    def getName(self):
        return "StripChat 公開直播"

    def _models(self, tid, pg):
        if tid not in dict(self.CATEGORIES):
            return [], 1
        page = max(1, int(pg or 1))
        key = (tid, page)
        cached = self._pages.get(key)
        if cached and time.monotonic() - cached[0] < 20:
            return cached[1], cached[2]
        offset = (page - 1) * self.PAGE_SIZE
        url = (self.HOST + "/api/front/models?improveTs=false&removeShows=false"
               "&limit=%d&offset=%d&primaryTag=%s&sortBy=viewersRating"
               "&rcmGrp=A&rbCnGr=true&prxCnGr=false&nic=false"
               % (self.PAGE_SIZE, offset, tid))
        try:
            r = self.session.get(url, timeout=(4, 7))
            if r.status_code != 200:
                return [], page
            data = r.json()
        except (requests.RequestException, ValueError):
            return [], page
        if not isinstance(data, dict):
            return [], page
        items = []
        for m in data.get("models") or []:
            if not isinstance(m, dict) or m.get("status") != "public" or m.get("groupShowType"):
                continue
            mid = str(m.get("id", ""))
            if not mid.isdigit():
                continue
            remarks = []
            viewers = m.get("viewersCount")
            if viewers is not None:
                remarks.append("%s人在看" % viewers)
            pic = ""
            ts = m.get("snapshotTimestamp")
            if ts:
                pic = ("https://img.doppiocdn.net/thumbs/%s/%s"
                       % (ts, mid))
            items.append({
                "vod_id": mid,
                "vod_name": m.get("username", ""),
                "vod_pic": pic,
                "vod_remarks": " | ".join(remarks),
            })
        total = data.get("filteredCount") or data.get("totalCount") or 0
        pagecount = (total + self.PAGE_SIZE - 1) // self.PAGE_SIZE if total else 1
        if len(self._pages) >= 8 and key not in self._pages:
            self._pages.pop(next(iter(self._pages)))
        self._pages[key] = (time.monotonic(), items, pagecount)
        return items, pagecount

    def homeContent(self, filter):
        return {
            "list": self.homeVideoContent()["list"],
            "class": [{"type_id": tid, "type_name": name}
                      for tid, name in self.CATEGORIES],
        }

    def homeVideoContent(self):
        items, _ = self._models("girls", 1)
        return {"list": items}

    def categoryContent(self, tid, pg, filter, extend):
        items, pagecount = self._models(tid, pg)
        return {"list": items, "page": int(pg), "pagecount": pagecount,
                "limit": self.PAGE_SIZE, "total": 0}

    def _public_room(self, mid):
        # 只能從有效清單選取房間。從收藏重開時也要重新核對狀態。
        if not mid.isdigit():
            return None
        key = ("girls", 1)
        for page, (_, rooms, _) in reversed(list(self._pages.items())):
            if any(room["vod_id"] == mid for room in rooms):
                key = page
                break
        items, _ = self._models(*key)
        return next((item for item in items if item["vod_id"] == mid), None)

    def detailContent(self, array):
        items = []
        for value in array or []:
            mid = str(value).split("|")[0].strip()
            room = self._public_room(mid)
            if room:
                items.append(dict(room, vod_play_from="StripChat", vod_play_url="直播$" + mid))
        return {"list": items}

    def searchContent(self, key, quick, pg="1"):
        return {"list": []}

    def playerContent(self, flag, id, vipFlags):
        mid = str(id or "").split("|")[0].strip()
        if not self._public_room(mid):
            return {"parse": 0, "url": ""}
        # 使用一般 HLS 完整分段，避免強制使用低延遲的局部分段。
        url = "https://edge-hls.sacfedge.com/hls/%s/master/%s_auto.m3u8" % (mid, mid)
        return {"parse": 0, "playUrl": "", "url": url,
                "header": {"User-Agent": self.HEADERS["User-Agent"], "Referer": self.HOST + "/"}}

    def destroy(self):
        self.session.close()
