# -*- coding: utf-8 -*-
"""OK 影視單檔採集整合。來源編號是收藏識別碼，不隨訂閱的排列順序變動。"""
import base64
import html
import json
import re
import threading
import time
import unicodedata
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor, wait
from itertools import zip_longest
from urllib.parse import urljoin, urlsplit

import requests

try:
    from base.spider import Spider as BaseSpider
except ImportError:
    class BaseSpider:
        pass


# 只連到訂閱指定的 API。ac 由請求種類決定，不重複附加 ac=list。
SOURCES = {
    141: ('155資源', 'https://155api.com/api.php/provide/vod/'),
    142: ('AIvin', 'http://lbapiby.com/api.php/provide/vod/'),
    143: ('極速雲', 'https://jszyapi.com/api.php/provide/vod/'),
    144: ('最大', 'https://api.zuidapi.com/api.php/provide/vod/from/zuidam3u8/'),
    145: ('360', 'https://360zy.com/api.php/provide/vod'),
    146: ('免費短視頻', 'https://api.zeqaht.com/api.php/provide/vod/'),
    147: ('量子', 'http://23.224.101.30/api.php/provide/vod/'),
    148: ('非凡', 'http://api.ffzyapi.com/api.php/provide/vod/'),
    149: ('ikun', 'https://www.ikunzy.com/api.php/provide/vod'),
    150: ('速播', 'https://subocaiji.com/api.php/provide/vod/from/subyun/at/json'),
    151: ('閃電', 'https://sdzyapi.com/api.php/provide/vod/'),
    152: ('百度', 'https://bdzy2.com/api.php/provide/vod/'),
    153: ('光速', 'https://api.guangsuapi.com/api.php/provide/vod'),
    154: ('金鷹', 'https://jyzyapi.com/provide/vod/from/jinyingm3u8/at/json'),
    155: ('豪華', 'https://hhzyapi.com/api.php/provide/vod/from/hhm3u8'),
    156: ('xxavs溼樂園', 'https://xxavs.com/api.php/provide/vod/'),
    157: ('奶香香', 'https://naixxzy.com/api.php/provide/vod/'),
    158: ('搜AV', 'https://api.souavzy.vip/api.php/provide/vod/'),
    159: ('鴨鴨', 'https://cj.yayazy.net/api.php/provide/vod/'),
    160: ('桃花', 'https://thzy1.me/api.php/provide/vod/'),
    161: ('越南', 'https://vnzyz.com/api.php/provide/vod/'),
    162: ('精品', 'http://www.jingpinx.com/api.php/provide/vod/'),
    163: ('奧斯卡', 'https://aosikazy3.com/api.php/provide/vod/'),
    164: ('辣椒', 'https://apilj.com/api.php/provide/vod/'),
    165: ('辣椒備用', 'http://api.11bat.com/api.php/provide/vod/'),
    166: ('jkun', 'https://jkunzyapi.com/api.php/provide/vod'),
    167: ('老色逼資源', 'https://apilsbzy2.com/api.php/provide/vod/'),
    168: ('麻豆視頻', 'https://madou.io/api.php/provide/vod/'),
    169: ('91麻豆', 'https://91md.me/api.php/provide/vod/'),
    170: ('9191麻豆2', 'http://www.9191md.me/api.php/provide/vod/'),
    171: ('91麻豆4', 'http://www.36717.pw/api.php/provide/vod/'),
    172: ('91麻豆5', 'http://www.bt4.cc/api.php/provide/vod/'),
    174: ('玉兔資源', 'https://yutuzy10.com/api.php/provide/vod/'),
    175: ('森林', 'https://slapibf.com/api.php/provide/vod/'),
    176: ('鮑魚AV', 'https://www.caiji26.com/cjapi/sda/vod/json/m3u8.html'),
    177: ('樂播', 'https://lbapi9.com/api.php/provide/vod/'),
    178: ('番號', 'http://fhapi9.com/api.php/provide/vod/'),
    179: ('鯊魚', 'https://www.shayuzy.com/api.php/provide/vod/'),
    180: ('滴滴', 'https://api.ddapi.cc/api.php/provide/vod'),
    181: ('X細胞', 'https://www.xxibaozyw.com/api.php/provide/vod'),
    182: ('大奶子', 'https://apidanaizi.com/api.php/provide/vod'),
    183: ('百花', 'https://bhziyuan.com/api.php/provide/vod/'),
    184: ('杏吧', 'https://xingba111.com/api.php/provide/vod/'),
    185: ('玉兔', 'https://apiyutu.com/api.php/provide/vod'),
    186: ('番茄', 'https://fqzy.me//api.php/provide/vod/'),
    187: ('CK百貨', 'https://ckbh1.xyz/api.php/provide/vod/'),
    188: ('豆豆', 'https://doudouzy.com/api.php/provide/vod/'),
    189: ('色貓', 'http://caiji.semaozy.net/inc/apijson_vod.php'),
    190: ('黑料X', 'https://www.heiliaozyapi.com/api.php/provide/vod/'),
}

