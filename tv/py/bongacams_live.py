# -*- coding: utf-8 -*-
"""BongaCams public live rooms and their current HLS playlists."""
import time
from urllib.parse import quote, unquote, urljoin

import requests
from lxml import etree

try:
    from base.spider import Spider as BaseSpider
except ImportError:
    class BaseSpider:
        pass


class Spider(BaseSpider):
    HOST = 'https://cn.bongacams.com'
    CATEGORIES = (('all', '全部直播'), ('female', '女主播'), ('male', '男主播'))

    def init(self, extend=''):
        self._recent_rooms = None
        self.session = requests.Session()
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 Chrome/124.0.0.0 Mobile Safari/537.36',
            'Referer': self.HOST + '/',
        }
        self.session.headers.update(self.headers)

    def getName(self):
        return 'BongaCams 直播'

    def isVideoFormat(self, url):
        return '.m3u8' in str(url or '')

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.session.close()

    def _rooms(self):
        # 同一次開啟頻道時，首頁、分類、詳情和播放共用同一批直播房間。
        if self._recent_rooms and time.monotonic() - self._recent_rooms[0] < 20:
            return self._recent_rooms[1]
        try:
            response = self.session.get(self.HOST + '/', timeout=(4, 7))
            if response.status_code in (502, 503, 504):
                response = self.session.get(self.HOST + '/', timeout=(4, 7))
            if response.status_code != 200:
                return []
        except requests.RequestException:
            return []
        root = etree.HTML(response.content.decode('utf-8', 'replace'))
        if root is None:
            return []
        rooms = []
        seen = set()
        for link in root.xpath('//a[@data-esid and @data-chathost and @href]'):
            room_url = urljoin(self.HOST, link.get('href', ''))
            esid = link.get('data-esid', '').strip()
            chathost = link.get('data-chathost', '').strip()
            images = link.xpath('.//img')
            image = images[0] if images else {}
            pic = image.get('data-original') or image.get('data-src') or image.get('src')
            name = link.get('data-name', '').strip() or image.get('alt', '').strip() or chathost
            if not esid or not chathost or room_url in seen:
                continue
            seen.add(room_url)
            rooms.append({
                'url': room_url,
                'esid': esid,
                'chathost': chathost,
                'name': name,
                'pic': urljoin(self.HOST, pic) if pic else '',
                'gender': link.get('data-gender', ''),
                'quality': link.get('data-vq', ''),
            })
        if rooms:
            self._recent_rooms = (time.monotonic(), rooms)
        return rooms

    @staticmethod
    def _id(room):
        # 房間網址已足以對應目前的直播。不要把會被播放器解讀的 | 放進選集。
        return 'room_' + quote(room['url'], safe='')

    @staticmethod
    def _split_id(vod_id):
        if str(vod_id).startswith('room_'):
            return [unquote(vod_id[5:]), '', '']
        parts = str(vod_id or '').split('|', 2)
        return parts if len(parts) == 3 else []

    def _list(self, rooms):
        return [{
            'vod_id': self._id(room),
            'vod_name': room['name'],
            'vod_pic': room['pic'],
            'vod_remarks': room['quality'],
        } for room in rooms]

    def homeContent(self, filter):
        rooms = self._rooms()
        genders = {room['gender'] for room in rooms}
        return {
            'class': [{'type_id': key, 'type_name': name} for key, name in self.CATEGORIES
                      if key == 'all' or key in genders],
            'list': self._list(rooms),
        }

    def homeVideoContent(self):
        return {'list': self._list(self._rooms())}

    def categoryContent(self, tid, pg, filter, extend):
        page = max(1, int(pg or 1))
        if page > 1:
            return {'list': [], 'page': page, 'pagecount': 1}
        category = str(tid or 'all')
        rooms = self._rooms()
        if category != 'all':
            rooms = [room for room in rooms if room['gender'] == category]
        videos = self._list(rooms)
        return {'list': videos, 'page': 1, 'pagecount': 1,
                'limit': len(videos), 'total': len(videos)}

    def searchContent(self, key, quick, pg='1'):
        page = max(1, int(pg or 1))
        if page > 1 or not key:
            return {'list': [], 'page': page, 'pagecount': 1}
        name = str(key).casefold()
        videos = self._list([room for room in self._rooms() if name in room['name'].casefold()])
        return {'list': videos, 'page': 1, 'pagecount': 1,
                'limit': len(videos), 'total': len(videos)}

    def detailContent(self, ids):
        parts = self._split_id(ids[0]) if ids else []
        if not parts:
            return {'list': []}
        room_url, _, chathost = parts
        room = next((item for item in self._rooms() if item['url'] == room_url), None)
        if not room:
            return {'list': []}
        vod_id = self._id(room)
        return {'list': [{
            'vod_id': vod_id,
            'vod_name': room['name'] or chathost,
            'vod_pic': room['pic'],
            'vod_content': '直播房間；主播下線後將無法播放。',
            'vod_play_from': '直播',
            'vod_play_url': f'直播${vod_id}',
        }]}

    def playerContent(self, flag, id, vipFlags):
        parts = self._split_id(id)
        if not parts:
            return {'parse': 0, 'url': ''}
        room_url, _, _ = parts
        room = next((item for item in self._rooms() if item['url'] == room_url), None)
        if not room:
            return {'parse': 0, 'url': ''}
        url = f"https://{room['esid']}.bcvcdn.com/hls/stream_{room['chathost']}/playlist.m3u8"
        return {'parse': 0, 'playUrl': '', 'url': url,
                'header': {'User-Agent': self.headers['User-Agent'], 'Referer': room_url}}
