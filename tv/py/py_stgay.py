# coding=utf-8
# !/usr/bin/python
import sys
import requests
from requests import Session
from base.spider import Spider
from pyquery import PyQuery as pq
from urllib.parse import quote, unquote
from Crypto.Cipher import AES
from Crypto.Util.Padding import unpad
sys.path.append('..') 

class Spider(Spider):
    def init(self, extend="{}"):
        self.host = "https://52soutong.com"
        self.headers = {
            'Referer': self.host,
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:144.0) Gecko/20100101 Firefox/144.0'
        }
        self.session = Session()
        self.session.headers.update(self.headers)

    def getName(self):
        pass

    def isVideoFormat(self, url):
        pass

    def manualVideoCheck(self):
        pass

    def destroy(self):
        pass

    def homeContent(self, filter):
        rsp = self.getpq('all/play')
        CLASSES = []
        for a in rsp('#app-nav a.app-nav-item').items():
            href = a.attr('href')
            if href and '/videos/' in href:
                CLASSES.append({
                'type_name': a.text().strip(),
                'type_id': href.rstrip('/').split('/')[-1]
            })
        filter = []
        for a in rsp('.dx-line-tab-item a').items():
            href = a.attr('href').rstrip('/').split('/')[-1]
            if href != 'play':
                filter.append({
                    'n': a.text().strip(),
                    'v': href
                })
        return {
            'class': CLASSES,
            'filters': {'play': [{'key': 'tag', 'value': filter}]}
        }

    def homeVideoContent(self):
        try:
            return {'list': self.categoryContent('play', '1', False, {}).get('list', [])}
        except Exception:
            return {'list': []}

    def _t(self, text):
        # 站方標題是 UTF-8 被誤讀為 latin-1，轉回來；轉不回來就原樣用
        try:
            return (text or '').encode('latin-1').decode('utf-8').strip()
        except Exception:
            return (text or '').strip()

    def _fetch_playback_url(self, vid):
        # 站方已改走 POST 取流：POST /videos/{數字id}/playback -> streams.main（簽名 m3u8）
        try:
            r = self.session.post(
                f'{self.host}/videos/{vid}/playback', json={},
                headers={'Content-Type': 'application/json', 'Accept': 'application/json'},
                timeout=15)
            data = r.json()
            if data.get('code') == 200:
                streams = (data.get('data') or {}).get('streams') or {}
                return streams.get('main') or streams.get('preview') or ''
        except Exception as e:
            print(f"playback POST 失敗: {e}")
        return ''

    def categoryContent(self, tid, pg, filter, extend):
        type = 'all' if tid == 'play' else 'category'
        tag = extend["tag"] if 'tag' in extend else tid
        rsp = self.getpq(f'{type}/{tag}/{pg}')
        videos = []
        for item in rsp('.video-item').items():
            title_link = item.find('a.line-clamp-1')
            href = title_link.attr('href')
            text = title_link.text().strip()
            img_src = item.find('img').attr('data-src')
            duration = item.find('.flex.justify-end .text-white').text().strip()
            videos.append({
                "vod_id": href.rstrip('/').split('/')[-1],
                "vod_name": text,
                "vod_pic": f"{self._pic_proxy()}&type=img&url={quote(img_src)}",
                "vod_remarks": duration
            })
        pager = rsp('ul.pager.dx-pager')
        limit = int(pager.attr('data-rec-per-page'))
        total = int(pager.attr('data-rec-total'))
        return {
            "list": videos,
            "page": pg,
            "pagecount": (total + limit - 1) // limit,
            "limit": limit,
            "total": total
        }

    def detailContent(self, array):
        rsp = self.getpq(array[0])
        if rsp is None:
            return {'list': [{'vod_id': array[0], 'vod_play_from': '搜同社區', 'vod_play_url': f"正片${array[0]}"}]}
        mse_div = rsp('#mse')
        # 數字 id（data-video / data-playback-id）才是取流用的編號；
        # 站方已改走 POST /videos/{id}/playback，data-url 現在是空的
        vid = mse_div.attr('data-video') or mse_div.attr('data-playback-id') or ''
        pic = mse_div.attr('data-poster')
        # 播放連結只放數字 id，playerContent 播放時才 POST 取新簽名 m3u8（簽名有時效）
        play_id = vid if vid else (mse_div.attr('data-url') or '')
        vod = {
            "vod_id": array[0],
            "vod_name": self._t(rsp('h1.dx-title').text()),
            "vod_pic": f"{self._pic_proxy()}&type=img&url={quote(pic)}",
            'vod_play_from': '搜同社區',
            'vod_play_url': f"正片${play_id}"
        }
        return {'list': [vod]}

    def searchContent(self, key, quick, pg="1"):
        rsp = self.getpq(f'search/{quote(key)}/{pg}')
        videos = []
        for item in rsp('.video-item').items():
            title_link = item.find('a.line-clamp-1')
            href = title_link.attr('href')
            text = self._t(title_link.text())
            img_src = item.find('img').attr('data-src')
            duration = item.find('.flex.justify-end .text-white').text().strip()
            videos.append({
                "vod_id": href.rstrip('/').split('/')[-1],
                "vod_name": text,
                "vod_pic": f"{self._pic_proxy()}&type=img&url={quote(img_src)}",
                "vod_remarks": duration
            })
        pager = rsp('ul.pager.dx-pager')
        limit = int(pager.attr('data-rec-per-page'))
        total = int(pager.attr('data-rec-total'))
        return {
            "list": videos,
            "page": pg,
            "pagecount": (total + limit - 1) // limit,
            "limit": limit,
            "total": total
        }

    def playerContent(self, flag, id, vipFlags):
        url = unquote(id) if id else ''
        # 已經是直連媒體就直接播
        if url and ('.m3u8' in url or '.mp4' in url):
            return {
                "url": url,
                "parse": '0',
                "contentType": '',
                "header": self.headers
            }
        # 數字 id：播放時才 POST 取新簽名 m3u8
        vid = (url or '').strip()
        if vid.isdigit():
            play = self._fetch_playback_url(vid)
            if play:
                return {
                    "url": play,
                    "parse": '0',
                    "contentType": '',
                    "header": self.headers
                }
        # 兜底：當成詳情頁再抓一次數字 id
        try:
            if vid.startswith('http'):
                html = self.session.get(vid, timeout=10).text
                rsp = pq(html.encode('utf-8'))
            else:
                rsp = self.getpq(vid)
            vid2 = rsp('#mse').attr('data-video') or rsp('#mse').attr('data-playback-id') or ''
            if vid2 and vid2.isdigit():
                play = self._fetch_playback_url(vid2)
                if play:
                    return {
                        "url": play,
                        "parse": '0',
                        "contentType": '',
                        "header": self.headers
                    }
        except Exception as e:
            print(f"playerContent 兜底失敗: {e}")
        return {
            "url": url,
            "parse": '1',
            "contentType": '',
            "header": self.headers
        }

    def _pic_proxy(self):
        base = self.getProxyUrl()
        if 'siteKey=' not in base:
            base += ('&' if '?' in base else '?') + 'siteKey=' + quote('py_stgay.py/嗷', safe='')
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

    def localProxy(self, param):
        if param['type'] == 'img':
            content = self.decrypt_img(unquote(param['url']))
            return self._image_response(content)

    def getpq(self, path):
        try:
            rsp = self.session.get(f'{self.host}/videos/{path}', timeout=5).text
            return pq(rsp.encode('utf-8'))
        except Exception as e:
            print(f"請求失敗: , {str(e)}")
            return None
    
    def decrypt_img(self, url):
        key_str = 'f5d965df75336270'
        iv_str = '97b60394abc2fbe1'
        key = key_str.encode('utf-8')
        iv = iv_str.encode('utf-8')
        encrypted_bytes = self.session.get(url, timeout=5).content
        cipher = AES.new(key, AES.MODE_CBC, iv)
        decrypted_bytes = cipher.decrypt(encrypted_bytes)
        final_data = unpad(decrypted_bytes, AES.block_size)
        return final_data
