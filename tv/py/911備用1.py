# -*- coding: utf-8 -*-
# 🌈 Love 
import json
import random
import re
from html import unescape
import sys
import threading
import time
from base64 import b64decode, b64encode
from urllib.parse import urlparse, urljoin, quote

import requests
from Crypto.Cipher import AES
from Crypto.Util.Padding import unpad
from pyquery import PyQuery as pq
sys.path.append('..')
from base.spider import Spider


class Spider(Spider):

    def init(self, extend=""):
        try:self.proxies = json.loads(extend)
        except:self.proxies = {}
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/134.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7',
            'Accept-Language': 'zh-CN,zh;q=0.9',
            'Connection': 'keep-alive',
            'Cache-Control': 'no-cache',
        }
        # Use working dynamic URLs directly
        self.host = self.get_working_host().rstrip('/')
        self.headers.update({'Origin': self.host, 'Referer': f"{self.host}/"})
        self.log(f"使用站點: {self.host}")
        print(f"使用站點: {self.host}")
        pass

    def _join(self, path):
        # 拼接站內路徑，避免 host 尾斜線與路徑首斜線疊加成 // 導致 404
        return self.host.rstrip('/') + '/' + str(path).lstrip('/')

    def getName(self):
        return "🌈 51吸瓜"

    def isVideoFormat(self, url):
        # Treat direct media formats as playable without parsing
        return any(ext in (url or '') for ext in ['.m3u8', '.mp4', '.ts'])

    def manualVideoCheck(self):
        return False

    def destroy(self):
        pass

    def homeContent(self, filter):
        try:
            response = requests.get(self.host, headers=self.headers, proxies=self.proxies, timeout=15)
            if response.status_code != 200:
                return {'class': [], 'list': []}
                
            data = self.getpq(response.text)
            result = {}
            classes = []
            
            # Try to get categories from different possible locations
            category_selectors = [
                '.category-list ul li',
                '.nav-menu li',
                '.menu li',
                'nav ul li'
            ]
            
            for selector in category_selectors:
                for k in data(selector).items():
                    link = k('a')
                    href = (link.attr('href') or '').strip()
                    name = (link.text() or '').strip()
                    # Skip placeholder or invalid entries
                    if not href or href == '#' or not name:
                        continue
                    classes.append({
                        'type_name': name,
                        'type_id': href
                    })
                if classes:
                    break
            
            # If no categories found, create some default ones
            if not classes:
                classes = [
                    {'type_name': '首頁', 'type_id': '/'},
                    {'type_name': '最新', 'type_id': '/latest/'},
                    {'type_name': '熱門', 'type_id': '/hot/'}
                ]
            
            result['class'] = classes
            result['list'] = self.getlist(data('#index article a'))
            return result
            
        except Exception as e:
            print(f"homeContent error: {e}")
            return {'class': [], 'list': []}

    def homeVideoContent(self):
        try:
            response = requests.get(self.host, headers=self.headers, proxies=self.proxies, timeout=15)
            if response.status_code != 200:
                return {'list': []}
            data = self.getpq(response.text)
            return {'list': self.getlist(data('#index article a, #archive article a'))}
        except Exception as e:
            print(f"homeVideoContent error: {e}")
            return {'list': []}

    def categoryContent(self, tid, pg, filter, extend):
        try:
            if '@folder' in tid:
                id = tid.replace('@folder', '')
                videos = self.getfod(id)
            else:
                # Build URL properly
                if tid.startswith('/'):
                    if pg and pg != '1':
                        url = self._join(tid) + f"page/{pg}/"
                    else:
                        url = self._join(tid)
                else:
                    url = self._join(tid)
                    
                response = requests.get(url, headers=self.headers, proxies=self.proxies, timeout=15)
                if response.status_code != 200:
                    return {'list': [], 'page': pg, 'pagecount': 1, 'limit': 90, 'total': 0}
                    
                data = self.getpq(response.text)
                videos = self.getlist(data('#archive article a, #index article a'), tid)
                
            result = {}
            result['list'] = videos
            result['page'] = pg
            result['pagecount'] = 1 if '@folder' in tid else 99999
            result['limit'] = 90
            result['total'] = 999999
            return result
            
        except Exception as e:
            print(f"categoryContent error: {e}")
            return {'list': [], 'page': pg, 'pagecount': 1, 'limit': 90, 'total': 0}

    def detailContent(self, ids):
        try:
            url = self._join(ids[0]) if not ids[0].startswith('http') else ids[0]
            response = requests.get(url, headers=self.headers, proxies=self.proxies, timeout=15)
            
            if response.status_code != 200:
                return {'list': [{'vod_play_from': '51吸瓜', 'vod_play_url': f'頁面加載失敗${url}'}]}
                
            data = self.getpq(response.text)
            vod = {'vod_play_from': '51吸瓜'}
            
            # Get content/description
            try:
                clist = []
                if data('.tags .keywords a'):
                    for k in data('.tags .keywords a').items():
                        title = k.text()
                        href = k.attr('href')
                        if title and href:
                            clist.append('[a=cr:' + json.dumps({'id': href, 'name': title}) + '/]' + title + '[/a]')
                vod['vod_content'] = ' '.join(clist) if clist else data('.post-title').text()
            except:
                vod['vod_content'] = data('.post-title').text() or '51吸瓜視頻'
            
            # Get video URLs (build episode list when multiple players exist)
            try:
                plist = []
                used_names = set()
                if data('.dplayer'):
                    for c, k in enumerate(data('.dplayer').items(), start=1):
                        config_attr = k.attr('data-config')
                        if config_attr:
                            try:
                                config = json.loads(config_attr)
                                video_url = config.get('video', {}).get('url', '')
                                # Determine a readable episode name from nearby headings if present
                                ep_name = ''
                                try:
                                    parent = k.parents().eq(0)
                                    # search up to a few ancestors for a heading text
                                    for _ in range(3):
                                        if not parent: break
                                        heading = parent.find('h2, h3, h4').eq(0).text() or ''
                                        heading = heading.strip()
                                        if heading:
                                            ep_name = heading
                                            break
                                        parent = parent.parents().eq(0)
                                except Exception:
                                    ep_name = ''
                                base_name = ep_name if ep_name else f"視頻{c}"
                                name = base_name
                                count = 2
                                # Ensure the name is unique
                                while name in used_names:
                                    name = f"{base_name} {count}"
                                    count += 1
                                used_names.add(name)
                                if video_url:
                                    self.log(f"解析到視頻: {name} -> {video_url}")
                                    print(f"解析到視頻: {name} -> {video_url}")
                                    plist.append(f"{name}${video_url}")
                            except:
                                continue
                
                if plist:
                    self.log(f"拼裝播放列表，共{len(plist)}個")
                    print(f"拼裝播放列表，共{len(plist)}個")
                    vod['vod_play_url'] = '#'.join(plist)
                else:
                    vod['vod_play_url'] = f"未找到視頻源${url}"
                    
            except Exception as e:
                vod['vod_play_url'] = f"視頻解析失敗${url}"
                
            return {'list': [vod]}
            
        except Exception as e:
            print(f"detailContent error: {e}")
            return {'list': [{'vod_play_from': '51吸瓜', 'vod_play_url': f'詳情頁加載失敗${ids[0] if ids else ""}'}]}

    def searchContent(self, key, quick, pg="1"):
        try:
            url = self._join(f"/search/{key}/{pg}") if pg != "1" else self._join(f"/search/{key}/")
            response = requests.get(url, headers=self.headers, proxies=self.proxies, timeout=15)
            
            if response.status_code != 200:
                return {'list': [], 'page': pg}
                
            data = self.getpq(response.text)
            videos = self.getlist(data('#archive article a, #index article a'))
            return {'list': videos, 'page': pg}
            
        except Exception as e:
            print(f"searchContent error: {e}")
            return {'list': [], 'page': pg}

    def playerContent(self, flag, id, vipFlags):
        url = id
        p = 1
        if self.isVideoFormat(url):
            # m3u8/mp4 direct play; when using proxy setting, wrap to proxy for m3u8
            if '.m3u8' in url:
                url = self.proxy(url)
            p = 0
        self.log(f"播放請求: parse={p}, url={url}")
        print(f"播放請求: parse={p}, url={url}")
        return {'parse': p, 'url': url, 'header': self.headers}

    def localProxy(self, param):
        if param.get('type') == 'img':
            return self._load_pic(param.get('url', ''))
        elif param.get('type') == 'm3u8':return self.m3Proxy(param['url'])
        else:return self.tsProxy(param['url'])

    def proxy(self, data, type='m3u8'):
        if data and len(self.proxies):return f"{self.getProxyUrl()}&url={quote(self.e64(data), safe='')}&type={type}"
        else:return data

    def m3Proxy(self, url):
        res = requests.get(self.d64(url), headers=self.headers, proxies=self.proxies, timeout=15)
        res.raise_for_status()
        # 依重新導向後的清單位置解析子清單、分段及 URI 屬性。
        def rewrite(uri, playlist=False):
            absolute = urljoin(res.url, uri)
            if not absolute.startswith(('https://', 'http://')):
                return uri
            nested = playlist or urlparse(absolute).path.lower().endswith('.m3u8')
            return self.proxy(absolute, 'm3u8' if nested else 'ts')

        lines = []
        variant = False
        for line in res.content.decode('utf-8-sig').splitlines():
            line = line.strip()
            if line.startswith('#'):
                if line.startswith('#EXT-X-STREAM-INF:'):
                    variant = True
                playlist = line.startswith(('#EXT-X-MEDIA:', '#EXT-X-I-FRAME-STREAM-INF:'))
                line = re.sub(r'\bURI="([^"]+)"', lambda m: 'URI="' + rewrite(m[1], playlist) + '"', line)
            elif line:
                line = rewrite(line, variant)
                variant = False
            lines.append(line)
        return [200, 'application/vnd.apple.mpegurl', '\n'.join(lines)]

    def tsProxy(self, url):
        res = requests.get(self.d64(url), headers=self.headers, proxies=self.proxies, timeout=15)
        return [res.status_code, res.headers.get('Content-Type', 'video/mp2t'), res.content]

    def e64(self, text):
        try:
            text_bytes = text.encode('utf-8')
            encoded_bytes = b64encode(text_bytes)
            return encoded_bytes.decode('utf-8')
        except Exception as e:
            print(f"Base64編碼錯誤: {str(e)}")
            return ""

    def d64(self, encoded_text):
        try:
            encoded_bytes = encoded_text.encode('utf-8')
            decoded_bytes = b64decode(encoded_bytes)
            return decoded_bytes.decode('utf-8')
        except Exception as e:
            print(f"Base64解碼錯誤: {str(e)}")
            return ""

    def get_working_host(self):
        """Get working host from known dynamic URLs"""
        # Known working URLs from the dynamic gateway
        dynamic_urls = [
            'https://chain.mzfxqlpwu.cc/',
            'https://all.mzfxqlpwu.cc/', 
            'https://911bl.com'
        ]
        
        # Test each URL to find a working one
        for url in dynamic_urls:
            try:
                response = requests.get(url, headers=self.headers, proxies=self.proxies, timeout=10)
                if response.status_code == 200:
                    # Verify it has the expected content structure
                    data = self.getpq(response.text)
                    articles = data('#index article a')
                    if len(articles) > 0:
                        self.log(f"選用可用站點: {url}")
                        print(f"選用可用站點: {url}")
                        return url
            except Exception as e:
                continue
        
        # Fallback to first URL if none work (better than crashing)
        self.log(f"未檢測到可用站點，回退: {dynamic_urls[0]}")
        print(f"未檢測到可用站點，回退: {dynamic_urls[0]}")
        return dynamic_urls[0]


    def getlist(self, data, tid=''):
        videos = []
        l = '/mrdg' in tid
        for k in data.items():
            a = k.attr('href')
            b = k('h2').text()
            # Some pages might not include datePublished; use a fallback
            c = k('span[itemprop="datePublished"]').text() or k('.post-meta, .entry-meta, time').text()
            if a and b:
                videos.append({
                    'vod_id': f"{a}{'@folder' if l else ''}",
                    'vod_name': b.replace('\n', ' '),
                    'vod_pic': self.getimg(k('script').text(), k.outer_html()),
                    'vod_remarks': c or '',
                    'vod_tag': 'folder' if l else '',
                    'style': {"type": "rect", "ratio": 1.33}
                })
        return videos

    def getfod(self, id):
        url = self._join(id)
        data = self.getpq(requests.get(url, headers=self.headers, proxies=self.proxies).text)
        vdata=data('.post-content[itemprop="articleBody"]')
        r=['.txt-apps','.line','blockquote','.tags','.content-tabs']
        for i in r:vdata.remove(i)
        p=vdata('p')
        videos=[]
        for i,x in enumerate(vdata('h2').items()):
            c=i*2
            videos.append({
                'vod_id': p.eq(c)('a').attr('href'),
                'vod_name': p.eq(c).text(),
                'vod_pic': self._proc_url(p.eq(c+1)('img').attr('data-xkrkllgl')),
                'vod_remarks':x.text()
                })
        return videos

    def _pic_proxy(self):
        base = self.getProxyUrl()
        if 'siteKey=' not in base:
            base += ('&' if '?' in base else '?') + 'siteKey=' + quote('911爆料网_2', safe='')
        return base

    @staticmethod
    def _image_response(data):
        if not data:
            return [502, 'text/plain', b'Empty cover']
        for signature, mime in ((b'\xff\xd8\xff', 'image/jpeg'), (b'\x89PNG', 'image/png'),
                                (b'GIF8', 'image/gif'), (b'RIFF', 'image/webp')):
            if data.startswith(signature) and (signature != b'RIFF' or data[8:12] == b'WEBP'):
                return [200, mime, data]
        return [502, 'text/plain', b'Invalid cover']

    def getimg(self, text, html_content=''):
        # 先取卡片指定的封面，略過站台圖示與延遲載入的預設圖。
        source = unescape((text or '') + '\n' + (html_content or '')).replace('\\/', '/')
        for pattern in (r'(?:[a-z]-(?:bg|image)-loader-url|data-original|data-src)\s*=\s*["\x27]([^"\x27]+)',
                        r'loadBannerDirect\s*\(\s*["\x27]([^"\x27]+)'):
            match = re.search(pattern, source, re.I)
            if match:
                return self._proc_url(match.group(1))
        return ''

    def _proc_url(self, url):
        if not url:
            return ''
        full = urljoin(self.host + '/', url)
        return self._pic_proxy() + '&type=img&url=' + quote(full, safe='')

    def _load_pic(self, url):
        try:
            if not url.startswith(('http://', 'https://')):
                url = self.d64(url)
                match = re.search(r"loadBannerDirect\('([^']+)'", url)
                if match:
                    url = match.group(1)
            res = requests.get(url, headers=self.headers, proxies=self.proxies, timeout=10)
            res.raise_for_status()
            data = res.content
            if not data.startswith((b'\xff\xd8', b'\x89PNG', b'GIF8', b'RIFF')):
                data = self.aesimg(data)
            return self._image_response(data)
        except (requests.RequestException, ValueError, TypeError):
            return [502, 'text/plain', b'Cover unavailable']

    def aesimg(self, word):
        key = b'f5d965df75336270'
        iv = b'97b60394abc2fbe1'
        cipher = AES.new(key, AES.MODE_CBC, iv)
        decrypted = unpad(cipher.decrypt(word), AES.block_size)
        return decrypted

    def getpq(self, data):
        try:
            return pq(data)
        except Exception as e:
            print(f"{str(e)}")
            return pq(data.encode('utf-8'))
