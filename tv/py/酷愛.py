import sys
import re
import requests
from bs4 import BeautifulSoup
from base.spider import Spider
from urllib.parse import urljoin
from urllib3 import disable_warnings

disable_warnings()

class Spider(Spider):
    host = "https://www.coolinet.net"

    def getName(self):
        return "酷愛網"

    def init(self, extend=""):
        # 初始化 Session 以保持 Referer 等 Header 屬性
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36',
            'Referer': self.host
        })

    def homeContent(self, filter):
        # 對應原腳本的 self.categories
        classes = [
            {"type_id": "chinese-subtitle", "type_name": "中文字幕"},
            {"type_id": "asia-video", "type_name": "亞洲視頻"},
            {"type_id": "eu-us-movie", "type_name": "歐美電影"},
            {"type_id": "%e4%ba%9e%e6%b4%b2%e8%87%aa%e6%8b%8d%e5%81%b7%e6%8b%8d", "type_name": "亞洲自拍"},
            {"type_id": "eu-us-self", "type_name": "歐美自拍"}
        ]
        return {"class": classes}

    def categoryContent(self, tid, pg, filter, extend):
        curr_pg = int(pg)
        if curr_pg == 1:
            url = f"{self.host}/category/{tid}/"
        else:
            url = f"{self.host}/category/{tid}/page/{curr_pg}/"

        res = self.session.get(url, timeout=15)
        res.encoding = 'utf-8'
        html = res.text
        soup = BeautifulSoup(html, 'html.parser')
        
        items = soup.select('.videoPost')
        vod_list = []
        for node in items:
            a = node.select_one('a.videoLink')
            if not a: continue
            img = node.select_one('img')
            views = node.select_one('.thumbViews')
            
            vod_list.append({
                "vod_id": a.get('href'),
                "vod_name": a.get('title', '').strip(),
                "vod_pic": img.get('src') if img else "",
                "vod_remarks": views.text.strip() if views else ""
            })

        # 誘導翻頁：如果當前頁有數據且看起來沒到末尾（通常 20 條以上），則允許加載下一頁
        last_page = curr_pg + 1 if len(vod_list) >= 12 else curr_pg
        
        return {
            "page": curr_pg,
            "pagecount": last_page,
            "limit": len(vod_list),
            "total": 999,
            "list": vod_list
        }

    def detailContent(self, ids):
        detail_url = ids[0]
        if not detail_url.startswith('http'):
            detail_url = urljoin(self.host, detail_url)

        res = self.session.get(detail_url, timeout=15)
        res.encoding = 'utf-8'
        html = res.text
        soup = BeautifulSoup(html, 'html.parser')

        # 1. 提取基本信息
        name = soup.select_one('h1').get_text(strip=True) if soup.select_one('h1') else "未知"
        pic = soup.select_one('.video-poster img').get('src') if soup.select_one('.video-poster img') else ""

        # 2. 定位 iframe 播放器
        # 對應你提供的: <iframe id="allmyplayer" src="//player.yocoolnet.in/...">
        iframe = soup.select_one('iframe#allmyplayer') or soup.select_one('iframe[src*="yocoolnet"]')
        
        play_urls = []
        
        if iframe and iframe.get('src'):
            iframe_src = urljoin(detail_url, iframe['src'])
            
            # 關鍵：帶上 Referer 請求 iframe 頁面內容
            try:
                # 模擬瀏覽器訪問播放器接口
                if_headers = {
                    'Referer': detail_url,
                    'User-Agent': 'Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36'
                }
                if_res = self.session.get(iframe_src, headers=if_headers, timeout=10)
                if_html = if_res.text
                
                # 在 iframe 源碼中通過正則提取 m3u8/mp4
                # 優先匹配 script 中的地址
                video_links = re.findall(r'(https?://[^\s"\'<>\]]+\.(?:m3u8|mp4)[^\s"\'<>\]]*)', if_html)
                
                # 優先由原站播放器開啟，避免重複使用詳情頁上的過期連結。
                play_urls.append(f"站方播放器${iframe_src}")
                if video_links:
                    # 過濾並去重
                    for link in video_links:
                        clean_link = re.sub(r'["\'\s\\,;].*$', '', link)
                        if clean_link and not any(x.endswith('$' + clean_link) for x in play_urls):
                            play_urls.append(f"內置播放器${clean_link}")

            except Exception as e:
                # 異常處理： fallback 到嗅探模式
                play_urls.append(f"解析出錯嗅探${iframe_src}")

        # 3. 兜底邏輯：如果 iframe 沒找到，嘗試在全頁搜一遍鏈接
        if not play_urls:
            raw_links = self._extract_links(soup, detail_url)
            play_urls = [f"備用線路${l}" for l in raw_links]

        vod = {
            "vod_id": detail_url,
            "vod_name": name,
            "vod_pic": pic,
            "vod_play_from": "酷愛專線",
            "vod_play_url": "#".join(play_urls),
            "vod_content": "該資源需通過 iframe 協議解析。"
        }
        return {"list": [vod]}

    def _extract_links(self, soup, referer_url):
        """內部輔助：從 HTML 中通過正則和標籤提取視頻地址"""
        links = set()
        # 標籤提取
        for tag in soup.select('video source[src], video[src], source[type*="mpegurl"], source[type*="mp4"]'):
            src = tag.get('src')
            if src: links.add(urljoin(referer_url, src))
            
        # JS 與文本正則提取
        raw_text = str(soup)
        regex_list = [
            r'(https?://[^\s"\'<>\]]+\.(?:m3u8|mp4)[^\s"\'<>\]]*)',
            r'(https?://[^\s"\'<>\]]*yocoolnet\.in[^\s"\'<>\]]*\.(?:m3u8|mp4)[^\s"\'<>\]]*)'
        ]
        for reg in regex_list:
            found = re.findall(reg, raw_text)
            for u in found:
                u = re.sub(r'["\'\s\\,;].*$', '', u)
                if u.startswith('http'):
                    links.add(u)
        return links

    def playerContent(self, flag, id, vipFlags):
        # 如果 id 是直鏈，parse 設爲 0；如果是需要進一步解析的頁面，設爲 1
        is_direct = '.m3u8' in id or '.mp4' in id
        return {
            "parse": 0 if is_direct else 1,
            "url": id,
            "header": {
                "User-Agent": "Mozilla/5.0",
                "Referer": self.host
            }
        }
