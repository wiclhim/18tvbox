"""兩個直播目錄使用相同的清單格式，各自保留原站來源。"""
import re
from urllib.parse import urljoin, urlsplit

import requests
from base.spider import Spider as BaseSpider


class Spider(BaseSpider):
    SOURCES = {
        "hclyz": ("直播大全", "http://api.hclyz.com:81/mf/"),
        "maiyoux": ("ebay直播", "http://api.maiyoux.com:81/mf/"),
    }

    def init(self, extend=""):
        self.name, self.base = self.SOURCES.get(extend, self.SOURCES["hclyz"])

    def getName(self):
        return self.name

    def _read(self, path, field):
        try:
            url = urljoin(self.base, path)
            if not url.startswith(self.base):
                return []
            response = requests.get(url, timeout=12)
            response.raise_for_status()
            data = response.json()
            rows = data.get(field) if isinstance(data, dict) else None
            return [r for r in rows if isinstance(r, dict)] if isinstance(rows, list) else []
        except (ValueError, requests.RequestException):
            return []

    def homeContent(self, filter):
        return {"class": [{"type_id": "all", "type_name": "全部"}],
                "list": self.homeVideoContent()["list"]}

    def homeVideoContent(self):
        items = []
        for row in self._read("json.txt", "pingtai"):
            path = str(row.get("address") or "").lstrip("/")
            count = str(row.get("Number") or "0")
            if not re.fullmatch(r"[\w.-]+\.txt", path) or not row.get("title"):
                continue
            items.append({"vod_id": path, "vod_name": str(row["title"]),
                          "vod_pic": row.get("xinimg") or "", "vod_remarks": count})
        items.sort(key=lambda x: int(x["vod_remarks"]) if x["vod_remarks"].isdecimal() else 0,
                   reverse=True)
        return {"list": items}

    def categoryContent(self, tid, pg, filter, extend):
        items = self.homeVideoContent()["list"] if int(pg or 1) == 1 else []
        return {"list": items, "page": int(pg or 1), "pagecount": 1,
                "limit": len(items), "total": len(items)}

    def detailContent(self, ids):
        if not ids or not re.fullmatch(r"[\w.-]+\.txt", str(ids[0])):
            return {"list": []}
        streams = []
        for row in self._read(str(ids[0]), "zhubo"):
            url = str(row.get("address") or "").strip()
            if not url.startswith(("https://", "http://")):
                continue
            label = str(row.get("title") or len(streams) + 1).replace("#", "＃").replace("$", "＄")
            streams.append(label + "$" + url.split("#", 1)[0])
        if not streams:
            return {"list": []}
        return {"list": [{"vod_id": ids[0], "vod_name": self.name, "vod_play_from": self.name,
                          "vod_play_url": "#".join(streams)}]}

    def playerContent(self, flag, id, vipFlags):
        return {"parse": 0, "playUrl": "", "url": id}

    def isVideoFormat(self, url):
        return urlsplit(url).path.lower().endswith((".flv", ".m3u8", ".mp4"))

    def manualVideoCheck(self):
        return False

    def searchContent(self, key, quick, pg="1"):
        return {"list": []}

    def destroy(self):
        pass
