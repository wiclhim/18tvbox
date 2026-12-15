# -*- coding: utf-8 -*-
"""九個區，供 OK 影視單檔載入。保留原站卡片網址與舊收藏編號。"""
import re
import time
from urllib.parse import parse_qs, quote, unquote, urljoin, urlsplit

import requests
from lxml import etree

try:
    from base.spider import Spider as BaseSpider
except ImportError:
    class BaseSpider:
        pass


class Spider(BaseSpider):
    DOMAIN = '618013.xyz'
    CATEGORIES = (
        ('13', '香蕉精品'), ('1', '全部視頻'), ('22', '制服誘惑'),
        ('6', '國產視頻'), ('8', '清純少女'), ('9', '辣妹大奶'),
        ('10', '女同專屬'), ('11', '素人出演'), ('12', '角色扮演'),
        ('20', '人妻熟女'), ('23', '日韓劇情'), ('21', '經典倫理'),
        ('7', '成人動漫'), ('14', '精品二區'), ('40', '精品三區'),
        ('53', '動漫中字'), ('52', '日本無碼'), ('33', '中文字幕'),
        ('44', '國產傳媒'), ('32', '國產自拍'),
    )

    def getName(self):
        return '九個區'

    def init(self, extend=''):
        self.host = 'https://' + self.DOMAIN
        self.api_host = 'https://h5.xxoo475.org'
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Referer': self.host + '/',
        }
        self._recent = None
        self._cards = {}

    def isVideoFormat(self, url):
        return bool(re.search(r'\.(?:mp4|m3u8)(?:[?#]|$)', str(url or ''), re.I))

    def manualVideoCheck(self):
        return False

    def homeContent(self, filter):
        return {'class': [{'type_id': self.DOMAIN + '_' + k, 'type_name': v}
                          for k, v in self.CATEGORIES],
                'list': self.homeVideoContent()['list']}

    def homeVideoContent(self):
        # 根目錄只有載入腳本，直接使用有封面與影片連結的精品分類。
        return {'list': self.categoryContent(self.DOMAIN + '_13', 1, False, {})['list']}

    def categoryContent(self, tid, pg, filter, extend):
        category = str(tid).split('_')[-1]
        if category not in dict(self.CATEGORIES):
            return {'list': []}
        page = max(1, int(pg or 1))
        path = '/index.php/vod/type/id/' + category
        if page > 1:
            path += '/page/' + str(page)
        return self._listing(path + '.html', page)

    def searchContent(self, key, quick, pg='1'):
        if not str(key or '').strip():
            return {'list': []}
        page = max(1, int(pg or 1))
        term = quote(str(key).strip(), safe='')
        path = f'/index.php/vod/search.html?wd={term}&page={page}'
        return self._listing(path, page)

    def _listing(self, path, page):
        if self._recent and self._recent[0] == path and time.monotonic() - self._recent[1] < 30:
            return self._recent[2]
        empty = {'page': page, 'pagecount': page, 'list': []}
        try:
            response = requests.get(self.host + path, headers=self.headers, timeout=(4, 7))
            if response.status_code != 200:
                return empty
            doc = etree.HTML(response.content.decode('utf-8', 'replace'))
        except (requests.RequestException, ValueError):
            return empty
        if doc is None:
            return empty
        items = []
        seen = set()
        for element in doc.xpath('//a[@href and contains(concat(" ", normalize-space(@class), " "), " vodbox ")]'):
            item = self._extract_video(element)
            if not item or item['vod_id'] in seen:
                continue
            seen.add(item['vod_id'])
            items.append(item)
        pages = [int(p) for p in re.findall(r'/page/(\d+)', ' '.join(doc.xpath('//div[@class="mypage"]//a/@href')))]
        last = max([page] + pages) if pages else page + int(len(items) >= 20)
        result = {'list': items, 'page': page, 'pagecount': last, 'limit': len(items) or 20,
                  'total': last * (len(items) or 20)}
        if items:
            self._recent = (path, time.monotonic(), result)
            self._cards = {item['vod_id']: item for item in items}
        return result

    def _url(self, value):
        value = value.strip() if isinstance(value, str) else ""
        if not value:
            return ''
        try:
            url = urljoin(self.host + '/', value)
            parsed = urlsplit(url)
            if parsed.scheme == 'https' and parsed.hostname and parsed.username is None:
                return url
        except ValueError:
            pass
        return ''

    def _extract_video(self, element):
        link = self._url(element.get('href'))
        if not link.startswith(self.host + '/html/'):
            return None
        params = parse_qs(urlsplit(link).query)
        if not params.get('v') and not params.get('m', [''])[0].isdigit():
            return None
        labels = element.xpath('.//p[contains(@class,"km-script")]')
        if labels:
            text = ''.join(labels[0].itertext()).strip()
            title = ''.join(chr(ord(char) ^ 128) for char in text)
        else:
            title = element.xpath('string((.//p|.//h3|.//h4)[1])').strip() or element.get('title', '')
        if not title:
            return None
        images = element.xpath('.//img')
        image = images[0] if images else {}
        pic = ''
        for raw in (image.get('data-original'), image.get('data-src'), params.get('b', [''])[0], image.get('src')):
            pic = self._url(raw)
            if pic:
                break
        # 直接連結沒有數字 m。保留原路徑和查詢字串，避免隨機編號和 TVBox 的 $、# 分隔符。
        token = 'page_' + quote(link[len(self.host):], safe='')
        return {'vod_id': token, 'vod_name': title, 'vod_pic': pic, 'vod_remarks': ''}

    def _source(self, token):
        if token.startswith('page_'):
            link = self._url(unquote(token[5:]))
        elif token.startswith('special_') and token.count('_') >= 3:
            link = self._url(unquote(token.split('_', 3)[3]))
        elif token.startswith(self.host + '/html/'):
            link = token
        else:
            # 舊版收藏有純數字、網域_編號與網域_分類_編號三種。
            parts = token.split('_')
            if len(parts) in (2, 3) and parts[0] == self.DOMAIN:
                token = parts[-1]
            return ('', {'m': [token]}) if token.isdigit() else ('', {})
        if not link.startswith(self.host + '/html/'):
            return '', {}
        params = parse_qs(urlsplit(link).query)
        if not params.get('v') and not params.get('m', [''])[0].isdigit():
            return '', {}
        return link, params

    def detailContent(self, ids):
        if not ids:
            return {'list': []}
        token = str(ids[0])
        link, params = self._source(token)
        if not params:
            return {'list': []}
        card = dict(self._cards.get(token, {}))
        card.setdefault('vod_name', self.getName() + ' ' + params.get('m', [''])[0])
        card.setdefault('vod_pic', self._url(params.get('b', [''])[0]))
        # 收藏中的舊完整網址可能包含 TVBox 的分隔符。
        if link and not token.startswith('page_'):
            token = 'page_' + quote(link[len(self.host):], safe='')
        card.update(vod_id=token, vod_play_from=self.getName(), vod_play_url='播放$' + token)
        return {'list': [card]}

    def playerContent(self, flag, id, vipFlags):
        page, params = self._source(str(id or ''))
        empty = {'parse': 0, 'playUrl': '', 'url': ''}
        direct = self._url(params.get('v', [''])[0])
        if direct and self.isVideoFormat(direct):
            return {'parse': 0, 'playUrl': '', 'url': direct}
        number = params.get('m', [''])[0]
        if not number.isdigit():
            return empty
        try:
            response = requests.get(self.api_host + '/api/v2/vod/reqplay/' + number,
                                    headers=self.headers, timeout=(4, 6))
            if response.status_code == 200:
                payload = response.json()
                data = payload.get('data') or {}
                key = 'httpurl_preview' if str(payload.get('retcode')) == '3' else 'httpurl'
                url = self._url(data.get(key))
                return {'parse': 0, 'playUrl': '', 'url': url}
            if response.status_code not in (502, 503, 504):
                return empty
        except requests.Timeout:
            pass
        except (requests.RequestException, ValueError, AttributeError):
            return empty
        # 暫時逾時只回傳該張卡片的實際頁面，不猜測網址或重試受限的回應。
        return {'parse': 1, 'playUrl': '', 'url': page} if page else empty
