# -*- coding: utf-8 -*-
"""hubff HTML spider for TVBox / OK影視。

站方 https://hubff.com/ 是影片索引站。首頁／標籤頁的影片在
div.list_box 下的 <ul> 裡：連結是 view.php?cid=&vid={b64id}，
標題在 <a title>／<li class="title">，封面在 <img> 的 img=
屬性（lazy load，src 只是 loading.gif）。詳情頁 view.php 內嵌
iframe https://hubff.com/embed/embed.php?vid={id}，內含
Aliplayer source（.m3u8，實測回 200）。

分類用標籤頁：最新／熱門走 update.php?tags=latest|hot，
其餘走 tag.php?tags={標籤}；搜尋同 tag.php?tags={wd}。
"""
import re
import time

import requests

try:
    from base.spider import Spider as BaseSpider
except ImportError:
    class BaseSpider:
        pass


class Spider(BaseSpider):
    SITE = "https://hubff.com"
    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.8",
        "Referer": "https://hubff.com/",
    }
    # 分類 id → 顯示用繁體名；latest／hot 走 update.php，其餘走 tag.php
    CATEGORIES = (
        ("latest", "最新"),
        ("hot", "熱門"),
        ("國產", "國產"),
        ("日本", "日本"),
        ("歐美", "歐美"),
        ("韓國", "韓國"),
        ("無碼", "無碼"),
        ("中文", "中文字幕"),
        ("美乳", "美乳"),
        ("巨乳", "巨乳"),
        ("少女", "少女"),
        ("本土", "本土"),
        ("野外露出", "野外露出"),
        ("Onlyfans", "Onlyfans"),
    )

    def __init__(self):
        super().__init__()
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)

    def init(self, extend="{}"):
        return None

    def getName(self):
        return "hubff"

    def homeContent(self, filter):
        classes = [{"type_id": cid, "type_name": name}
                   for cid, name in self.CATEGORIES]
        return {"class": classes,
                "list": self._list_page(self.SITE + "/"),
                "parse": 0, "jx": 0}

    def homeVideoContent(self):
        return {"list": self._list_page(self.SITE + "/"),
                "parse": 0, "jx": 0}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page(pg)
        tid = str(tid or "latest").strip()
        if tid in ("latest", "hot"):
            url = "%s/update.php?tags=%s&page=%d" % (self.SITE, tid, page)
        else:
            url = "%s/tag.php?tags=%s&page=%d" % (
                self.SITE, requests.utils.quote(tid), page)
        html = self._fetch(url)
        items = self._parse_list(html) if html else []
        return {"page": page, "pagecount": 9999, "limit": 0, "total": 0,
                "list": items, "parse": 0, "jx": 0}

    def searchContent(self, key, quick, pg="1"):
        page = self._page(pg)
        url = "%s/tag.php?tags=%s&page=%d" % (
            self.SITE, requests.utils.quote(str(key or "")), page)
        html = self._fetch(url)
        items = self._parse_list(html) if html else []
        return {"page": page, "pagecount": 9999, "limit": 0, "total": 0,
                "list": items, "parse": 0, "jx": 0}

    def detailContent(self, ids):
        if not ids:
            return {"list": [], "parse": 0, "jx": 0}
        url = self._abs_url(str(ids[0]).strip())
        html = self._fetch(url)
        if not html:
            return {"list": [], "parse": 0, "jx": 0}
        title = ""
        m = re.search(r"<title>([^<]+)</title>", html)
        if m:
            title = m.group(1).strip()
        # 詳情頁內嵌 embed iframe，m3u8 在 embed 頁的 Aliplayer source 裡。
        play_url = ""
        em = re.search(r'<iframe[^>]*src="([^"]*embed\.php[^"]*)"', html)
        if em:
            embed_url = self._abs_url(em.group(1).replace("&amp;", "&"))
            embed = self._fetch(embed_url)
            if embed:
                sm = re.search(r'source:\s*"([^"]+\.m3u8[^"]*)"', embed)
                if sm:
                    play_url = sm.group(1).replace("&amp;", "&")
                elif embed_url.startswith(self.SITE + "/embed/"):
                    play_url = embed_url
        if not play_url:
            return {"list": [], "parse": 0, "jx": 0}
        return {"list": [{
            "vod_id": str(ids[0]),
            "vod_name": title,
            "vod_pic": "",
            "vod_content": title,
            "vod_remarks": "",
            "vod_play_from": "hubff",
            "vod_play_url": "播放$" + play_url,
        }], "parse": 0, "jx": 0}

    def playerContent(self, flag, id, vipFlags):
        url = str(id or "")
        if not url:
            return {"parse": 0, "playUrl": "", "url": ""}
        return {"parse": 1 if url.startswith(self.SITE + "/embed/") else 0, "playUrl": "", "url": url,
                "header": {"User-Agent": self.HEADERS["User-Agent"],
                           "Referer": self.SITE + "/"}}

    def isVideoFormat(self, url):
        u = str(url or "").lower()
        return u.endswith(".m3u8") or ".m3u8?" in u or u.endswith(".mp4")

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
        # 以 <ul> 切塊；只有含 view.php 連結的才是影片（開頭幾則是廣告外連）。
        for chunk in re.split(r"<ul>", html)[1:]:
            m = re.search(
                r'<a\s+href="([^"]*view\.php\?[^"]*)"[^>]*title="([^"]*)"',
                chunk)
            if not m:
                m = re.search(r'<a\s+href="([^"]*view\.php\?[^"]*)"', chunk)
                if not m:
                    continue
                href = m.group(1)
                tm = re.search(r'<li class="title">([^<]+)</li>', chunk)
                title = tm.group(1).strip() if tm else ""
            else:
                href, title = m.group(1), m.group(2).strip()
            if not title:
                tm = re.search(r'<li class="title">([^<]+)</li>', chunk)
                title = tm.group(1).strip() if tm else ""
            pic = ""
            im = re.search(r'<img[^>]*\simg="([^"]+)"', chunk)
            if im:
                pic = im.group(1)
            if pic.startswith("images/"):
                pic = ""
            if not pic:
                im = re.search(r'<img[^>]*\ssrc="([^"]+)"', chunk)
                if im and "loading.gif" not in im.group(1):
                    pic = im.group(1)
            if pic and pic.startswith("/"):
                pic = self.SITE + pic
            remarks = ""
            vm = re.search(r'<span class="view">.*?([\d,]+)', chunk, re.S)
            if vm:
                remarks = vm.group(1).strip()
            items.append({
                "vod_id": href,
                "vod_name": title,
                "vod_pic": pic,
                "vod_remarks": remarks,
            })
        return items

    def _page(self, pg):
        try:
            return max(1, int(pg))
        except (TypeError, ValueError):
            return 1

    def _abs_url(self, path):
        if path.startswith("http"):
            return path
        return self.SITE + (path if path.startswith("/") else "/" + path)
