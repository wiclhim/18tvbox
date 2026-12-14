# -*- coding: utf-8 -*-
import requests
from urllib.parse import quote
from base.spider import Spider
class Spider(Spider):
    def getName(self): return "Chaturbate 直播"
    def init(self, extend=""):
        self.base, self.headers = "https://chaturbate.com", {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
        return self
    def homeContent(self, filter):
        return {"class": [{"type_id": "f", "type_name": "女性"}, {"type_id": "m", "type_name": "男性"}, {"type_id": "c", "type_name": "情侶"}]}
    def categoryContent(self, tid, pg, filter, extend):
        pg = max(1, int(pg or 1))
        gender = {"f": "f", "m": "m", "c": "c"}.get(tid, "")
        url = f"{self.base}/api/ts/roomlist/room-list/?enable_recommendations=false&genders={gender}&limit=90&offset={(pg-1)*90}"
        data = self.fetch(url, headers=self.headers).json()
        total = data.get("total_count", 0)
        videos = [
            {"vod_id": r["username"], "vod_pic": r.get("img", ""), "vod_remarks": "",
             "vod_name": f'{r["username"]}{" (" + str(r["display_age"]) + ")" if r.get("display_age") else ""}'}
            for r in data.get("rooms", [])
        ]
        return {"list": videos, "page": pg, "pagecount": (total + 89) // 90, "limit": 90, "total": total}
    def detailContent(self, ids):
        room_slug = ids[0]
        return {"list": [{"vod_id": room_slug, "vod_name": f"Chaturbate - {room_slug}", "vod_pic": "", 
                "vod_play_from": "Chaturbate", "vod_play_url": f"直播源${room_slug}"}]}
    def playerContent(self, flag, id, vipFlags):
        room = f"{self.base}/{quote(id, safe='')}/"
        headers = {**self.headers, "Origin": self.base, "Referer": room}
        try:
            res = requests.post(self.base + "/get_edge_hls_url_ajax/",
                                data={"room_slug": id},
                                headers={**headers, "X-Requested-With": "XMLHttpRequest"}, timeout=10)
            res.raise_for_status()
            url = res.json().get("url")
            if url and url.startswith(("https://", "http://")):
                return {"parse": 0, "playUrl": "", "url": url, "header": headers}
        except (requests.RequestException, ValueError):
            pass
        return {"parse": 1, "playUrl": "", "url": room, "header": self.headers}

    def searchContent(self, key, quick, pg="1"):
        pg = max(1, int(pg or 1))
        url_api = f"{self.base}/api/ts/roomlist/room-list/?enable_recommendations=false&limit=90&offset={(pg-1)*90}&query={quote(key, safe='')}"
        data = self.fetch(url_api, headers=self.headers).json()
        videos = [
            {"vod_id": r["username"], "vod_pic": r.get("img", ""), "vod_remarks": "",
             "vod_name": f'{r["username"]}{" (" + str(r["display_age"]) + ")" if r.get("display_age") else ""}'}
            for r in data.get("rooms", [])
        ]
        return {"list": videos}

    def isVideoFormat(self, url): return ".m3u8" in url
    def manualVideoCheck(self): return True