# 保留原訂閱中受分類限制的站點。分類 ID 由各站清單解析，避免混用。
RESTRICTED = {
    148: ('短剧', '伦理片'), 149: ('伦理片',), 150: ('伦理片',),
    151: ('伦理', '港台三级', '韩国伦理'), 152: ('伦理片', '伦理'),
    153: ('伦理片',), 154: ('伦理片',), 155: ('伦理片',),
}
TABS = {
    'all': ('全部來源', tuple(SOURCES)),
    'film': ('影視', (143, 144, 145, 147, 148, 149, 150, 151, 152, 153, 154, 155, 159)),
    'mix': ('辣椒・玉兔・麻豆', (164, 165, 174, 185, 167, 170, 171, 168, 169, 172)),
    'short': ('短片・綜合', (141, 146, 156, 157, 158, 160, 161, 162, 163, 166, 142)),
    'more': ('其他資源', (175, 177, 178, 179, 180, 182, 183, 184, 186, 187, 188, 190, 176, 181, 189)),
}


def _pack(value):
    data = json.dumps(value, ensure_ascii=False, separators=(',', ':')).encode()
    return base64.urlsafe_b64encode(data).decode('ascii').rstrip('=')


def _unpack(value):
    return json.loads(base64.urlsafe_b64decode(value + '=' * (-len(value) % 4)).decode())


def _text(value):
    if not isinstance(value, (str, int)):
        return ''
    return html.unescape(re.sub(r'<[^>]*>', '', str(value))).strip()


def _title(value):
    title = unicodedata.normalize('NFKC', _text(value)).casefold()
    # 只去除獨立的畫質標記，保留年份、番號、季別、集數與版本。
    title = re.sub(r'(?:^|\s+|[\[【(])(?:4k|2160p|1080p|720p|高清|超清|hd|uhd)(?:$|[\]】)])', '', title)
    return re.sub(r'[\s_\-·，,。:：、【】\[\]()]+', '', title)


def _year(item):
    year = re.search(r'(?:19|20)\d{2}', _text(item.get('vod_year')))
    return year.group() if year else ''


def _legacy_list(body):
    # 原訂閱中的 type 0 可能回傳 XML。只讀取清單欄位，不解析外部實體。
    from lxml import etree
    root = etree.fromstring(bytes(body), parser=etree.XMLParser(resolve_entities=False, no_network=True))
    listing = root.find('list')
    if listing is None or root.getroottree().docinfo.doctype:
        raise ValueError('not a catalog')
    result = dict(listing.attrib)
    result['list'] = []
    for node in listing.findall('video'):
        row = {'vod_' + tag: node.findtext(tag) or '' for tag in
               ('id', 'name', 'pic', 'year', 'actor', 'director')}
        row.update(vod_remarks=node.findtext('note'), vod_content=node.findtext('des'))
        links = node.findall('dl/dd')
        row['vod_play_from'] = '$$$'.join(link.get('flag', '') for link in links)
        row['vod_play_url'] = '$$$'.join(link.text or '' for link in links)
        result['list'].append(row)
    return result


def _web(value, base=''):
    if not isinstance(value, str) or not value.strip():
        return ''
    try:
        url = urljoin(base, value.strip())
        parsed = urlsplit(url)
        if (parsed.scheme in ('https', 'http') and parsed.hostname and parsed.username is None
                and parsed.hostname not in ('localhost', '127.0.0.1', '::1', '0.0.0.0')):
            return url
    except ValueError:
        pass
    return ''


