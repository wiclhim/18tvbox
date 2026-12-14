# -*- coding: utf-8 -*-
"""17吃瓜 HTML spider for TVBox / OK影視。

站方 https://drfsa.iys4dda.icu/ （Typecho Mirages 模板），列表為
伺服器直出 HTML：首頁／分類／搜尋頁的文章在 .row 下的
article 裡（標題 h2、連結 a href /archives/{id}/、封面
data-original）。首頁混有廣告文章（福利推薦、站長擔保、
滿冠體育等），以標題關鍵字與連結格式過濾。

詳情頁有影片時，內嵌 .dplayer，其 data-config JSON 的
video.url 就是 m3u8，實測 GET 200；純文字文章沒有播放器，
detailContent 誠實回空。

分類網址：{站}{分類路徑}{頁}/（首頁為 /page/{頁}/）；
搜尋：/search/{關鍵字}/。
注意：分類路徑裡的中文是站方網址原樣（簡體），不可轉繁體。
"""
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
    SITE = "https://drfsa.iys4dda.icu"
    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.8",
        "Referer": "https://drfsa.iys4dda.icu/",
    }
    # 分類路徑（站方網址原樣）→ 顯示用繁體名
    CATEGORIES = (
        ("/page/", "首頁"),
        ("/category/今日大瓜/", "今日大瓜"),
        ("/category/热搜大瓜/", "熱搜大瓜"),
        ("/category/必吃大瓜/", "必吃大瓜"),
        ("/category/17AV爽片/", "17AV爽片"),
        ("/category/乱伦群P/", "亂倫群P"),
        ("/category/明星模特/", "明星模特"),
        ("/category/自拍偷拍/", "自拍偷拍"),
        ("/category/人妻少妇/", "人妻少婦"),
        ("/category/学生校园/", "學生校園"),
        ("/category/网红美女/", "網紅美女"),
        ("/category/强奸特刊/", "強姦特刊"),
        ("/category/重口怪癖/", "重口怪癖"),
        ("/category/日韩海外/", "日韓海外"),
    )
    # 廣告文章標題關鍵字，出現即跳過（站內標題是簡體，關鍵字用簡體比對）。
    AD_WORDS = ("福利推荐", "推荐福利", "站长推荐", "站长担保",
                "AI一鍵脫衣", "满冠体育", "约炮", "春药", "威尼斯",
                "开云", "新葡京", "澳门", "24小时在线匹配", "同城约炮",
                "春药商城", "注册即送", "全国约炮", "正宗莞式",
                "少女直播破处", "游点涩")

    def __init__(self):
        super().__init__()
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)

    def init(self, extend="{}"):
        return None

    def getName(self):
        return "17吃瓜"

    def homeContent(self, filter):
        classes = [{"type_id": cid, "type_name": name}
                   for cid, name in self.CATEGORIES]
        return {"class": classes,
                "list": self._list_page(self.SITE + "/page/1/"),
                "parse": 0, "jx": 0}

    def homeVideoContent(self):
        return {"list": self._list_page(self.SITE + "/page/1/"),
                "parse": 0, "jx": 0}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page(pg)
        tid = str(tid or "/page/").strip()
        if tid not in [c[0] for c in self.CATEGORIES]:
            tid = "/page/"
        url = "%s%s%d/" % (self.SITE, tid, page)
        html = self._fetch(url)
        items = self._parse_list(html) if html else []
        return {"page": page, "pagecount": 9999 if items else page,
                "limit": 43, "total": 0,
                "list": items, "parse": 0, "jx": 0}

    def searchContent(self, key, quick, pg="1"):
        key = str(key or "").strip()
        if not key:
            return {"page": 1, "pagecount": 1, "limit": 0, "total": 0,
                    "list": [], "parse": 0, "jx": 0}
        from urllib.parse import quote
        html = self._fetch(self.SITE + "/search/" + quote(key) + "/")
        items = self._parse_list(html) if html else []
        return {"page": 1, "pagecount": 1, "limit": len(items), "total": 0,
                "list": items, "parse": 0, "jx": 0}

    def detailContent(self, ids):
        if not ids:
            return {"list": [], "parse": 0, "jx": 0}
        url = self._abs_url(str(ids[0]).strip())
        html = self._fetch(url)
        if not html:
            return {"list": [], "parse": 0, "jx": 0}
        play_url = self._dplayer_url(html)
        if not play_url:
            # 純文字文章沒有播放器，誠實回空。
            return {"list": [], "parse": 0, "jx": 0}
        title = self._title(html)
        pic = ""
        pm = re.search(r'<meta property="og:image" content="([^"]+)"', html)
        if pm:
            pic = pm.group(1)
        intro = ""
        im = re.search(r'class="post-content"[^>]*>(.*?)</div>', html, re.S)
        if im:
            text = re.sub(r'<[^>]+>', ' ', im.group(1))
            intro = re.sub(r'\s+', ' ', text).strip()[:200]
        return {"list": [{
            "vod_id": str(ids[0]),
            "vod_name": title,
            "vod_pic": pic,
            "vod_content": intro or title,
            "vod_remarks": "",
            "vod_play_from": "17吃瓜",
            "vod_play_url": "播放$" + play_url,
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
        return u.endswith(".m3u8") or ".m3u8?" in u

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.session.close()

    def _list_page(self, url):
        html = self._fetch(url)
        return self._parse_list(html) if html else []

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

    def _parse_list(self, html):
        items = []
        if not html:
            return items
        chunks = re.split(r'<article\b', html)
        for chunk in chunks[1:]:
            m = re.search(r'<a\s+[^>]*href="([^"]*?/archives/\d+/)"', chunk)
            if not m:
                continue
            href = m.group(1)
            title = ""
            hm = re.search(r'<h2[^>]*>(.*?)</h2>', chunk, re.S)
            if hm:
                title = re.sub(r'<[^>]+>', '', hm.group(1)).strip()
            if not title:
                continue
            if any(w in title for w in self.AD_WORDS):
                continue
            pic = ""
            im = re.search(r'loadBannerDirect\s*\(\s*["\x27]([^"\x27]+)', chunk.replace('\\/', '/'))
            if not im:
                im = re.search(r"data-original=\"([^\"]+)\"", chunk)
            if not im:
                im = re.search(r'<img[^>]*(?:data-src|src)="([^"]+)"', chunk)
            if im:
                pic = self._abs_url(im.group(1))
            items.append({
                "vod_id": href,
                "vod_name": title,
                "vod_pic": pic,
                "vod_remarks": "",
            })
        return items

    @staticmethod
    def _dplayer_url(html):
        m = re.search(r'<div class="dplayer"\s+data-config=\'([^\']+)\'',
                      html or "")
        if m:
            try:
                cfg = json.loads(m.group(1))
                url = ((cfg.get("video") or {}).get("url") or "").strip()
                if url:
                    return url.replace("\\/", "/")
            except (ValueError, AttributeError):
                pass
        m = re.search(r'"url"\s*:\s*"((?:https?:)?\\?/\\?/[^"]+\.m3u8[^"]*)"',
                      html or "")
        if m:
            return m.group(1).replace("\\/", "/")
        return ""

    @staticmethod
    def _title(html):
        m = re.search(r'<title>([^<]+)</title>', html or "")
        if not m:
            return ""
        title = m.group(1).strip()
        # 標題形如「文章標題 - 17吃瓜網在線-...」，只取破折號前。
        return title.split(" - ")[0].strip()

    @staticmethod
    def _page(value):
        try:
            return max(1, int(value))
        except (TypeError, ValueError):
            return 1

    def _abs_url(self, path):
        if path.startswith("http"):
            return path
        return self.SITE + (path if path.startswith("/") else "/" + path)
