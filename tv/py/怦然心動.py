# -*- coding: utf-8 -*-
# 爬蟲源: 怦然心動 (prshinezenx.blog)
# 站點類型: SPA + 服務端渲染，數據通過 Base64 編碼嵌入 HTML
# 開發者: AI Assistant
# 日期: 2026-07-22

import re
import json
import base64
from urllib.parse import urljoin, quote, urlsplit, parse_qs

from base.spider import Spider as BaseSpider


class Spider(BaseSpider):
    def __init__(self):
        self.host = "https://prshinezenx.blog"
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Referer": self.host + "/",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9"
        }
        # 分類列表（從首頁提取，本地硬編碼保證首頁秒出）
        self.classes = [
            {"type_id": "43", "type_name": "國產精選"},
            {"type_id": "31", "type_name": "束縛玩法"},
            {"type_id": "35", "type_name": "中字專區"},
            {"type_id": "33", "type_name": "女優精選"},
            {"type_id": "53", "type_name": "傳媒拍攝"},
            {"type_id": "29", "type_name": "變性紀實"},
            {"type_id": "21", "type_name": "同志日常"},
            {"type_id": "23", "type_name": "百合情境"},
            {"type_id": "39", "type_name": "歐美精選"},
            {"type_id": "45", "type_name": "虛擬換臉"},
            {"type_id": "47", "type_name": "少女幻想"},
            {"type_id": "49", "type_name": "主播日記"},
            {"type_id": "51", "type_name": "約會實錄"},
            {"type_id": "55", "type_name": "倫理劇場"},
            {"type_id": "57", "type_name": "黑料檔案"},
            {"type_id": "63", "type_name": "自拍實錄"},
        ]
        # 無篩選功能
        self.filters = {}

    def getName(self):
        return "怦然心動"

    def getDependence(self):
        return []

    def init(self, extend=""):
        """初始化，零網絡"""
        pass

    def _fetch(self, url):
        """請求頁面，返回 HTML 文本"""
        try:
            rsp = self.fetch(url, headers=self.headers, timeout=15)
            if rsp and hasattr(rsp, 'text'):
                return rsp.text
            return None
        except Exception:
            return None

    def _extract_vod_data(self, html):
        """從 HTML 中提取 window.__vod_data__ 的 Base64 數據並解碼"""
        if not html:
            return None
        pattern = r"const binaryStr = atob\('([^']+)'\)"
        match = re.search(pattern, html)
        if not match:
            return None
        base64_str = match.group(1)
        try:
            json_str = base64.b64decode(base64_str).decode('utf-8')
            return json.loads(json_str)
        except Exception:
            return None

    def _parse_list(self, items):
        """解析視頻列表項，打包數據到 vod_id 以便詳情頁快速展示"""
        if not items:
            return []
        result = []
        for item in items:
            vod_id = str(item.get("vod_id", ""))
            if not vod_id:
                continue
            vod_name = item.get("vod_name", "未知標題")
            vod_pic = item.get("vod_pic", "")
            if vod_pic and not vod_pic.startswith("http"):
                vod_pic = urljoin(self.host, vod_pic)
            vod_remark = item.get("vod_duration", "")
            type_id = str(item.get("type_id", ""))
            # 打包數據到 vod_id，方便詳情頁快速返回
            packed_id = f"{vod_id}|$|{vod_name}|$|{vod_pic}|$|{vod_remark}|$|{type_id}"
            result.append({
                "vod_id": packed_id,
                "vod_name": vod_name,
                "vod_pic": vod_pic,
                "vod_remarks": vod_remark,
            })
        return result

    def homeContent(self, filter=False):
        """首頁：返回分類列表，零網絡"""
        return {
            "class": self.classes,
            "filters": self.filters if filter else {}
        }

    def getHomeContent(self, filter=False):
        return self.homeContent(filter)

    def homeVideoContent(self):
        """首頁推薦視頻"""
        html = self._fetch(self.host + "/")
        if not html:
            return {"list": []}
        data = self._extract_vod_data(html)
        if not data:
            return {"list": []}
        items = data.get("other_request_data", {}).get("random_list", [])
        if not items:
            items = data.get("request_data", {}).get("list", [])
        return {"list": self._parse_list(items[:20])}

    def categoryContent(self, tid, pg=1, filter=False, extend=None):
        """分類列表頁"""
        page = pg or 1
        url = f"{self.host}/vodlist/type/{tid}/keyword/all/orderby/default/page/{page}.html"
        html = self._fetch(url)
        if not html:
            return {"list": [], "page": page, "pagecount": 1, "limit": 20, "total": 0}

        data = self._extract_vod_data(html)
        if not data:
            return {"list": [], "page": page, "pagecount": 1, "limit": 20, "total": 0}

        items = data.get("request_data", {}).get("list", [])
        total = data.get("request_data", {}).get("total", 0)
        limit = data.get("limit", 20)
        total_pages = (total + limit - 1) // limit if total > 0 else 1

        return {
            "list": self._parse_list(items),
            "page": page,
            "pagecount": total_pages,
            "limit": limit,
            "total": total
        }

    def detailContent(self, ids):
        """視頻詳情 - 從打包的 vod_id 中解析數據，快速返回"""
        if not ids:
            return {"list": []}
        raw = str(ids[0])

        # 解析打包的數據: vod_id|$|vod_name|$|vod_pic|$|vod_remark|$|type_id
        parts = raw.split("|$|")
        if len(parts) >= 5:
            vod_id = parts[0]
            vod_name = parts[1] if len(parts) > 1 else "未知標題"
            vod_pic = parts[2] if len(parts) > 2 else ""
            vod_remark = parts[3] if len(parts) > 3 else ""
            type_id = parts[4] if len(parts) > 4 else ""
        else:
            # 兼容舊格式：直接傳數字ID
            vod_id = raw
            vod_name = ""
            vod_pic = ""
            vod_remark = ""
            type_id = ""

        # 獲取播放地址：請求詳情頁提取 vod_play_url
        if type_id:
            detail_url = f"{self.host}/voddetail/type/{type_id}/id/{vod_id}.html"
        else:
            detail_url = f"{self.host}/voddetail/type/all/id/{vod_id}.html"

        html = self._fetch(detail_url)
        play_page = ""
        if html:
            data = self._extract_vod_data(html)
            if data:
                vod_info = data.get("vod_info", {})
                play_page = vod_info.get("vod_play_url", "")
                if not vod_name:
                    vod_name = vod_info.get("vod_name", "未知標題")
                if not vod_pic:
                    vod_pic = vod_info.get("vod_pic", "")
                if not vod_remark:
                    vod_remark = vod_info.get("vod_duration", "")

        if not play_page:
            return {
                "list": [{
                    "vod_id": vod_id,
                    "vod_name": vod_name or "未知標題",
                    "vod_pic": vod_pic,
                    "vod_remarks": vod_remark,
                    "vod_content": "",
                    "vod_play_from": "播放",
                    "vod_play_url": ""
                }]
            }

        # 構造播放數據：單線路單集
        # 格式參考 tmcrownxlift 成功案例
        return {
            "list": [{
                "vod_id": vod_id,
                "vod_name": vod_name or "未知標題",
                "vod_pic": vod_pic,
                "vod_remarks": vod_remark,
                "vod_content": "",
                "vod_play_from": "播放",
                "vod_play_url": "播放$" + play_page
            }]
        }

    def searchContent(self, key, quick=False, pg="1"):
        """搜索"""
        if not key:
            return {"list": []}
        page = pg or 1
        url = f"{self.host}/vodlist/type/all/keyword/{quote(key)}/orderby/default/page/{page}.html"
        html = self._fetch(url)
        if not html:
            return {"list": []}
        data = self._extract_vod_data(html)
        if not data:
            return {"list": []}
        items = data.get("request_data", {}).get("list", [])
        return {"list": self._parse_list(items)}

    def playerContent(self, flag, vid, vipFlags=None):
        """播放地址解析"""
        if not vid:
            return {"parse": 0, "url": ""}

        # 先解析包裝頁的 url 欄位，避免將整頁誤認為串流。
        parts = urlsplit(vid)
        host = parts.hostname or ""
        if host == "jxmaxa.com" or host.endswith(".jxmaxa.com") or host == "aojiexi.com" or host.endswith(".aojiexi.com"):
            target = parse_qs(parts.query).get("url", [""])[0]
            if target.startswith(("http://", "https://")) and self.isVideoFormat(target):
                return {"parse": 0, "url": target, "header": self.headers}

        if self.isVideoFormat(vid):
            return {"parse": 0, "url": vid, "header": self.headers}

        if vid.startswith("http"):
            html = self._fetch(vid)
            if html:
                match = re.search(r'https?://[^\s"\']+\.m3u8[^\s"\']*', html)
                if match:
                    return {"parse": 0, "url": match.group(0), "header": self.headers}

        return {"parse": 1, "url": vid}

    def isVideoFormat(self, url):
        if not url:
            return False
        return urlsplit(url).path.lower().endswith((".m3u8", ".mp4"))

    def destroy(self):
        pass