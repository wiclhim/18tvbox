# -*- coding: utf-8 -*-
"""AirAV listing and fresh HLS URL for TVBox."""
import re
import time
from urllib.parse import quote, urljoin

import requests
from lxml import etree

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
        self._recent = {}
        self._last_player = None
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
            response = self.session.get(url, timeout=(4, 7))
        except requests.RequestException:
            return ''
        if response.status_code != 200:
            return ''
        html = response.content.decode('utf-8', 'replace')
        if 'cf_chl_opt' in html or 'cf-challenge' in html:
            return ''
        return html

    def _listing(self, url):
        # OK 影視可能接連呼叫首頁及推薦。只短暫共用解析成功的清單。
        cached = self._recent.get(url)
        if cached and time.monotonic() - cached[0] < 30:
            return cached[1]
        html = self._get(url)
        if not html:
            return []
        items = self._list(html)
        if items:
            if len(self._recent) >= 3:
                self._recent.clear()
            self._recent[url] = (time.monotonic(), items)
        return items

    def _list(self, html):
        root = etree.HTML(html)
        if root is None:
            return []
        out = []
        seen = set()
        for link in root.xpath('//a[contains(@href, "/video?") and contains(@href, "hid=")]'):
            url = urljoin(self.HOST, link.get('href', ''))
            if not url.startswith(self.HOST + '/video?') or url in seen:
                continue
            images = link.xpath('.//img')
            if not images:
                images = link.xpath('ancestor::*[contains(concat(" ", normalize-space(@class), " "), " oneVideo ")][1]//img')
            image = images[0] if images else {}
            pic = image.get('data-original') or image.get('data-src') or image.get('src')
            title = (image.get('alt') or link.get('title') or ''.join(link.itertext())).strip()
            if not title:
                continue
            seen.add(url)
            out.append({'vod_id': url, 'vod_name': title,
                        'vod_pic': urljoin(self.HOST, pic) if pic else '',
                        'vod_remarks': ''})
        return out

    def homeContent(self, filter):
        return {'class': [{'type_id': k, 'type_name': v} for k, v in self.CATEGORIES],
                'list': self.homeVideoContent()['list']}

    def homeVideoContent(self):
        # 首頁與第一分類使用同一個已排序的清單，避免行動版首頁空白。
        return {'list': self.categoryContent('1', 1, False, {})['list']}

    def categoryContent(self, tid, pg, filter, extend):
        page = max(1, int(pg or 1))
        sort = str(tid or '1')
        if sort not in {k for k, _ in self.CATEGORIES}:
            sort = '1'
        items = self._listing(f'{self.HOST}/list?idx={page}&sort={sort}')
        return {'list': items, 'page': page, 'pagecount': 9999 if items else page,
                'limit': len(items) or 60, 'total': 0}

    def searchContent(self, key, quick, pg='1'):
        page = max(1, int(pg or 1))
        url = f'{self.HOST}/search_result?kw={quote(str(key or ""))}&idx={page}'
        items = self._listing(url) if key else []
        return {'list': items, 'page': page, 'pagecount': 9999 if items else page,
                'limit': len(items), 'total': 0}

    def detailContent(self, ids):
        if not ids:
            return {'list': []}
        page_url = urljoin(self.HOST, str(ids[0]))
        if not page_url.startswith(self.HOST + '/video?'):
            return {'list': []}
        html = self._get(page_url)
        media = self._media_url(html)
        if not media:
            return {'list': []}
        self._last_player = (page_url, time.monotonic(), media)
        root = etree.HTML(html)
        if root is None:
            return {'list': []}
        title = root.xpath('string(//meta[@property="og:title"]/@content)')
        image = root.xpath('string(//meta[@property="og:image"]/@content)')
        return {'list': [{
            'vod_id': page_url,
            'vod_name': title or root.xpath('string(//title)'),
            'vod_pic': urljoin(self.HOST, image) if image else '',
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
        if not page_url.startswith(self.HOST + '/video?'):
            return {'parse': 0, 'url': ''}
        cached = self._last_player
        if cached and cached[0] == page_url and time.monotonic() - cached[1] < 15:
            url = cached[2]
        else:
            url = self._media_url(self._get(page_url))
        if not url:
            return {'parse': 0, 'url': ''}
        return {'parse': 0, 'playUrl': '', 'url': url,
                'header': {'User-Agent': self.headers['User-Agent'], 'Referer': page_url}}
