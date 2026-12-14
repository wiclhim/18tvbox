# -*- coding: utf-8 -*-
# by @嗷嗚
import colorsys
import json
import random
import re
from html import unescape
import sys
import threading
import time
import requests
from Crypto.Cipher import AES
from Crypto.Util.Padding import unpad
from pyquery import PyQuery as pq
from base64 import b64decode, b64encode
from urllib.parse import urlparse, quote, unquote, urljoin
sys.path.append('..')
from base.spider import Spider


class Spider(Spider):

    def init(self, extend="{}"):
        self.domin='https://cg51.com'
        self.proxies = {}
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/134.0.0.0 Safari/537.36',
            'sec-ch-ua': '"Not/A)Brand";v="8", "Chromium";v="134", "Google Chrome";v="134"',
            'Accept-Language': 'zh-CN,zh;q=0.9'
        }
        self.host = self.get_working_host()
        self.headers.update({'Origin': self.host, 'Referer': f"{self.host}/"})

    def getName(self):
        return '51吸瓜'

    def isVideoFormat(self, url):
        return urlparse(url or "").path.lower().endswith((".m3u8", ".mp4", ".ts", ".flv"))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        pass

    def homeContent(self, filter):
        data=pq(requests.get(self.host, headers=self.headers,proxies=self.proxies, timeout=12).content)
        result = {}
        classes = []
        for k in list(data('.navbar-nav.mr-auto').children('li').items())[1:-3]:
            if k('ul'):
                for j in k('ul li').items():
                    classes.append({
                        'type_name': j('a').text(),
                        'type_id': j('a').attr('href').strip(),
                    })
            else:
                classes.append({
                    'type_name': k('a').text(),
                    'type_id': k('a').attr('href').strip(),
                })
        result['class'] = classes
        result['list'] = self.getlist(data('#index article a'))
        return result

    def homeVideoContent(self):
        return {'list': self.homeContent(False).get('list', [])}

    def categoryContent(self, tid, pg, filter, extend):
        if '@folder' in tid:
            id=tid.replace('@folder','')
            videos=self.getfod(id)
        else:
            base = urljoin(self.host + '/', tid).rstrip('/')
            url = f"{base}/{pg}/" if int(pg or 1) > 1 else base + '/'
            data = pq(requests.get(url, headers=self.headers, proxies=self.proxies, timeout=12).content)
            videos=self.getlist(data('#archive article a'),tid)
        result = {}
        result['list'] = videos
        result['page'] = pg
        result['pagecount'] = 1 if '@folder' in tid else 99999
        result['limit'] = 90
        result['total'] = 999999
        return result

    def detailContent(self, ids):
        url=ids[0] if ids[0].startswith("http") else f"{self.host}{ids[0]}"
        data=pq(requests.get(url, headers=self.headers,proxies=self.proxies, timeout=12).content)
        vod = {'vod_play_from': '51吸瓜'}
        did = data('script[data-api]').attr('data-api')
        try:
            clist = []
            if data('.tags .keywords a'):
                for k in data('.tags .keywords a').items():
                    title = k.text()
                    href = k.attr('href')
                    clist.append('[a=cr:' + json.dumps({'id': href, 'name': title}) + '/]' + title + '[/a]')
            vod['vod_content'] = ' '.join(clist)
        except:
            vod['vod_content'] = data('.post-title').text()
        try:
            plist=[]
            if data('.dplayer'):
                for c, k in enumerate(data('.dplayer').items(), start=1):
                    config = json.loads(k.attr('data-config'))
                    plist.append(f"視頻{c}${did}_dm_{config['video']['url']}")
            vod['vod_play_url']='#'.join(plist)
        except:
            vod['vod_play_url']=f"可能沒有視頻${url}"
        return {'list':[vod]}

    def searchContent(self, key, quick, pg="1"):
        data=pq(requests.get(f"{self.host}/search/{key}/{pg}", headers=self.headers,proxies=self.proxies, timeout=12).content)
        return {'list':self.getlist(data('#archive article a')),'page':pg}

    def playerContent(self, flag, id, vipFlags):
        if '_dm_' not in id:
            return {'parse': 1, 'url': id, 'header': self.headers}
        did, pid = id.split('_dm_', 1)
        p=0 if re.search(r'\.(m3u8|mp4|flv|ts|mkv|mov|avi|webm)', pid) else 1
        if not p and did not in ('', 'None') and '.m3u8' in pid:
            pid=f"{self.getProxyUrl()}&pdid={quote(id)}&type=m3u8"
        return  {'parse': p, 'url': pid, 'header': self.headers}

    def localProxy(self, param):
        try:
            xtype=param.get('type','')
            if 'm3u8' in xtype:
                value = param['pdid']
                if '_dm_http' not in value:
                    value = unquote(value)
                path, url = value.split('_dm_', 1)
                res = requests.get(url, headers=self.headers, proxies=self.proxies, timeout=10)
                res.raise_for_status()
                lines = res.content.decode('utf-8-sig').splitlines()
                times = 0.0
                for i, line in enumerate(lines):
                    if line.startswith('#EXTINF:'):
                        times += float(line.split(':', 1)[1].split(',', 1)[0])
                    if line.startswith('#'):
                        lines[i] = re.sub(r'\bURI="([^"]+)"', lambda m: 'URI="' + urljoin(res.url, m[1]) + '"', line)
                    elif line.strip():
                        lines[i] = urljoin(res.url, line.strip())
                if times:
                    threading.Thread(target=self.some_background_task, args=(path, int(times)), daemon=True).start()
                return [200, 'application/vnd.apple.mpegurl', '\n'.join(lines)]
            elif 'xdm' in xtype:
                url=f"{self.host}{unquote(param['path'])}"
                res = requests.get(url, headers=self.headers, proxies=self.proxies, timeout=10).json()
                dms=[]
                for k in res:
                    text=k.get('text')
                    children=k.get('children')
                    if text:dms.append(text.strip())
                    if children:
                        for j in children:
                            ctext=j.get('text')
                            if ctext:
                                ctext=ctext.strip()
                                if "@" in ctext:
                                    dms.append(ctext.split(' ',1)[-1].strip())
                                else:
                                    dms.append(ctext)
                return self.xml(dms,int(param['times']))
            return self._load_pic(param.get('url', ''))
        except Exception as e:
            print(e)
            return [500, 'text/html', '']

    def some_background_task(self,path,times):
        try:
            time.sleep(1)
            purl=f"{self.getProxyUrl()}&path={quote(path)}&times={times}&type=xdm"
            self.fetch(f"http://127.0.0.1:9978/action?do=refresh&type=danmaku&path={quote(purl)}")
        except Exception as e:
            print(e)

    def xml(self, dms,times):
        try:
            tsrt=f'共有{len(dms)}條彈幕來襲！！！'
            danmustr = f'<?xml version="1.0" encoding="UTF-8"?>\n<i>\n\t<chatserver>chat.xtdm.com</chatserver>\n\t<chatid>88888888</chatid>\n\t<mission>0</mission>\n\t<maxlimit>99999</maxlimit>\n\t<state>0</state>\n\t<real_name>0</real_name>\n\t<source>k-v</source>\n'
            danmustr += f'\t<d p="0,5,25,16711680,0">{tsrt}</d>\n'
            for i in range(len(dms)):
                base_time = (i / len(dms)) * times
                dm0 = base_time + random.uniform(-3, 3)
                dm0 = round(max(0, min(dm0, times)), 1)
                dm2 = self.get_color()
                dm4 = re.sub(r'[<>&\u0000\b]', '', dms[i])
                tempdata = f'\t<d p="{dm0},1,25,{dm2},0">{dm4}</d>\n'
                danmustr += tempdata
            danmustr += '</i>'
            return [200, "text/xml", danmustr]
        except Exception as e:
            print(e)
            return [500, 'text/html', '']

    def get_color(self):
        # 10% 概率隨機顏色, 90% 概率白色
        if random.random() < 0.1:
            h = random.random()
            s = random.uniform(0.7, 1.0)
            v = random.uniform(0.8, 1.0)
            r, g, b = colorsys.hsv_to_rgb(h, s, v)
            r = int(r * 255)
            g = int(g * 255)
            b = int(b * 255)
            decimal_color = (r << 16) + (g << 8) + b
            return str(decimal_color)
        else:
            return '16777215'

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
        # 發布頁會輪替站點，僅採用有文章清單的 HTTPS 入口。
        candidates = []
        try:
            page = requests.get(self.domin, headers=self.headers, proxies=self.proxies, timeout=6)
            page.raise_for_status()
            for link in pq(page.content)('a[href]').items():
                target = urlparse(link.attr('href'))
                if target.scheme == 'https' and target.hostname and not target.username:
                    candidates.append('https://' + target.hostname)
                    if len(candidates) == 4:
                        break
        except (requests.RequestException, ValueError):
            pass
        candidates += ['https://51cg1.com']
        for origin in dict.fromkeys(candidates):
            try:
                res = requests.get(origin, headers=self.headers, proxies=self.proxies, timeout=5)
                if res.ok and res.url.startswith('https://') and pq(res.content)('article h2'):
                    return urljoin(res.url, '/').rstrip('/')
            except (requests.RequestException, ValueError):
                continue
        return candidates[-1]

    def getfod(self, id):
        url = urljoin(self.host + '/', id)
        data = pq(requests.get(url, headers=self.headers, proxies=self.proxies, timeout=12).content)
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

    def getlist(self,data,tid=''):
        videos = []
        l='/mrdg' in tid
        for k in data.items():
            a=k.attr('href')
            b=k('h2').text()
            c=k('span[itemprop="datePublished"]').text() or k('.post-meta, .entry-meta, time').text()
            if a and b:
                videos.append({
                    'vod_id': f"{a}{'@folder' if l else ''}",
                    'vod_name': b.replace('\n', ' '),
                    'vod_pic': self.getimg(k('script').text(), k.outer_html()),
                    'vod_remarks': c,
                    'vod_tag':'folder' if l else '',
                    'style': {"type": "rect", "ratio": 1.33}
                })
        return videos

    def _pic_proxy(self):
        base = self.getProxyUrl()
        if 'siteKey=' not in base:
            base += ('&' if '?' in base else '?') + 'siteKey=' + quote('51吸瓜', safe='')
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