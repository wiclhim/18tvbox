# coding: utf-8
import sys
import json
import re
from urllib.parse import quote
from bs4 import BeautifulSoup
from base.spider import Spider

sys.path.append('..')

class Spider(Spider):
    HOST = 'https://bad.news'

    def getName(self):
        return "BAD-Direct"

    def init(self, extend=""):
        pass

    def isVideoFormat(self, url):
        pass

    def manualVideoCheck(self):
        pass

    def action(self, action):
        pass

    # 只保留 User-Agent 請求頭
    def getHeader(self):
        return {
            "User-Agent": "Mozilla/5.0 (Linux; Android 13; Xiaomi 13 Pro) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/133.0.0.0 Mobile Safari/537.36"
        }

    # 1. 分類菜單
    def homeContent(self, filter):
        try:
            result = {}
            classes = [
                {"type_name": "全部", "type_id": "all"},
                {"type_name": "短視頻", "type_id": "/tag/porn"},
                {"type_name": "長視頻", "type_id": "/tag/long-porn"},
                {"type_name": "動漫", "type_id": "/dm"}
            ]
            result['class'] = classes
            result['list'] = self.homeVideoContent()['list']

            if filter:
                result['filters'] = {
                    "/dm": [
                        {
                            "key": "cateId",
                            "name": "分類",
                            "value": [
                                {"n": "動漫", "v": "/dm"},
                                {"n": "3d動漫", "v": "/dm/type/q-3D"},
                                {"n": "同人作品", "v": "/dm/type/q-%E5%90%8C%E4%BA%BA"},
                                {"n": "Cosplay", "v": "/dm/type/q-Cosplay"}
                            ]
                        }
                    ]
                }
            return result
        except Exception:
            return {'class': []}

    # 2. 首頁推薦數據
    def homeVideoContent(self):
        return {'list': self.categoryContent('all', '1', False, {}).get('list', [])}

    def categoryContent(self, tid, pg, filter, extend):
        try:
            extend = extend or {}
            cateId = extend.get("cateId", tid) or ""
            if cateId == "all":
                cateId = ""
            by = extend.get("by", "") or ""
            pg_str = str(pg) if pg else "1"
            
            if pg_str == "1":
                url = f"{self.HOST}{cateId}{by}"
            else:
                url = f"{self.HOST}{cateId}{by}/page-{pg_str}"
            
            rsp = self.fetch(url, headers=self.getHeader())
            if not rsp or not rsp.text:
                return {'list': [], 'page': int(pg_str), 'pagecount': 1, 'limit': 20, 'total': 0}

            return {
                'list': self._parse_list(rsp.text),
                'page': int(pg_str),
                'pagecount': 9999,
                'limit': 20,
                'total': 99999
            }
        except Exception:
            return {'list': [], 'page': 1, 'pagecount': 1, 'limit': 20, 'total': 0}

    # 4. 詳情頁處理
    def detailContent(self, array):
        try:
            if not array or not array[0]:
                return {'list': []}

            raw_id = str(array[0])
            title = "視頻詳情"
            target_url = raw_id

            if "||" in raw_id:
                parts = raw_id.split("||", 1)
                target_url = parts[0]
                title = parts[1]

            if target_url and not target_url.startswith("http"):
                target_url = f"{self.HOST}{target_url}" if target_url.startswith("/") else f"{self.HOST}/{target_url}"

            play_url = target_url
            if "/dm/play/" in target_url or "/play/" in target_url:
                try:
                    rsp = self.fetch(target_url, headers=self.getHeader())
                    if rsp and rsp.text:
                        soup = BeautifulSoup(rsp.text, 'html.parser')
                        video_tag = soup.select_one("video.my-videos, video")
                        if video_tag:
                            m3u8 = video_tag.get("data-source") or video_tag.get("src") or ""
                            if not m3u8:
                                source_tag = video_tag.select_one("source")
                                if source_tag:
                                    m3u8 = source_tag.get("src") or source_tag.get("data-source") or ""
                            if m3u8:
                                play_url = str(m3u8)
                except Exception:
                    pass

            if play_url and not play_url.startswith("http"):
                play_url = f"{self.HOST}{play_url}" if play_url.startswith("/") else f"{self.HOST}/{play_url}"

            vod = {
                "vod_id": raw_id,
                "vod_name": title,
                "vod_pic": "",
                "type_name": "",
                "vod_year": "",
                "vod_area": "",
                "vod_remarks": "",
                "vod_actor": "",
                "vod_director": "",
                "vod_content": "",
                "vod_play_from": "BAD-Direct",
                "vod_play_url": f"正片${play_url}"
            }

            return {'list': [vod]}
        except Exception:
            return {'list': []}

    # 5. 搜索功能
    def searchContent(self, key, quick, *args, **kwargs):
        try:
            pg = "1"
            if args:
                pg = str(args[0])
            elif "pg" in kwargs:
                pg = str(kwargs["pg"])

            encoded_key = quote(str(key))
            url = f"{self.HOST}/search/t-all/q-{encoded_key}"
            if pg != "1" and pg:
                url = f"{self.HOST}/search/t-all/q-{encoded_key}/page-{pg}"

            rsp = self.fetch(url, headers=self.getHeader())
            if not rsp or not rsp.text:
                return {'list': [], 'page': 1, 'pagecount': 1, 'limit': 20, 'total': 0}

            return {
                'list': self._parse_list(rsp.text),
                'page': int(pg) if pg.isdigit() else 1,
                'pagecount': 9999,
                'limit': 20,
                'total': 99999
            }
        except Exception:
            return {'list': [], 'page': 1, 'pagecount': 1, 'limit': 20, 'total': 0}

    # 6. 純淨播放接口 (只包含 UA 請求頭)
    def playerContent(self, flag, id, vipFlags):
        try:
            play_url = str(id) if id else ""
            if "||" in play_url:
                play_url = play_url.split("||")[0]

            if play_url and not play_url.startswith("http"):
                play_url = f"{self.HOST}{play_url}" if play_url.startswith("/") else f"{self.HOST}/{play_url}"

            ua_header = {
                "User-Agent": "Mozilla/5.0 (Linux; Android 13; Xiaomi 13 Pro) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/133.0.0.0 Mobile Safari/537.36"
            }

            return {
                "parse": 0,
                "jx": 0,
                "playUrl": "",
                "url": play_url,
                "header": ua_header
            }
        except Exception:
            return {"parse": 0, "jx": 0, "playUrl": "", "url": "", "header": {}}

    # 7. 帶有廣告過濾機制的解析邏輯
    def _parse_list(self, html):
        vod_list = []
        if not html:
            return vod_list

        try:
            soup = BeautifulSoup(html, 'html.parser')

            # 定義常見廣告關鍵詞列表
            ad_keywords = ["招聘", "兼職", "博彩", "賭", "客服", "微信", "加群", "廣告", "tg", "telegram"]

            # ---- 模式 A：動漫分類列表 ----
            stui_items = soup.select("ul.stui-vodlist > li")
            if stui_items:
                for item in stui_items:
                    # 檢查 class 是否包含 ad 標識
                    item_class = " ".join(item.get("class", []))
                    if "ad" in item_class.lower() or "sponsor" in item_class.lower():
                        continue

                    a_tag = item.select_one("a.stui-vodlist__thumb")
                    if not a_tag:
                        continue

                    href = str(a_tag.get("href") or "")
                    if not href:
                        continue

                    title = str(a_tag.get("title") or "")
                    if not title:
                        title_a = item.select_one(".stui-vodlist__detail h4.title a")
                        if title_a:
                            title = title_a.get_text(strip=True)
                    if not title:
                        title = "動漫視頻"

                    # 標題廣告詞過濾
                    if any(kw in title.lower() for kw in ad_keywords):
                        continue

                    pic = str(a_tag.get("data-echo-background") or a_tag.get("data-original") or "")
                    if pic and not pic.startswith("http"):
                        pic = f"{self.HOST}{pic}" if pic.startswith("/") else f"{self.HOST}/{pic}"

                    combined_id = f"{href}||{title}"

                    vod_list.append({
                        "vod_id": combined_id,
                        "vod_name": title,
                        "vod_pic": pic,
                        "vod_remarks": ""
                    })
                return vod_list

            # ---- 模式 B：普通流卡片 (加入廣告過濾機制) ----
            cards = soup.select("#item-container > div.twi[data-tid]")
            if not cards:
                cards = soup.select("div.twi.hasMedia[data-tid], div.twi")

            for card in cards:
                # 1. 類名廣告識別
                card_class = " ".join(card.get("class", []))
                if "ad" in card_class.lower() or "sponsor" in card_class.lower() or "promote" in card_class.lower():
                    continue

                # 2. 全文本關鍵詞過濾（防止招聘卡片僞裝）
                card_text = card.get_text()
                if any(kw in card_text for kw in ad_keywords):
                    continue

                # 3. 提取視頻節點
                video_tag = card.select_one("video.my-videos, video")
                if not video_tag:
                    continue

                m3u8_url = str(video_tag.get("data-source") or video_tag.get("src") or "")
                if not m3u8_url:
                    source_tag = video_tag.select_one("source")
                    if source_tag:
                        m3u8_url = str(source_tag.get("src") or source_tag.get("data-source") or "")

                # 如果視頻地址爲空或包含非法/廣告鏈接
                if not m3u8_url or "javascript" in m3u8_url:
                    continue

                if not m3u8_url.startswith("http"):
                    m3u8_url = f"{self.HOST}{m3u8_url}" if m3u8_url.startswith("/") else f"{self.HOST}/{m3u8_url}"

                title_a = card.select_one("h3 a.auth, h3 a, h4 a")
                title = title_a.get_text(strip=True) if title_a else "無標題"

                pic = str(video_tag.get("poster") or "")
                if not pic:
                    img_tag = card.select_one("img")
                    if img_tag:
                        pic = str(img_tag.get("data-echo") or img_tag.get("src") or "")

                if pic and not pic.startswith("http"):
                    pic = f"{self.HOST}{pic}" if pic.startswith("/") else f"{self.HOST}/{pic}"

                time_node = card.select_one(".ct-time, span.time")
                remarks = time_node.get_text(strip=True) if time_node else ""

                combined_id = f"{m3u8_url}||{title}"

                vod_list.append({
                    "vod_id": combined_id,
                    "vod_name": title,
                    "vod_pic": pic,
                    "vod_remarks": remarks
                })

            return vod_list
        except Exception:
            return vod_list
