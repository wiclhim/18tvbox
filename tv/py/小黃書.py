# -*- coding: utf-8 -*-
"""小黃書（tw.xchina01.com）for TVBox / OK影視。

主站 xchina.co 在 VM 上被 Cloudflare 擋住，改用台灣鏡像
tw.xchina01.com（200 且無 Cloudflare 挑戰）。
新版型：列表卡片 div.grid.grid-cols-2 > a.group.block，
連結 /video/{id}、系列頁 /video-series/{id}；
詳情頁 #video-player 的 data-src 為 /hls/{id}/master.m3u8，
m3u8 實測 GET 200（720p，不需 Referer）。
分類名稱與系列 ID 照設定檔原樣（繁體顯示名）。
"""
import re
import urllib.parse

import requests

try:
    from base.spider import Spider as BaseSpider
except ImportError:
    class BaseSpider:
        pass


class Spider(BaseSpider):
    SITE = "https://tw.xchina01.com"
    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.8",
        "Referer": "https://tw.xchina01.com/",
    }
    # 分類顯示名（繁體）→ 路徑
    CATEGORIES = (
        ("video-category/cn", "中文AV"),
        ("video-category/jav", "日本AV"),
        ("video-series/62", "模特私拍"),
        ("video-series/27", "業餘拍攝"),
        ("video-category/other", "其他影片"),
        ("video-category/movie", "情色電影"),
    )
    # 各分類下的子系列（顯示名繁體，值為站方路徑原樣）
    SUB_SERIES = {
        "video-category/cn": (
            ("video-series/21", "麻豆傳媒"), ("video-series/20", "糖心Vlog"),
            ("video-series/70", "蜜桃傳媒"), ("video-series/133", "星空傳媒"),
            ("video-series/8", "香蕉視頻"), ("video-series/120", "天美傳媒"),
            ("video-series/33", "果凍傳媒"), ("video-series/42", "精東影業"),
            ("video-series/62", "模特私拍"), ("video-series/55", "PANS"),
            ("video-series/78", "愛豆傳媒"), ("video-series/44", "熱舞"),
            ("video-series/60", "ED Mosaic"), ("video-series/54", "直播"),
            ("video-series/27", "探花"), ("video-series/15", "faphouse"),
            ("video-series/18", "杏吧"), ("video-series/95", "性視界"),
            ("video-series/195", "SA國際傳媒"), ("video-series/77", "門事件"),
            ("video-series/58", "大象傳媒"), ("video-series/122", "扣扣傳媒"),
            ("video-series/208", "素人洩露"), ("video-series/128", "抖陰"),
            ("video-series/139", "蘿莉社"), ("video-series/92", "果哥"),
            ("video-series/132", "91茄子"), ("video-series/30", "AVJiali"),
            ("video-series/171", "烏托邦"), ("video-series/176", "草莓視頻"),
            ("video-series/69", "老虎菜"), ("video-series/218", "葫蘆影業"),
            ("video-series/14", "umate"), ("video-series/38", "JVID"),
            ("video-series/9", "中國X站"), ("video-series/99", "樂播傳媒"),
            ("video-series/46", "公雞俱樂部"), ("video-series/91", "風吟鳥唱"),
            ("video-series/57", "真人短劇"), ("video-series/41", "SWAG"),
            ("video-series/26", "逼哩逼哩"), ("video-series/129", "黑帝斯"),
            ("video-series/177", "相約中國"), ("video-series/61", "華語"),
            ("video-series/229", "YOYO"), ("video-series/165", "起點傳媒"),
            ("video-series/200", "AISS"), ("video-series/197", "其他中文AV"),
            ("video-series/183", "西瓜影視"), ("video-series/1", "渡邊傳媒"),
            ("video-series/71", "國際SA傳媒"), ("video-series/141", "天使映畫"),
            ("video-series/219", "CCAV"), ("video-series/127", "TWAV"),
            ("video-series/121", "STRONG"), ("video-series/116", "汝工作室"),
            ("video-series/149", "獨立創作者"), ("video-series/233", "嗶哩傳媒"),
            ("video-series/222", "烏鴉傳媒"), ("video-series/230", "大像傳媒"),
        ),
        "video-category/jav": (
            ("video-series/4", "有碼"), ("video-series/5", "無碼"),
        ),
        "video-series/62": (
            ("video-series/62", "模特私拍"), ("video-series/55", "PANS"),
            ("video-series/92", "果哥"), ("video-series/177", "相約中國"),
            ("video-series/91", "風吟鳥唱"), ("video-series/44", "熱舞"),
        ),
        "video-series/27": (
            ("video-series/27", "探花"), ("video-series/54", "直播"),
            ("video-series/208", "素人洩露"),
        ),
        "video-category/other": (
            ("video-series/77", "門事件"), ("video-series/118", "歐美"),
            ("video-series/156", "日本"),
        ),
        "video-category/movie": (
            ("video-series/61", "華語"), ("video-series/137", "韓國"),
            ("video-series/118", "歐美"),
        ),
    }
    SORTS = (("", "最新"), ("?sort=read", "觀看最多"),
             ("?sort=comment", "評論最多"), ("?sort=length", "時間最長"))

    def __init__(self):
        super().__init__()
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)

    def _cover(self, url):
        if not url or not url.startswith(('https://', 'http://')):
            return url or ''
        headers = self.HEADERS
        referer = headers.get('Referer') or headers.get('referer', '')
        return url + '#User-Agent$' + headers['User-Agent'] + '#Referer$' + referer

    def init(self, extend="{}"):
        return None

    def getName(self):
        return "小黃書"

    def homeContent(self, filter):
        classes = [{"type_id": tid, "type_name": name}
                   for tid, name in self.CATEGORIES]
        filters = {}
        for tid, _name in self.CATEGORIES:
            series = [{"n": "全部", "v": tid}]
            series += [{"n": label, "v": value}
                       for value, label in self.SUB_SERIES.get(tid, ())]
            sort_values = [{"n": label, "v": value}
                           for value, label in self.SORTS]
            filters[tid] = [{"key": "cateId", "name": "分類", "value": series},
                            {"key": "by", "name": "排序", "value": sort_values}]
        return {"class": classes, "filters": filters,
                "list": self._list(self.SITE + "/videos"),
                "parse": 0, "jx": 0}

    def homeVideoContent(self):
        return {"list": self._list(self.SITE + "/videos"),
                "parse": 0, "jx": 0}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page(pg)
        sort = ""
        cate = str(tid or "").strip()
        if isinstance(extend, dict):
            cate = extend.get("cateId") or cate
            sort = extend.get("by") or ""
        if not cate:
            cate = self.CATEGORIES[0][0]
        url = "%s/%s/%d%s" % (self.SITE, cate.strip("/"), page, sort)
        videos = self._list(url)
        return {"page": page,
                "pagecount": page + 1 if len(videos) >= 23 else page,
                "limit": 23, "total": 999999,
                "list": videos, "parse": 0, "jx": 0}

    def searchContent(self, key, quick, pg="1"):
        key = str(key or "").strip()
        if not key:
            return {"page": 1, "pagecount": 1, "limit": 23, "total": 0,
                    "list": [], "parse": 0, "jx": 0}
        url = self.SITE + "/search?q=" + urllib.parse.quote(key)
        videos = self._list(url)
        return {"page": 1, "pagecount": 1, "limit": 23,
                "total": len(videos), "list": videos,
                "parse": 0, "jx": 0}

    def detailContent(self, ids):
        if not ids:
            return {"list": [], "parse": 0, "jx": 0}
        url = str(ids[0]).strip()
        if not url.startswith("http"):
            url = self.SITE + url if url.startswith("/") else self.SITE + "/" + url
        try:
            resp = self.session.get(url, timeout=15)
        except requests.RequestException:
            return {"list": [], "parse": 0, "jx": 0}
        if resp.status_code != 200:
            return {"list": [], "parse": 0, "jx": 0}
        page = resp.text
        title = self._meta(page, "og:title") or self._h1(page) or ""
        title = re.sub(r"\s*-\s*小黃書.*$", "", title).strip()
        pic = self._meta(page, "og:image")
        desc = self._meta(page, "og:description")
        m3u8 = self._find_m3u8(page)
        play_url = "播放$" + m3u8 if m3u8 else ""
        return {"list": [{
            "vod_id": url,
            "vod_name": title,
            "vod_pic": self._cover(pic),
            "vod_content": desc,
            "vod_play_from": "小黃書",
            "vod_play_url": play_url,
        }], "parse": 0, "jx": 0}

    def playerContent(self, flag, id, vipFlags):
        url = str(id or "").strip()
        if not url:
            return {"parse": 0, "playUrl": "", "url": ""}
        return {"parse": 0, "playUrl": "", "url": url,
                "header": {"User-Agent": self.HEADERS["User-Agent"],
                           "Referer": self.SITE + "/"}}

    def isVideoFormat(self, url):
        return str(url or "").lower().endswith((".m3u8", ".mp4"))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.session.close()

    def _page(self, pg):
        try:
            return max(1, int(pg))
        except (TypeError, ValueError):
            return 1

    def _fetch(self, url):
        try:
            resp = self.session.get(url, timeout=15)
        except requests.RequestException:
            return ""
        if resp.status_code != 200:
            return ""
        return resp.text

    def _list(self, url):
        html = self._fetch(url)
        if not html:
            return []
        try:
            root = self._html(html)
        except Exception:
            return []
        videos = []
        cards = root.xpath(
            "//div[contains(@class,'grid') and contains(@class,'grid-cols-2')]"
            "/a[contains(@class,'group') and contains(@class,'block')]")
        for card in cards:
            href = (card.xpath("./@href") or [""])[0]
            if not href:
                continue
            img = card.xpath(".//img")
            title = ""
            pic = ""
            if img:
                title = (img[0].xpath("./@alt") or [""])[0].strip()
                pic = (img[0].xpath("./@src") or img[0].xpath("./@data-src") or [""])[0]
            remarks = "".join(
                card.xpath(".//*[contains(@class,'cover-pill')]//text()")).strip()
            videos.append({
                "vod_id": self.SITE + href if href.startswith("/") else href,
                "vod_name": title or "小黃書",
                "vod_pic": self._cover(pic),
                "vod_remarks": remarks,
            })
        return videos

    def _find_m3u8(self, page):
        match = re.search(r'data-src="([^"]*\.m3u8[^"]*)"', page or "")
        if not match:
            match = re.search(r'["\'](/hls/[^"\']*\.m3u8[^"\']*)["\']', page or "")
        if not match:
            return ""
        src = match.group(1)
        if src.startswith("http"):
            return src
        return self.SITE + src if src.startswith("/") else self.SITE + "/" + src

    def _meta(self, page, prop):
        for tag in re.findall(r"<meta\b[^>]*>", page or "", re.I | re.S):
            attrs = dict((k.lower(), v) for k, v in
                         re.findall(r'([\w:-]+)\s*=\s*["\'](.*?)["\']', tag, re.S))
            if attrs.get("property") == prop or attrs.get("name") == prop:
                return attrs.get("content", "")
        return ""

    def _h1(self, page):
        match = re.search(r"<h1\b[^>]*>(.*?)</h1>", page or "", re.I | re.S)
        if not match:
            return ""
        return re.sub(r"<[^>]+>", "", match.group(1)).strip()

    def _html(self, content):
        from lxml import etree
        return etree.HTML(content)
