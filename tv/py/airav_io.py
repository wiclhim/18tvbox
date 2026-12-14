# -*- coding: utf-8 -*-
"""AirAV listing and fresh HLS URL for TVBox."""
import re
from urllib.parse import quote, urljoin

import requests
from bs4 import BeautifulSoup

try:
    from base.spider import Spider as BaseSpider
except ImportError:
    class BaseSpider:
        pass


class Spider(BaseSpider):
    HOST = 'https://airav.io'
    CATEGORIES = (
        ('1', '最新上市'), ('2', '發行日'), ('3', '今日熱門'),
        ('4', '本週熱門'), ('5', '本月熱門'), ('6', '總排行'),
    )

    def init(self, extend=''):
        self.session = requests.Session()
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 Chrome/124 Mobile Safari/537.36',
            'Referer': self.HOST + '/',
        }
        self.session.headers.update(self.headers)

    def getName(self):
        return 'AirAV'

    def isVideoFormat(self, url):
        return '.m3u8' in str(url or '')

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.session.close()

    def _get(self, url):
        try:
            response = self.session.get(url, timeout=15)
            return response.content.decode('utf-8', 'replace') if response.status_code == 200 else ''
        except requests.RequestException:
            return ''

    def _list(self, html):
        soup = BeautifulSoup(html or '', 'html.parser')
        out = []
        seen = set()
        for card in soup.select('.oneVideo'):
            link = card.select_one('a[href*="/video?hid="]')
            image = card.select_one('img')
            if not link:
                continue
            url = urljoin(self.HOST, link.get('href', ''))
            pic = (image.get('data-src') or image.get('src')) if image else ''
            title = (image.get('alt') if image else '') or link.get('title') or link.get_text(' ', strip=True)
            if not title or url in seen:
                continue
            seen.add(url)
            out.append({'vod_id': url, 'vod_name': title.strip(),
                        'vod_pic': urljoin(self.HOST, pic) if pic else '',
                        'vod_remarks': ''})
        return out

    def homeContent(self, filter):
        return {'class': [{'type_id': k, 'type_name': v} for k, v in self.CATEGORIES],
                'list': self.homeVideoContent()['list']}

    def homeVideoContent(self):
        items = self._list(self._get(self.HOST + '/'))
        if not items:
            return self.categoryContent('1', 1, False, {})
        return {'list': items}

    def categoryContent(self, tid, pg, filter, extend):
        page = max(1, int(pg or 1))
        sort = str(tid or '1')
        if sort not in {k for k, _ in self.CATEGORIES}:
            sort = '1'
        items = self._list(self._get(f'{self.HOST}/list?idx={page}&sort={sort}'))
        return {'list': items, 'page': page, 'pagecount': 9999 if items else page,
                'limit': len(items) or 60, 'total': 0}

    def searchContent(self, key, quick, pg='1'):
        page = max(1, int(pg or 1))
        url = f'{self.HOST}/search_result?kw={quote(str(key or ""))}&idx={page}'
        items = self._list(self._get(url)) if key else []
        return {'list': items, 'page': page, 'pagecount': 9999 if items else page,
                'limit': len(items), 'total': 0}

    def detailContent(self, ids):
        if not ids:
            return {'list': []}
        page_url = urljoin(self.HOST, str(ids[0]))
        html = self._get(page_url)
        if not self._media_url(html):
            return {'list': []}
        soup = BeautifulSoup(html, 'html.parser')
        title = soup.select_one('meta[property="og:title"]')
        image = soup.select_one('meta[property="og:image"]')
        return {'list': [{
            'vod_id': page_url,
            'vod_name': title.get('content', '') if title else '',
            'vod_pic': image.get('content', '') if image else '',
            'vod_play_from': 'AirAV',
            'vod_play_url': '播放$' + page_url,
        }]}

    @staticmethod
    def _media_url(html):
        urls = re.findall(r'https?[^\s"\'<>]+\.m3u8[^\s"\'<>]*', html or '', re.I)
        for raw in urls:
            url = raw.replace('\\/', '/').replace('&amp;', '&')
            if url.startswith('https://') and '/hlsredirect/' in url:
                return url
        return ''

    def playerContent(self, flag, id, vipFlags):
        page_url = urljoin(self.HOST, str(id or ''))
        url = self._media_url(self._get(page_url))
        if not url:
            return {'parse': 0, 'url': ''}
        return {'parse': 0, 'playUrl': '', 'url': url,
                'header': {'User-Agent': self.headers['User-Agent'], 'Referer': page_url}}
