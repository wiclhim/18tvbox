# -*- coding: utf-8 -*-
import re
import sys
import requests
from urllib.parse import urljoin
from pyquery import PyQuery as pq
sys.path.append('..')
from base.spider import Spider

class Spider(Spider):
    def getName(self):
        return "ThePorn"

    def init(self, extend=""):
        pass

    def _page(self, url):
        try:
            rsp = self.fetch(url, timeout=12)
            if rsp and rsp.text.strip():
                return pq(rsp.text)
        except (requests.RequestException, ValueError):
            pass
        return pq('<html></html>')

    def homeContent(self, filter):
        result = {}
        try:
            rsp = self.fetch("https://theporn.cc/categories")
            root = pq(rsp.text)
            classes = []
            
            main_categories = {
                "影片": "categories/all", "日本AV": "jav", "歐美": "eu", "VR": "vr",
                "最佳影片": "video/best", "日本無碼": "jav/uncensored"
            }
            
            for name, cid in main_categories.items():
                classes.append({'type_name': name, 'type_id': cid})
            
            for item in root('.categories_list .categorie_item').items():
                a_tag = item.find('a')
                if a_tag:
                    name = a_tag.text().strip()
                    href = a_tag.attr('href')
                    if href and name:
                        classes.append({
                            'type_name': name,
                            'type_id': f"categories/{href.split('/')[-1]}"
                        })
            
            seen = set()
            result['class'] = [cls for cls in classes if not (key := (cls['type_name'], cls['type_id'])) in seen and not seen.add(key)]
            
        except Exception as e:
            cateManual = {
                "影片": "categories/all", "日本AV": "jav", "歐美": "eu", "VR": "vr",
                "最佳影片": "video/best", "日本無碼": "jav/uncensored"
            }
            result['class'] = [{'type_name': k, 'type_id': v} for k, v in cateManual.items()]
            
        return result

    def homeVideoContent(self):
        root = self._page("https://theporn.cc/")
        return {'list': [self.parseVideoItem(item) for item in root('.video-list .avdata-outer').items()]}

    def parseVideoItem(self, item):
        try:
            a_tag = item.find('a.av-link')
            href = a_tag.attr('href')
            img_tag = item.find('img.cover-img')
            cover = img_tag.attr('data-src') or img_tag.attr('src')
            return {
                "vod_id": href.split('/')[-1],
                "vod_name": item.find('.av_data_title').text(),
                "vod_pic": cover if cover.startswith('http') else "https://theporn.cc" + cover,
                "vod_remarks": item.find('.duration').text()
            } if href else None
        except:
            return None

    def categoryContent(self, tid, pg, filter, extend):
        # 修復翻頁邏輯
        if int(pg) == 1:
            url = f"https://theporn.cc/{tid}"
        else:
            url = f"https://theporn.cc/{tid}/{pg}"
        
        root = self._page(url)
        
        videos = []
        for selector in ['.video-list .avdata-outer', '.avdata-outer', '.video-list .card']:
            video_list = root(selector)
            if video_list.length > 0:
                videos = [self.parseVideoItem(item) for item in video_list.items()]
                break
        
        # 嘗試獲取總頁數
        pagecount = 9999
        try:
            pagination = root('.pagination')
            if pagination.length > 0:
                page_links = pagination.find('a')
                if page_links.length > 0:
                    last_page = 1
                    for link in page_links.items():
                        href = link.attr('href')
                        if href:
                            # 從URL中提取頁碼
                            match = re.search(r'/(\d+)$', href)
                            if match:
                                page_num = int(match.group(1))
                                last_page = max(last_page, page_num)
                    pagecount = last_page
        except:
            pass
        
        return {
            'list': videos,
            'page': int(pg),
            'pagecount': pagecount,
            'limit': 90,
            'total': 999999
        }

    def detailContent(self, array):
        tid = array[0]
        root = self._page(f"https://theporn.cc/video/{tid}")
        
        title = root('title').text().replace(' - ThePorn', '') or root('.av-big-title .inner-title').text()
        cover = root('.cover-img').attr('src')
        if not cover:
            match = re.search(r'background-image:\s*url\("([^"]+)"\)', root('.vjs-poster').attr('style') or '')
            cover = match.group(1) if match else ''
        
        return {'list': [{
            'vod_id': tid,
            'vod_name': title,
            'vod_pic': cover,
            'vod_content': title,
            'vod_actor': '未知演員',
            'vod_director': '未知導演',
            'vod_area': '未知地區', 
            'vod_year': '',
            'vod_remarks': root('.duration').text() or '未知時長',
            'vod_play_from': 'ThePorn',
            'vod_play_url': f'第1集${tid}'
        }]}

    def searchContent(self, key, quick, page='1'):
        # 搜索頁面的翻頁邏輯
        if int(page) == 1:
            url = f"https://theporn.cc/search/{key}"
        else:
            url = f"https://theporn.cc/search/{key}/{page}"
            
        root = self._page(url)
        
        for selector in ['.search-results .video-item', '.video-list .avdata-outer', '.avdata-outer']:
            video_list = root(selector)
            if video_list.length > 0:
                return {'list': [self.parseVideoItem(item) for item in video_list.items()]}
        
        return {'list': []}

    def playerContent(self, flag, id, vipFlags):
        root = self._page(f"https://theporn.cc/video/{id}")
        
        hash_id = ""
        for script in root('script').items():
            script_text = script.text()
            if 'hash_id' in script_text:
                match = re.search(r'"hash_id":\s*"([a-f0-9]+)"', script_text)
                if match:
                    hash_id = match.group(1)
                    break
        
        page = f"https://theporn.cc/video/{id}"
        src = root("video source[src], video[src]").attr("src") or ""
        if src and not src.startswith("blob:"):
            src = urljoin(page, src)
        elif hash_id:
            src = f"https://b2.bttss.cc/videos/{hash_id}/g.m3u8?h=3121efe8979c635"
        else:
            return {"parse": 1, "url": page}

        return {
            "parse": 0,
            "playUrl": "",
            "url": src,
            "header": {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                "Referer": "https://theporn.cc/",
                "Origin": "https://theporn.cc"
            }
        }

    def isVideoFormat(self, url):
        return any(fmt in url.lower() for fmt in ['.m3u8', '.mp4', '.avi', '.mkv', '.flv', '.webm']) if url else False

    def manualVideoCheck(self):
        pass

    def localProxy(self, param):
        return [200, "video/MP2T", {}, ""]