# -*- coding: utf-8 -*-
"""Hanime video listing with fresh quality-specific MP4 URLs."""
from urllib.parse import quote, urljoin

import requests
from bs4 import BeautifulSoup

try:
    from base.spider import Spider as BaseSpider
except ImportError:
    class BaseSpider:
        pass


class Spider(BaseSpider):
    HOST = 'https://hanime1.me'

    def init(self, extend=''):
        self.session = requests.Session()
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 Chrome/124 Mobile Safari/537.36',
            'Referer': self.HOST + '/',
        }
        self.session.headers.update(self.headers)

    def getName(self):
        return 'Hanime'

    def isVideoFormat(self, url):
        return str(url or '').split('?', 1)[0].lower().endswith('.mp4')

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.session.close()

    def _get(self, url):
        for _ in range(2):
            try:
                response = self.session.get(url, timeout=15)
                if response.status_code in (401, 403, 429):
                    return None
                if response.status_code == 200:
                    text = response.content.decode('utf-8', 'replace')
                    if 'cf-chl-' in text or '<title>Just a moment' in text:
                        return None
                    return text
            except requests.RequestException:
                pass
        return ''

    def _list(self, html):
        soup = BeautifulSoup(html or '', 'html.parser')
        out = []
        seen = set()
        for card in soup.select('.video-item-container'):
            link = card.select_one('a.video-link[href*="/watch?v="]')
            if not link:
                continue
            # 備援頁只提供清單，播放一律依影片編號重新取得原站來源。
            vid = link['href'].split('/watch?v=', 1)[-1].split('&')[0]
            if not vid.isdigit():
                continue
            url = self.HOST + '/watch?v=' + vid
            if url in seen:
                continue
            title = card.select_one('.title')
            image = card.select_one('img.main-thumb')
            if not title:
                continue
            seen.add(url)
            duration = card.select_one('.duration')
            out.append({
                'vod_id': vid,
                'vod_name': title.get_text(' ', strip=True),
                'vod_pic': urljoin(self.HOST, image.get('src') or '') if image else '',
                'vod_remarks': duration.get_text(' ', strip=True) if duration else '',
            })
        return out

    def _listing(self, url):
        for host in (self.HOST, 'https://www.hanime888.com'):
            text = self._get(url.replace(self.HOST, host, 1))
            if text is None:
                return []
            items = self._list(text)
            if items:
                return items
        return []

    def homeContent(self, filter):
        classes = [
            {'type_name': '最新上市', 'type_id': 'latest_rank'},
            {'type_name': '裡番', 'type_id': '裡番'},
            {'type_name': '泡麵番', 'type_id': '泡麵番'},
            {'type_name': 'Motion Anime', 'type_id': 'Motion Anime'},
            {'type_name': '3DCG', 'type_id': '3DCG'},
            {'type_name': '2D動畫', 'type_id': '2D動畫'},
            {'type_name': 'AI生成', 'type_id': 'AI生成'},
            {'type_name': 'MMD', 'type_id': 'MMD'},
            {'type_name': 'Cosplay', 'type_id': 'Cosplay'},
            {'type_name': '本日排行', 'type_id': 'daily_rank'},
            {'type_name': '本週排行', 'type_id': 'weekly_rank'},
            {'type_name': '本月排行', 'type_id': 'monthly_rank'}
        ]
        sort_options = [
            {"n": "最新上市", "v": "最新上市"},
            {"n": "最新上傳", "v": "最新上傳"},
            {"n": "本日排行", "v": "本日排行"},
            {"n": "本週排行", "v": "本週排行"},
            {"n": "本月排行", "v": "本月排行"},
            {"n": "觀看次數", "v": "觀看次數"}
        ]
        filters = {}
        for item in classes:
            filters[item['type_id']] = [{"key": "sort", "name": "排序", "value": sort_options}]
        return {'class': classes, 'filters': filters, 'list': self.homeVideoContent()['list']}

    def homeVideoContent(self):
        return {'list': self.categoryContent('latest_rank', '1', False, {}).get('list', [])}


    def categoryContent(self, tid, pg, filter, extend):
        page = max(1, int(pg or 1))
        sort = (extend or {}).get('sort', '最新上市')
        
        if 'rank' in tid or tid == 'latest_rank':
            rank_map = {'latest_rank': '最新上市', 'daily_rank': '本日排行', 'weekly_rank': '本週排行', 'monthly_rank': '本月排行'}
            url = f"{self.HOST}/search?sort={quote(rank_map.get(tid, '最新上市'))}&page={page}"
        else:
            # 分類請求必須使用 genre 參數
            url = f"{self.HOST}/search?genre={quote(tid)}&sort={quote(sort)}&page={page}"

        items = self._listing(url)
        return {'list': items, 'page': page, 'pagecount': page + 1 if items else page,
                'limit': len(items) or 60, 'total': 0}

    def searchContent(self, key, quick, pg='1', extend=None):
        page = max(1, int(pg or 1))
        url = f'{self.HOST}/search?query={quote(str(key or ""))}&page={page}'
        items = self._listing(url) if key else []
        return {'list': items, 'page': page, 'pagecount': 9999 if items else page,
                'limit': len(items), 'total': 0}

    def _sources(self, page_url):
        prefix = self.HOST + '/watch?v='
        if not page_url.startswith(prefix) or not page_url[len(prefix):].isdigit():
            return None, {}
        soup = BeautifulSoup(self._get(page_url) or '', 'html.parser')
        sources = {}
        for source in soup.select('#player source[src]'):
            quality = source.get('size') or ''
            media = source.get('src') or ''
            if quality.isdigit() and self.isVideoFormat(media) and '/jmpres/' not in media:
                sources[quality] = urljoin(page_url, media)
        return soup, sources

    def detailContent(self, ids):
        if not ids:
            return {'list': []}
        vid = str(ids[0])
        if not vid.isdigit():
            return {'list': []}
        page_url = self.HOST + '/watch?v=' + vid
        soup, sources = self._sources(page_url)
        if not sources:
            return {'list': []}
        title = soup.select_one('meta[property="og:title"]') or soup.title
        image = soup.select_one('meta[property="og:image"]')
        episodes = [f'{q}P${page_url}|{q}' for q in sorted(sources, key=int, reverse=True)]
        return {'list': [{
            'vod_id': vid,
            'vod_name': (title.get('content') or title.get_text(' ', strip=True)) if title else '',
            'vod_pic': image.get('content', '') if image else '',
            'vod_play_from': 'Hanime',
            'vod_play_url': '#'.join(episodes),
        }]}

    def playerContent(self, flag, id, vipFlags):
        value = str(id or '')
        if '|' not in value:
            return {'parse': 0, 'url': ''}
        page_url, quality = value.rsplit('|', 1)
        _, sources = self._sources(page_url)
        url = sources.get(quality, '')
        if not url:
            return {'parse': 0, 'url': ''}
        return {'parse': 0, 'playUrl': '', 'url': url,
                'header': {'User-Agent': self.headers['User-Agent'], 'Referer': page_url}}
