# coding=utf-8
import sys
import json
import re
import requests
import base64
from bs4 import BeautifulSoup
from urllib.parse import unquote, urljoin

try:
    from base.spider import Spider as BaseSpider
except ImportError:
    class BaseSpider():
        def fetch(self, url, headers=None, timeout=10):
            try:
                res = requests.get(url, headers=headers, timeout=timeout, allow_redirects=True)
                res.encoding = 'utf-8'
                return res
            except Exception as e:
                print(f"fetch error: {e}")
                return None

class Spider(BaseSpider):
    # ---------- 廣告過濾關鍵詞（可根據實際廣告內容增刪） ----------
    AD_KEYWORDS = [
        "澳門新葡京娛樂城",
        "澳門新葡京",
        "新葡京",
        "麻將胡了",
        "棋牌",
        "真人視訊",
        "百家樂",
        "體育下注",
        "老虎機",
        "pg電子",
        "cq9",
        "開元棋牌",
        "賭場",
        "casino",
        "新葡京娛樂場",
        "葡京娛樂場",
        "永利皇宮",
        "美高梅",
        "金沙娛樂場",
    ]

    def getName(self):
        return "擼一天"

    def init(self, extend=""):
        self.host = "https://luyitian.com"
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
            'Connection': 'keep-alive'
        })

    def homeVideoContent(self):
        return {"list": []}

    def localProxy(self, params):
        return [200, "video/MP2T", ""]

    def isVideoFormat(self, url):
        return False

    def manualVideoCheck(self):
        return False

    def fetch(self, url, headers=None, timeout=5):
        try:
            req_headers = headers or self.session.headers
            res = self.session.get(url, headers=req_headers, timeout=timeout, allow_redirects=True)
            res.encoding = 'utf-8'
            return res
        except Exception as e:
            print(f"fetch error: {e}")
            return None

    # ---------- 獲取專題子分類 ----------
    def _get_topic_filters(self):
        url = f"{self.host}/topic/"
        res = self.fetch(url, timeout=5)
        if not res:
            return []
        soup = BeautifulSoup(res.text, 'html.parser')
        topic_links = soup.select('a[href*="/topicdetail-"]')
        if not topic_links:
            topic_links = soup.select('a[href*="/topicdetail"]')
        filters = []
        seen = set()
        for a in topic_links:
            href = a.get('href', '')
            match = re.search(r'/topicdetail-(\d+)', href)
            if not match:
                match = re.search(r'/topicdetail/(\d+)', href)
            if not match:
                continue
            tid = match.group(1)
            name = a.get_text(strip=True) or a.get('title', '') or f"專題{tid}"
            if len(name) < 2:
                continue
            if tid not in seen:
                seen.add(tid)
                filters.append({"n": name, "v": tid})
        return filters

    def homeContent(self, filter):
        classes = [
            {"type_name": "最近更新", "type_id": "new"},
            {"type_name": "熱門影片", "type_id": "hot"},
            {"type_name": "影片專題", "type_id": "topic"},
            {"type_name": "中文字幕", "type_id": "28"},
            {"type_name": "國產", "type_id": "20"},
            {"type_name": "日本有碼", "type_id": "21"},
            {"type_name": "日本無碼", "type_id": "22"},
            {"type_name": "歐美", "type_id": "23"},
            {"type_name": "動漫", "type_id": "24"},
            {"type_name": "倫理", "type_id": "25"},
            {"type_name": "韓國", "type_id": "36"},
            {"type_name": "另類", "type_id": "41"}
        ]

        filters = {
            "28": [{"key": "tid", "name": "子分類", "value": [
                {"n": "全部", "v": "28"},
                {"n": "日本中字", "v": "51"}
            ]}],
            "20": [{"key": "tid", "name": "子分類", "value": [
                {"n": "全部", "v": "20"},
                {"n": "國產精品", "v": "26"},
                {"n": "國產劇情", "v": "27"},
                {"n": "國產自拍", "v": "29"},
                {"n": "國產主播", "v": "35"},
                {"n": "國模私拍", "v": "85"},
                {"n": "網紅明星", "v": "91"},
                {"n": "國產SM", "v": "105"},
                {"n": "臺灣辣妹", "v": "107"},
                {"n": "香港正妹", "v": "108"}
            ]}],
            "21": [{"key": "tid", "name": "子分類", "value": [
                {"n": "全部", "v": "21"},
                {"n": "人妻", "v": "31"},
                {"n": "素人", "v": "44"},
                {"n": "口爆顏射", "v": "46"},
                {"n": "蘿莉少女", "v": "47"},
                {"n": "美乳巨乳", "v": "48"},
                {"n": "制服誘惑", "v": "52"},
                {"n": "調教", "v": "57"},
                {"n": "出軌", "v": "58"},
                {"n": "有碼精品", "v": "101"}
            ]}],
            "22": [{"key": "tid", "name": "子分類", "value": [
                {"n": "全部", "v": "22"},
                {"n": "無碼精品", "v": "102"}
            ]}],
            "23": [{"key": "tid", "name": "子分類", "value": [
                {"n": "全部", "v": "23"},
                {"n": "歐美精品", "v": "104"}
            ]}],
            "24": [{"key": "tid", "name": "子分類", "value": [
                {"n": "全部", "v": "24"},
                {"n": "動漫精品", "v": "103"}
            ]}],
            "25": [{"key": "tid", "name": "子分類", "value": [
                {"n": "全部", "v": "25"},
                {"n": "綜合三級", "v": "39"}
            ]}],
            "36": [{"key": "tid", "name": "子分類", "value": [
                {"n": "全部", "v": "36"},
                {"n": "韓國主播", "v": "37"}
            ]}],
            "41": [{"key": "tid", "name": "子分類", "value": [
                {"n": "全部", "v": "41"},
                {"n": "Cosplay", "v": "106"}
            ]}]
        }

        topic_values = self._get_topic_filters()
        if topic_values:
            filters["topic"] = [{
                "key": "tid",
                "name": "專題",
                "value": topic_values
            }]

        return {'class': classes, 'filters': filters}

    def categoryContent(self, tid, pg, filter, extend):
        pg = int(pg)
        result = {"list": [], "page": pg, "pagecount": 999, "limit": 20, "total": 9999}

        real_tid = extend.get('tid', tid)
        soup = None

        # ---------- 專題子分類 ----------
        if real_tid.isdigit() and tid == "topic":
            urls_to_try = [
                f"{self.host}/topicdetail-{real_tid}/",
                f"{self.host}/topicdetail-{real_tid}.html",
                f"{self.host}/topicdetail/{real_tid}/",
                f"{self.host}/topicdetail/{real_tid}.html",
                f"{self.host}/topicdetail-{real_tid}-{pg}/",
                f"{self.host}/topicdetail/{real_tid}-{pg}/"
            ]
            for url in urls_to_try:
                res = self.fetch(url, headers={'Referer': self.host})
                if res and res.status_code == 200 and ('video-img-box' in res.text or 'vodlist' in res.text or 'vodplay' in res.text):
                    soup = BeautifulSoup(res.text, 'html.parser')
                    break
            if not soup:
                return result

        # ---------- new / hot / topic 總入口 ----------
        elif real_tid in ["new", "hot", "topic"]:
            if real_tid == "topic":
                return result
            if pg > 1:
                url = f"{self.host}/label/{real_tid}/page/{pg}/"
            else:
                url = f"{self.host}/label/{real_tid}/"
            res = self.fetch(url, headers={'Referer': self.host})
            if not res:
                url = f"{self.host}/label/{real_tid}/"
                res = self.fetch(url, headers={'Referer': self.host})
            if not res:
                return result
            soup = BeautifulSoup(res.text, 'html.parser')

        # ---------- 普通分類 ----------
        else:
            urls_to_try = [
                f"{self.host}/vodtype/{real_tid}-{pg}.html",
                f"{self.host}/vodtype/{real_tid}-{pg}/",
                f"{self.host}/type/{real_tid}-{pg}.html",
                f"{self.host}/type/{real_tid}-{pg}/",
                f"{self.host}/vodtype/{real_tid}/",
                f"{self.host}/vodtype/{real_tid}.html"
            ]
            res = None
            for url in urls_to_try:
                res = self.fetch(url, headers={'Referer': self.host})
                if res and res.status_code == 200:
                    if 'video-img-box' in res.text or 'vodlist' in res.text or 'item' in res.text:
                        break
                res = None
            if not res:
                return result
            soup = BeautifulSoup(res.text, 'html.parser')

        # ---------- 統一解析視頻列表 ----------
        vod_list = []
        items = soup.select('.video-img-box') or soup.select('.video-film-list .video-item') or soup.select('.vodlist_item') or soup.select('.item')

        for item in items:
            a = item.select_one('a')
            if not a:
                continue
            href = a.get('href', '')
            vid_match = re.search(r'/vodplay/(\d+)', href) or \
                        re.search(r'/voddetail/(\d+)', href) or \
                        re.search(r'/vod/(\d+)', href) or \
                        re.search(r'/play/(\d+)', href)
            vid = vid_match.group(1) if vid_match else href

            name = ""
            img = item.select_one('img')
            if img and img.get('alt'):
                name = img['alt']
            if not name and a.get('title'):
                name = a['title']
            if not name:
                title_elem = item.select_one('.title a') or item.select_one('.detail .title a')
                if title_elem:
                    name = title_elem.get_text(strip=True)
            if not name:
                name = a.get_text(strip=True)
            if not name:
                name = "未知標題"

            pic = ""
            if img:
                pic = img.get('data-src') or img.get('src', '')
                if pic and not pic.startswith('http'):
                    pic = urljoin(self.host, pic)

            remark = ""
            remark_elem = item.select_one('.sub-title') or item.select_one('.remarks') or item.select_one('.video-remarks')
            if remark_elem:
                remark = remark_elem.get_text(strip=True)
                if len(remark) > 20:
                    remark = remark[:20]
            else:
                text = item.get_text(strip=True)
                parts = [p.strip() for p in text.split('\n') if p.strip()]
                if parts:
                    remark = parts[-1][:20]

            vod_list.append({
                "vod_id": vid,
                "vod_name": name.strip(),
                "vod_pic": pic,
                "vod_remarks": remark
            })

        result['list'] = vod_list

        # ---------- 分頁信息 ----------
        page_elem = soup.select_one('.pagination a:last-child') or soup.select_one('.page a:last-child')
        if page_elem and page_elem.get('href'):
            try:
                nums = re.findall(r'(\d+)', page_elem['href'])
                if nums:
                    result['pagecount'] = max(int(nums[-1]), 1)
            except:
                pass

        return result

    def detailContent(self, ids):
        vid = ids[0]
        url = f"{self.host}/vodplay/{vid}-1-1/"
        res = self.fetch(url, headers={'Referer': self.host})
        if not res:
            return {"list": []}

        soup = BeautifulSoup(res.text, 'html.parser')
        raw_title = soup.title.text.split('|')[0].replace('在線播放在線觀看','').replace('《','').replace('》','').strip()

        vod = {
            "vod_id": vid,
            "vod_name": raw_title,
            "vod_type": "視頻",
            "vod_content": "資源來自於網絡",
            "vod_play_from": "Luyitian",
            "vod_play_url": f"播放${vid}-1-1"
        }
        return {"list": [vod]}

    def searchContent(self, key, quick, pg=1):
        url = f"{self.host}/vodsearch/{key}----------{pg}---/"
        res = self.fetch(url, headers={'Referer': self.host})
        if not res:
            return {"list": []}

        soup = BeautifulSoup(res.text, 'html.parser')
        vod_list = []
        items = soup.select('.video-img-box') or soup.select('.video-film-list .video-item')

        for item in items:
            a = item.select_one('a')
            if not a:
                continue
            href = a.get('href', '')
            vid_match = re.search(r'/vodplay/(\d+)', href) or re.search(r'/voddetail/(\d+)', href)
            vid = vid_match.group(1) if vid_match else href

            name = ""
            img = item.select_one('img')
            if img and img.get('alt'):
                name = img['alt']
            if not name and a.get('title'):
                name = a['title']
            if not name:
                title_elem = item.select_one('.title a')
                if title_elem:
                    name = title_elem.get_text(strip=True)
            if not name:
                name = a.get_text(strip=True)
            if not name:
                name = "搜索結果"

            pic = ""
            if img:
                pic = img.get('data-src') or img.get('src', '')

            vod_list.append({
                "vod_id": vid,
                "vod_name": name.strip(),
                "vod_pic": pic,
                "vod_remarks": ""
            })
        return {"list": vod_list}

    # ---------- JS 解碼 ----------
    def _js_decode(self, js_str):
        b64_match = re.search(r'atob\s*\(\s*["\']([^"\']+)["\']\s*\)', js_str)
        if b64_match:
            try:
                decoded = base64.b64decode(b64_match.group(1)).decode('utf-8')
                return decoded
            except:
                pass
        unescape_match = re.search(r'unescape\s*\(\s*["\']([^"\']+)["\']\s*\)', js_str)
        if unescape_match:
            try:
                decoded = unquote(unescape_match.group(1))
                return decoded
            except:
                pass
        url_match = re.search(r'(https?://[^\s"\']+\.m3u8[^\s"\']*)', js_str, re.I)
        if url_match:
            return url_match.group(1)
        return None

    def _sniff_xhr(self, html, page_url):
        patterns = [
            r'fetch\s*\(\s*["\']([^"\']+\.m3u8[^"\']*)["\']',
            r'XMLHttpRequest.*?\.open\s*\(\s*["\']GET["\']\s*,\s*["\']([^"\']+\.m3u8[^"\']*)["\']',
            r'\.get\s*\(\s*["\']([^"\']+\.m3u8[^"\']*)["\']',
            r'url\s*:\s*["\']([^"\']+\.m3u8[^"\']*)["\']',
            r'src\s*=\s*["\']([^"\']+\.m3u8[^"\']*)["\']',
        ]
        for pat in patterns:
            match = re.search(pat, html, re.I)
            if match:
                url = match.group(1)
                if not url.startswith('http'):
                    url = urljoin(page_url, url)
                return url

        scripts = re.findall(r'<script[^>]*>(.*?)</script>', html, re.I | re.S)
        for script_content in scripts:
            if script_content.strip():
                found = self._js_decode(script_content)
                if found and '.m3u8' in found:
                    return found
        return None

    # ---------- 智能跳過廣告核心方法 ----------
    def _filter_m3u8_ads(self, m3u8_text):
        """
        解析 m3u8 內容，移除包含廣告關鍵詞的 TS 片段，
        返回過濾後的 m3u8 文本。若無廣告則返回原內容。
        """
        lines = m3u8_text.splitlines()
        new_lines = []
        skip_next_ts = False
        ad_found = False

        for line in lines:
            stripped = line.strip()
            # 如果是 TS 分片鏈接，檢查是否包含廣告關鍵詞
            if stripped and not stripped.startswith('#'):
                # 可能是 TS URL 或相對路徑
                if any(keyword.lower() in stripped.lower() for keyword in self.AD_KEYWORDS):
                    skip_next_ts = True
                    ad_found = True
                    continue  # 跳過這條 TS
                # 也檢查上一行的 EXTINF 是否包含廣告
                # 但我們已經在上一行處理時會設置 skip 標記
            elif stripped.startswith('#EXTINF'):
                # 檢查 EXTINF 中的標題/描述是否包含廣告詞
                if any(keyword.lower() in stripped.lower() for keyword in self.AD_KEYWORDS):
                    skip_next_ts = True
                    ad_found = True
                    continue  # 不保留這條 EXTINF，連帶跳過下一行 TS
                else:
                    # 如果不是廣告 EXTINF，重置跳過標記（可能之前沒被設置）
                    skip_next_ts = False
            elif stripped.startswith('#EXT-X-DISCONTINUITY'):
                # 廣告前後通常有 DISCONTINUITY 標籤，可選擇性移除
                # 這裡簡單移除，避免殘留，但要注意可能影響正常分段
                # 我們在廣告片段後可能連續出現，安全起見先保留，除非確認是廣告段
                # 更穩健的做法：若上一個是廣告片段，則移除這個 DISCONTINUITY
                pass

            # 如果當前行不是 TS 並且沒有因爲廣告被跳過，則添加
            if not skip_next_ts:
                new_lines.append(line)
            else:
                # 如果 skip_next_ts 爲 True，說明剛跳過了 EXTINF，當前行是 TS，也跳過
                # 但是注意順序：如果上一行是廣告 EXTINF，我們已經 continue 了，所以不會走到這裡
                # 這裡處理的是：上一行是普通 EXTINF 但 TS 本身帶廣告關鍵詞的情況
                # 我們已經在 TS 檢測中設置了 skip_next_ts，但這裡需要跳過 TS 後重置標記
                if stripped and not stripped.startswith('#'):
                    # 這是一條被標記跳過的 TS
                    skip_next_ts = False
                    continue
                else:
                    # 非 TS 行，重置標記並添加
                    skip_next_ts = False
                    new_lines.append(line)

        # 二次修正：確保沒有因爲跳過而遺留的空行或孤立標籤
        filtered_text = "\n".join(new_lines)
        # 如果沒有發現任何廣告，直接返回原文本
        if not ad_found:
            return m3u8_text
        return filtered_text

    def _get_m3u8_content(self, url, referer):
        """下載 m3u8 文件內容"""
        try:
            headers = self.session.headers.copy()
            headers['Referer'] = referer
            resp = requests.get(url, headers=headers, timeout=5)
            if resp.status_code == 200:
                resp.encoding = 'utf-8'
                return resp.text
        except Exception as e:
            print(f"下載 m3u8 失敗: {e}")
        return None

    # ---------- 播放內容解析（加入廣告過濾） ----------
    def playerContent(self, flag, id, vipFlags=None):
        play_url = f"{self.host}/vodplay/{id}/"
        res = self.fetch(play_url, headers={'Referer': self.host}, timeout=5)
        if not res:
            return {"parse": 1, "url": play_url}

        html = res.text
        m3u8_url = None

        match = re.search(r'\bplayer_aaaa\s*=\s*(?=\{)', html)
        if match:
            try:
                config, _ = json.JSONDecoder().raw_decode(html, match.end())
                m3u8_url = config.get('url') or None
            except ValueError:
                pass

        if not m3u8_url:
            m3u8_url = self._js_decode(html)

        if not m3u8_url:
            m3u8_url = self._sniff_xhr(html, play_url)

        if not m3u8_url:
            return {"parse": 1, "url": play_url}

        # ---------- 處理 m3u8 地址 ----------
        if not m3u8_url.startswith(("http://", "https://")):
            m3u8_url = unquote(m3u8_url)
        if m3u8_url.startswith('//'):
            m3u8_url = 'https:' + m3u8_url
        elif not m3u8_url.startswith('http'):
            m3u8_url = urljoin(self.host, m3u8_url)

        # ---------- 下載原始 m3u8 內容 ----------
        m3u8_text = self._get_m3u8_content(m3u8_url, play_url)
        if not m3u8_text:
            # 下載失敗則返回原始 URL，不做過濾
            return {
                "parse": 0,
                "playUrl": "",
                "url": m3u8_url,
                "header": {
                    "User-Agent": self.session.headers['User-Agent'],
                    "Referer": play_url,
                    "Origin": self.host
                }
            }

        # ---------- 過濾廣告 ----------
        filtered_m3u8 = self._filter_m3u8_ads(m3u8_text)

        # 如果過濾後內容與原始一致，說明無廣告，直接返回原始 URL 以提高速度
        if filtered_m3u8 == m3u8_text:
            return {
                "parse": 0,
                "playUrl": "",
                "url": m3u8_url,
                "header": {
                    "User-Agent": self.session.headers['User-Agent'],
                    "Referer": play_url,
                    "Origin": self.host
                }
            }

        # 將過濾後的 m3u8 內容轉換爲 data URI
        encoded_m3u8 = base64.b64encode(filtered_m3u8.encode('utf-8')).decode('ascii')
        data_url = f"data:application/vnd.apple.mpegurl;base64,{encoded_m3u8}"

        return {
            "parse": 0,
            "playUrl": "",
            "url": data_url,
            "header": {
                "User-Agent": self.session.headers['User-Agent'],
                "Referer": play_url,
                "Origin": self.host
            }
        }