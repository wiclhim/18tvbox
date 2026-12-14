# -*- coding: utf-8 -*-
import json,re,sys,base64,requests,threading,time,random,colorsys
from Crypto.Cipher import AES
from pyquery import PyQuery as pq
from urllib.parse import quote, unquote, urljoin, urlparse
sys.path.append('..')
from base.spider import Spider

class Spider(Spider):
    SELECTORS=['.video-item','.video-list .item','.list-item','.post-item']
    def getName(self):return"黑料不打烊"
    host = "https://heiliao.com"

    def init(self, extend=""):
        # 和同站的 heiliao.py 共用站方發布頁，固定網址保留為備援。
        try:
            page = requests.get("https://hlwh3.com/", timeout=8)
            page.raise_for_status()
            mirrors = pq(page.content)("a.tz-line[href]").items()
            for link in list(mirrors)[:3]:
                target = urlparse(link.attr("href"))
                if target.scheme != "https" or not target.hostname or target.username:
                    continue
                origin = "https://" + target.hostname
                try:
                    res = requests.get(origin + "/", timeout=6)
                    if res.ok and "video-item" in res.text:
                        self.host = origin
                        break
                except requests.RequestException:
                    continue
        except (requests.RequestException, ValueError):
            pass

    def homeContent(self,filter):
        cateManual={"最新黑料":"hlcg","今日熱瓜":"jrrs","每日TOP10":"mrrb","反差女友":"fczq","校園黑料":"xycg","網紅黑料":"whhl","明星醜聞":"mxcw","原創社區":"ycsq","推特社區":"ttsq","社會新聞":"shxw","官場爆料":"gchl","影視短劇":"ysdj","全球奇聞":"qqqw","黑料課堂":"hlkt","每日大賽":"mrds","激情小說":"jqxs","桃圖雜誌":"ttzz","深夜綜藝":"syzy","獨家爆料":"djbl"}
        return{'class':[{'type_name':k,'type_id':v}for k,v in cateManual.items()]}
    def homeVideoContent(self):return{}
    def categoryContent(self,tid,pg,filter,extend):
        url=f'{self.host}/{tid}/'if int(pg)==1 else f'{self.host}/{tid}/page/{pg}/'
        videos=self.get_list(url)
        return{'list':videos,'page':pg,'pagecount':9999,'limit':90,'total':999999}
    def fetch_and_decrypt_image(self,url):
        try:
            if url.startswith('//'):url='https:'+url
            elif url.startswith('/'):url=self.host + url
            r=requests.get(url,headers=self._headers(),timeout=15,verify=False)
            if r.status_code!=200:return b''
            return AES.new(b'f5d965df75336270',AES.MODE_CBC,b'97b60394abc2fbe1').decrypt(r.content)
        except: return b''
    def _extract_img_from_onload(self,node):
        try:
            m=re.search(r"load(?:Share)?Img\s*\([^,]+,\s*['\"]([^'\"]+)['\"]",(node.attr('onload')or''))
            return m.group(1)if m else''
        except:return''
    def _should_decrypt(self,url:str)->bool:
        u=(url or'').lower();return any(x in u for x in['pic.gylhaa.cn','new.slfpld.cn','/upload_01/','/upload/'])
    def _abs(self,u:str)->str:
        if not u:return''
        if u.startswith('//'):return'https:'+u
        if u.startswith('/'):return self.host + u
        return u
    def e64(self,s:str)->str:
        try:return base64.b64encode((s or'').encode()).decode()
        except:return''
    def d64(self,s:str)->str:
        try:return base64.b64decode((s or'').encode()).decode()
        except:return''
    def _img(self,img_node):
        u = '' if img_node is None else (img_node.attr('z-image-loader-url') or img_node.attr('data-src') or img_node.attr('src') or '')
        enc=''if img_node is None else self._extract_img_from_onload(img_node)
        t=enc or u
        return f"{self._pic_proxy()}&url={quote(self.e64(t), safe='')}&type=hlimg"if t and(enc or self._should_decrypt(t))else self._abs(t)
    def _parse_items(self,root):
        vids=[]
        for sel in self.SELECTORS:
            for it in root(sel).items():
                title = it.find('.title, h3, h4, .video-title').text() or it.find('img').attr('alt')
                if not title:continue
                link = it.find('a[href*="/archives/"]').attr('href') or it.find('a').attr('href')
                if not link:continue
                vids.append({'vod_id':self._abs(link),'vod_name':title,'vod_pic':self._img(it.find('img')),'vod_remarks':it.find('.date, .time, .remarks, .duration').text()or''})
            if vids:break
        return vids
    def detailContent(self,array):
        tid = array[0]
        url = urljoin(self.host + '/', tid)
        if self._extract_article_id(tid):
            url = f"{self.host}/archives/{self._extract_article_id(tid)}/"
        rsp=self.fetch(url)
        if not rsp:return{'list':[]}
        rsp.encoding='utf-8';html_text=rsp.text
        try:root_text=pq(html_text)
        except:root_text=None
        try:root_content=pq(rsp.content)
        except:root_content=None
        title=(root_text('title').text()if root_text else'')or''
        if' - 黑料網'in title:title=title.replace(' - 黑料網','')
        pic=''
        if root_text:
            og=root_text('meta[property="og:image"]').attr('content')
            if og and(og.endswith('.png')or og.endswith('.jpg')or og.endswith('.jpeg')):pic=og
            else:pic=self._img(root_text('.video-item-img img'))
        detail=''
        if root_text:
            detail=root_text('meta[name="description"]').attr('content')or''
            if not detail:detail=root_text('.content').text()[:200]
        article_id = self._extract_article_id(url)
        tracks = {}
        if root_content:
            for i, player in enumerate(root_content('.dplayer').items(), 1):
                try:
                    config = json.loads(player.attr('config') or player.attr('data-config') or '{}')
                    video = config.get('video') or {}
                    sources = video.get('urls') or [{'url': video.get('url')}]
                    for j, source in enumerate(sources):
                        raw = source.get('url') if isinstance(source, dict) else source
                        if not raw:
                            continue
                        target = urljoin(url, raw)
                        if not target.startswith(('https://', 'http://')):
                            continue
                        code = f"{article_id}_dm_{target}" if article_id else target
                        tracks.setdefault(j, []).append(f"第{i}集$" + code)
                except (ValueError, TypeError, AttributeError):
                    continue
        if not tracks:
            urls = re.findall(r'https?://[^\s"\'<>]+?\.m3u8(?:\?[^\s"\'<>]*)?', html_text.replace('\\/', '/'))
            for i, target in enumerate(dict.fromkeys(urls), 1):
                code = f"{article_id}_dm_{target}" if article_id else target
                tracks.setdefault(0, []).append(f"第{i}集$" + code)
        return {'list': [{
            'vod_id': tid, 'vod_name': title, 'vod_pic': pic, 'vod_content': detail,
            'vod_play_from': '$$$'.join('主線' if j == 0 else f'備用{j}' for j in tracks) or '網頁',
            'vod_play_url': '$$$'.join('#'.join(group) for group in tracks.values()) or '原文$' + url,
        }]}

    def searchContent(self, key, quick, pg="1"):
        path = '/' if int(pg or 1) == 1 else f'/page/{int(pg)}/'
        return {'list': self.get_list(f'{self.host}{path}?s={quote(key, safe="")}')}

    def playerContent(self, flag, id, vipFlags):
        target = id.split('_dm_', 1)[-1]
        direct = urlparse(target).path.lower().endswith(('.m3u8', '.mp4', '.flv', '.ts', '.webm'))
        if '_dm_' in id and urlparse(target).path.lower().endswith('.m3u8'):
            target = f"{self.getProxyUrl()}&pdid={quote(id, safe='')}&type=m3u8"
        return {'parse': 0 if direct else 1, 'url': target, 'header': self._headers()}

    def _headers(self):
        return {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/135.0.7049.96 Safari/537.36',
                'Referer': self.host + '/'}

    def get_list(self,url):
        try:
            rsp = self.fetch(url)
            if not rsp or not rsp.content:
                return []
            return self._parse_items(pq(rsp.content))
        except (requests.RequestException, ValueError):
            return []
    def fetch(self,url,params=None,cookies=None,headers=None,timeout=5,verify=True,stream=False,allow_redirects=True):
        h=headers or self._headers()
        return super().fetch(url,params=params,cookies=cookies,headers=h,timeout=timeout,verify=verify,stream=stream,allow_redirects=allow_redirects)
    def _pic_proxy(self):
        base = self.getProxyUrl()
        if 'siteKey=' not in base:
            base += ('&' if '?' in base else '?') + 'siteKey=' + quote('黑料弹幕版', safe='')
        return base

    def localProxy(self,param):
        try:
            xtype = param.get('type', '')
            if xtype == 'hlimg':
                url=self.d64(param.get('url'))
                if url.startswith('//'):url='https:'+url
                elif url.startswith('/'):url=self.host + url
                r=requests.get(url,headers=self._headers(),timeout=15,verify=False)
                if r.status_code!=200:return[404,'text/plain','']
                b=AES.new(b'f5d965df75336270',AES.MODE_CBC,b'97b60394abc2fbe1').decrypt(r.content)
                ct='image/jpeg'
                if b.startswith(b'\x89PNG'):ct='image/png'
                elif b.startswith(b'GIF8'):ct='image/gif'
                return[200,ct,b]
            elif xtype == 'm3u8':
                value = param['pdid']
                if '_dm_http' not in value:
                    value = unquote(value)
                path, url = value.split('_dm_', 1)
                res = requests.get(url, headers=self._headers(), timeout=10)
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
            elif xtype == 'hlxdm':
                # Return danmaku XML for heiliao comments
                article_id = param.get('path', '')
                times = int(param.get('times', 0))
                comments = self._fetch_heiliao_comments(article_id)
                return self._generate_danmaku_xml(comments, times)
        except Exception as e:
            print(f'[ERROR] localProxy: {e}')
        return[404,'text/plain','']
    
    def _extract_article_id(self, url):
        """Extract article ID from heiliao.com URL"""
        try:
            if '/archives/' in url:
                match = re.search(r'/archives/(\d+)/?', url)
                return match.group(1) if match else None
            return None
        except:
            return None
    
    def _fetch_heiliao_comments(self, article_id, max_pages=3):
        """Fetch comments from heiliao.com API"""
        comments = []
        try:
            for page in range(1, max_pages + 1):
                url = f"{self.host}/comments/1/{article_id}/{page}.json"
                resp = requests.get(url, headers=self._headers(), timeout=10)
                if resp.status_code == 200:
                    data = resp.json()
                    if 'data' in data and 'list' in data['data'] and data['data']['list']:
                        for comment in data['data']['list']:
                            text = comment.get('content', '').strip()
                            if text and len(text) <= 100:  # Filter out too long comments
                                comments.append(text)
                            # Also get replies from comments.list
                            if 'comments' in comment and 'list' in comment['comments'] and comment['comments']['list']:
                                for reply in comment['comments']['list']:
                                    reply_text = reply.get('content', '').strip()
                                    if reply_text and len(reply_text) <= 100:
                                        comments.append(reply_text)
                        # Check if there are more pages
                        if not data['data'].get('next', False):
                            break
                    else:
                        break  # No more comments
                else:
                    break
        except Exception as e:
            print(f'[ERROR] _fetch_heiliao_comments: {e}')
        return comments[:50]  # Limit to 50 comments max
    
    def _generate_danmaku_xml(self, comments, video_duration):
        """Generate danmaku XML from comments"""
        try:
            total_comments = len(comments)
            tsrt = f'共有{total_comments}條彈幕來襲！！！'
            danmu_xml = f'<?xml version="1.0" encoding="UTF-8"?>\n<i>\n\t<chatserver>chat.heiliao.com</chatserver>\n\t<chatid>88888888</chatid>\n\t<mission>0</mission>\n\t<maxlimit>99999</maxlimit>\n\t<state>0</state>\n\t<real_name>0</real_name>\n\t<source>heiliao</source>\n'
            danmu_xml += f'\t<d p="0,5,25,16711680,0">{tsrt}</d>\n'
            
            for i, comment in enumerate(comments):
                # Distribute comments across video duration
                base_time = (i / total_comments) * video_duration if total_comments > 0 else 0
                dm_time = base_time + random.uniform(-3, 3)
                dm_time = round(max(0, min(dm_time, video_duration)), 1)
                dm_color = self._get_danmaku_color()
                # Clean comment text
                dm_text = re.sub(r'[<>&\u0000\b]', '', comment)
                danmu_xml += f'\t<d p="{dm_time},1,25,{dm_color},0">{dm_text}</d>\n'
            
            danmu_xml += '</i>'
            return [200, "text/xml", danmu_xml]
        except Exception as e:
            print(f'[ERROR] _generate_danmaku_xml: {e}')
            return [500, 'text/html', '']
    
    def _get_danmaku_color(self):
        """Get danmaku color (90% white, 10% random)"""
        if random.random() < 0.1:
            h = random.random()
            s = random.uniform(0.7, 1.0)
            v = random.uniform(0.8, 1.0)
            r, g, b = colorsys.hsv_to_rgb(h, s, v)
            r = int(r * 255)
            g = int(g * 255)
            b = int(b * 255)
            return str((r << 16) + (g << 8) + b)
        else:
            return '16777215'  # White
    
    def some_background_task(self, article_id, video_duration):
        """Background task to refresh danmaku in FongMi"""
        try:
            time.sleep(1)
            danmaku_url = f"{self.getProxyUrl()}&path={quote(article_id)}&times={video_duration}&type=hlxdm"
            self.fetch(f"http://127.0.0.1:9978/action?do=refresh&type=danmaku&path={quote(danmaku_url)}")
            print(f'[INFO] 彈幕刷新成功: {article_id}')
        except Exception as e:
            print(f'[ERROR] some_background_task: {e}')