def _lines(code, item):
    """每條來源獨立保留集序。用不含 # 或 $ 的代碼交給 TVBox。"""
    raw = str(item.get('vod_play_url') or '').split('$$$')
    names = str(item.get('vod_play_from') or '').split('$$$')
    result = []
    for pos, line in enumerate(raw):
        episodes = []
        seen = set()
        for part in line.split('#'):
            label, sep, url = part.partition('$')
            if not sep:
                url, label = label, ''
            url = _web(url.strip(), SOURCES[code][1]) if url.strip().startswith(('https://', 'http://', '/')) else ''
            if not url or url in seen:
                continue
            seen.add(url)
            label = _text(label).replace('$', '＄').replace('#', '＃') or '第%d集' % (len(episodes) + 1)
            episodes.append((label, url))
        if episodes:
            label = SOURCES[code][0]
            if len(raw) > 1:
                route = _text(names[pos]) if pos < len(names) else ''
                label += ' ' + (route.replace('$', '').replace('#', '') or str(pos + 1))
            result.append((label, episodes))
    return result


class _Feed:
    """每個分類或搜尋詞各自保存合併順序和各站下一頁位置。"""
    def __init__(self, sources):
        self.pending = {code: 1 for code in sources}
        self.rows = []
        self.by_name = {}
        self.lock = threading.Lock()
        self.created = time.monotonic()
        self.deferred = {}

    def merge(self, code, item):
        title = _text(item.get('vod_name'))
        key = _title(title)
        vid = str(item.get('vod_id') or '').strip()
        if not key or not re.fullmatch(r'[a-zA-Z0-9_-]{1,80}', vid):
            return
        year = _year(item)
        editions = self.by_name.setdefault(key, [])
        match = next((r for r in editions if r['year'] == year), None)
        if match is None and len(editions) == 1 and (not year or not editions[0]['year']):
            match = editions[0]
        if match is None:
            match = {'title': title, 'year': year, 'pic': '', 'remarks': '', 'refs': []}
            editions.append(match)
            self.rows.append(match)
        if not match['year']:
            match['year'] = year
        pic = _web(item.get('vod_pic'), SOURCES[code][1])
        if not match['pic'] or (pic.startswith('https:') and match['pic'].startswith('http:')):
            match['pic'] = pic
        if not match['remarks']:
            match['remarks'] = _text(item.get('vod_remarks'))
        if (code, vid) not in match['refs']:
            match['refs'].append((code, vid))

    @staticmethod
    def card(row):
        refs = row['refs']
        count = len({code for code, _ in refs})
        return {
            'vod_id': _pack([row['title'], row['year'], refs]),
            'vod_name': row['title'], 'vod_pic': row['pic'], 'vod_year': row['year'],
            'vod_remarks': '%d 個來源' % count if count > 1 else row['remarks'],
        }


class Spider(BaseSpider):
    PAGE_SIZE = 30
    LIST_TIMEOUT = 6.0
    DETAIL_TIMEOUT = 4.0

    def init(self, extend=''):
        self.destroy()
        self._lock = threading.RLock()
        self._feeds = OrderedDict()
        self._paused = {}
        self._types = {}
        self._pool = ThreadPoolExecutor(max_workers=10)

    def destroy(self):
        pool = getattr(self, '_pool', None)
        if pool is not None:
            pool.shutdown(wait=False)
            self._pool = None

    def getName(self):
        return '採集整合'

    def isVideoFormat(self, url):
        return bool(re.search(r'\.(m3u8|mp4|flv|webm|mkv|mpd)(?:[?#]|$)', str(url or ''), re.I))

    def manualVideoCheck(self):
        return False

    def _request(self, code, **params):
        with self._lock:
            if time.monotonic() < self._paused.get(code, 0):
                return None
        cooldown = 60
        try:
            with requests.get(SOURCES[code][1], params=params, timeout=(2, 3), stream=True) as r:
                if r.status_code in (401, 403, 429):
                    cooldown = 600
                if r.status_code == 200:
                    body = bytearray()
                    for chunk in r.iter_content(32768):
                        body.extend(chunk)
                        if len(body) > 2500000:
                            raise ValueError('response too large')
                    if code == 176 and body.lstrip().startswith((b'<?xml', b'<rss')):
                        return _legacy_list(body)
                    if body.lstrip().startswith(b'<'):
                        cooldown = 600
                    data = json.loads(body.decode('utf-8-sig'))
                    if isinstance(data, dict) and isinstance(data.get('list'), list):
                        return data
        except (requests.RequestException, ValueError, RecursionError, SyntaxError, ImportError):
            pass
        with self._lock:
            self._paused[code] = time.monotonic() + cooldown
        return None

    def _batch(self, jobs, worker, timeout):
        # 固定大小的執行緒池。逾時直接交付已完成的結果，不等待慢站收尾。
        tasks = {key: self._pool.submit(worker, *args) for key, args in jobs.items()}
        if not tasks:
            return {}
        done, late = wait(tasks.values(), timeout=timeout)
        for task in late:
            task.cancel()
        results = {}
        for key, task in tasks.items():
            if task in done and not task.cancelled() and task.exception() is None:
                results[key] = task.result()
        return results

    def _categories(self, code):
        if code not in RESTRICTED:
            return ('',)
        if code not in self._types:
            info = self._request(code, ac='list', pg=1)
            if not info:
                return ()
            table = str.maketrans('倫劇港臺級韓國', '伦剧港台级韩国')
            values = [str(c['type_id']) for c in info.get('class') or []
                      if isinstance(c, dict) and c.get('type_id') is not None
                      and _text(c.get('type_name')).translate(table) in RESTRICTED[code]]
            if not values:
                return ()
            self._types[code] = tuple(dict.fromkeys(values))
        return self._types[code]

    def _page(self, code, page, word):
        rows = []
        more = False
        for category in (('',) if word else self._categories(code)):
            params = {'ac': 'detail', 'pg': page}
            if word:
                params['wd'] = word
            elif category:
                params['t'] = category
            data = self._request(code, **params)
            if not data or str(data.get('page') or page) != str(page):
                continue
            items = [v for v in data['list'][:150] if isinstance(v, dict)]
            if items:
                count = str(data.get('pagecount') or '')
                more |= page < int(count) if count.isdigit() else True
                # 合併頁面不保留冗長的劇情與逐集連結。點入影片時重新讀取。
                fields = ('vod_id', 'vod_name', 'vod_year', 'vod_pic', 'vod_remarks')
                rows.extend({field: row.get(field) for field in fields} for row in items)
        return rows, more

    def _feed(self, sources, word, page):
        key = (sources, word)
        now = time.monotonic()
        with self._lock:
            feed = self._feeds.get(key)
            if feed is None or (page == 1 and now - feed.created > 180):
                feed = _Feed(sources)
                self._feeds[key] = feed
            self._feeds.move_to_end(key)
            while len(self._feeds) > 6:
                self._feeds.popitem(last=False)
        return feed

    def _listing(self, sources, word, pg):
        page = max(1, int(pg or 1))
        feed = self._feed(sources, word, page)
        end = page * self.PAGE_SIZE
        start = end - self.PAGE_SIZE
        deadline = time.monotonic() + self.LIST_TIMEOUT
        with feed.lock:
            if feed.deferred:
                feed.pending = {**feed.deferred, **feed.pending}
                feed.deferred.clear()
            # 按站交錯排列，先合併整批再切頁，不把沒顯示到的結果丟掉。
            for _ in range(4):
                left = deadline - time.monotonic()
                if len(feed.rows) >= end or not feed.pending or left <= 0:
                    break
                jobs = {code: (code, number, word) for code, number in feed.pending.items()}
                pages = self._batch(jobs, self._page, left)
                # 尚未完成的來源下次優先從原頁繼續，避免慢站佔住本次清單。
                for code in jobs:
                    if code not in pages:
                        feed.deferred[code] = feed.pending[code]
                feed.pending = {c: feed.pending[c] + 1 for c, (_, more) in pages.items() if more}
                for batch in zip_longest(*(rows for rows, _ in pages.values())):
                    for code, item in zip(pages, batch):
                        if item is not None:
                            feed.merge(code, item)
            cards = [feed.card(row) for row in feed.rows[start:end]]
            total = len(feed.rows) + int(bool(feed.pending or feed.deferred))
            count = max(page, (total + self.PAGE_SIZE - 1) // self.PAGE_SIZE)
            if not feed.rows:
                # 所有來源均失敗時，下一次重新開啟仍可重試。
                feed.created = -1000
            return {'page': page, 'pagecount': count, 'limit': self.PAGE_SIZE,
                    'total': total, 'list': cards}

    def homeContent(self, filter):
        result = {'class': [{'type_id': k, 'type_name': v[0]} for k, v in TABS.items()],
                  'list': self.homeVideoContent()['list']}
        if filter:
            result['filters'] = {
                tab: [{'key': 'source', 'name': '來源',
                       'value': [{'n': '全部', 'v': ''}] +
                                [{'n': SOURCES[c][0], 'v': str(c)} for c in group]}]
                for tab, (_, group) in TABS.items()}
        return result

    def homeVideoContent(self):
        return {'list': self.categoryContent('all', 1, False, {})['list']}

    def categoryContent(self, tid, pg, filter, extend):
        group = TABS.get(str(tid), TABS['all'])[1]
        source = str(extend.get('source', '')) if isinstance(extend, dict) else ''
        if source.isdigit() and int(source) in group:
            group = (int(source),)
        return self._listing(group, '', pg)

    def searchContent(self, key, quick, pg='1'):
        word = str(key or '').strip()
        if not word:
            return {'list': [], 'page': 1, 'pagecount': 1}
        return self._listing(TABS['all'][1], word, pg)

    def _detail(self, code, ids):
        data = self._request(code, ac='detail', ids=','.join(ids))
        return [v for v in (data or {}).get('list', [])
                if isinstance(v, dict) and str(v.get('vod_id')) in ids]

    def _add_matches(self, title, year, groups):
        # 上一頁顯示後，其他站可能才在下一頁找到同一部片。舊卡片也可補上線路。
        with self._lock:
            feeds = list(self._feeds.values())
        for feed in feeds:
            if not feed.lock.acquire(blocking=False):
                continue
            try:
                for row in feed.by_name.get(_title(title), ()):
                    if year and row['year'] and row['year'] != year:
                        continue
                    if not any(vid in groups.get(code, ()) for code, vid in row['refs']):
                        continue
                    for code, vid in row['refs']:
                        if vid not in groups.setdefault(code, []):
                            groups[code].append(vid)
            finally:
                feed.lock.release()

    def detailContent(self, ids):
        if not ids:
            return {'list': []}
        token = str(ids[0])
        try:
            title, year, refs = _unpack(token)
            if not isinstance(title, str) or not isinstance(refs, list):
                return {'list': []}
            groups = {}
            for code, vid in refs:
                if code in SOURCES and isinstance(vid, str) and re.fullmatch(r'[a-zA-Z0-9_-]{1,80}', vid):
                    groups.setdefault(code, []).append(vid)
        except (TypeError, ValueError, RecursionError):
            return {'list': []}
        # 收藏只保存站號和原始 ID。每次開啟重新讀取各站目前提供的播放線路。
        self._add_matches(title, year, groups)
        jobs = {c: (c, values) for c, values in groups.items()}
        details = self._batch(jobs, self._detail, self.DETAIL_TIMEOUT)
        vod = {'vod_id': token, 'vod_name': title, 'vod_year': year, 'vod_pic': ''}
        lines = []
        for code, items in details.items():
            for item in items:
                if _title(item.get('vod_name')) != _title(title):
                    continue
                if year and _year(item) and year != _year(item):
                    continue
                vod['vod_pic'] = vod['vod_pic'] or _web(item.get('vod_pic'), SOURCES[code][1])
                for field in ('vod_actor', 'vod_director', 'vod_content', 'vod_remarks', 'type_name'):
                    if not vod.get(field):
                        vod[field] = _text(item.get(field))
                lines.extend(_lines(code, item))
        # 原站提供的直接媒體線路在前，網頁線路交給播放器判斷。
        lines.sort(key=lambda line: not self.isVideoFormat(line[1][0][1]))
        names, urls = [], []
        for name, episodes in lines:
            tag = name
            index = 2
            while tag in names:
                tag = '%s %d' % (name, index)
                index += 1
            names.append(tag)
            urls.append('#'.join(label + '$' + _pack(url) for label, url in episodes))
        vod['vod_play_from'] = '$$$'.join(names)
        vod['vod_play_url'] = '$$$'.join(urls)
        if not names:
            vod['vod_content'] = '目前沒有可用的播放線路，請稍後再試。'
        return {'list': [vod]}

    def playerContent(self, flag, id, vipFlags):
        try:
            url = _web(_unpack(str(id)))
        except (ValueError, TypeError, RecursionError):
            url = ''
        return {'parse': int(bool(url) and not self.isVideoFormat(url)),
                'playUrl': '', 'url': url}
