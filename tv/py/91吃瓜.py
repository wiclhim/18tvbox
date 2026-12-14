# coding=utf-8
# !/python
import sys
import json
import requests
from urllib.parse import quote, urlsplit
from bs4 import BeautifulSoup
import re
from urllib.parse import urljoin
from base.spider import Spider
import time

sys.path.append('..')

# 全局配置
xurl = "https://911bl.com/"
backup_urls = ["https://hlj.fun", "https://911bl.com"]
headerx = {
    "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 13_2_3 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/13.0.3 Mobile/15E148 Safari/604.1",
    "Referer": "https://911bl.com",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8"
}
IMAGE_FILTER = ["/usr/themes/ads-close.png", "close", "icon", "logo"]

class Spider(Spider):
    def getName(self):
        return "911爆料網"

    def init(self, extend):
        pass

    def isVideoFormat(self, url):
        pass

    def manualVideoCheck(self):
        pass

    def fetch_page(self, url, use_backup=False):
        global xurl
        original_url = url
        if use_backup:
            for backup in backup_urls:
                test_url = url.replace(xurl, backup)
                try:
                    time.sleep(1)
                    res = requests.get(test_url, headers=headerx, timeout=10)
                    res.raise_for_status()
                    res.encoding = "utf-8"
                    text = res.text
                    if len(text) > 1000:
                        print(f"[DEBUG] 使用備用 {backup}: {test_url}")
                        return text
                except:
                    continue
            print(f"[ERROR] 所有備用失敗，回退原 URL")
        
        try:
            time.sleep(1)
            res = requests.get(original_url, headers=headerx, timeout=10)
            res.raise_for_status()
            res.encoding = "utf-8"
            text = res.text
            doc = BeautifulSoup(text, "html.parser")
            title = doc.title.string if doc.title else "無標題"
            print(f"[DEBUG] 頁面 {original_url}: 長度={len(text)}, 標題={title}")
            if len(text) < 1000:
                print(f"[DEBUG] 內容過短，嘗試備用域名")
                return self.fetch_page(original_url, use_backup=True)
            return text
        except Exception as e:
            print(f"[ERROR] 請求失敗 {original_url}: {e}")
            return None

    def extract_content(self, html, url):
        videos = []
        if not html:
            return videos

        doc = BeautifulSoup(html, "html.parser")
        containers = doc.select("ul.row li, div.article-item, article, .post-item, div[class*='item']")
        print(f"[DEBUG] 找到 {len(containers)} 個容器")

        for i, vod in enumerate(containers[:20], 1):
            try:
                # 標題
                title_elem = vod.select_one("h2.headline, .headline, a[title]")
                name = title_elem.get("title") or title_elem.get_text(strip=True) if title_elem else ""
                if not name:
                    name_match = re.search(r'headline">(.+?)<', str(vod))
                    name = name_match.group(1).strip() if name_match else ""

                # 鏈接（跳過 APP 下載頁等非文章連結）
                link_elem = vod.select_one("a")
                id = urljoin(xurl, link_elem["href"]) if link_elem else ""
                if not id or "hljapp" in id:
                    continue

                # 備註
                remarks_elem = vod.select_one("span.small, time, .date")
                remarks = remarks_elem.get_text(strip=True) if remarks_elem else ""
                if not remarks:
                    remarks_match = re.search(r'datePublished[^>]*>(.+?)<', str(vod))
                    remarks = remarks_match.group(1).strip() if remarks_match else ""

                # 圖片 - 擴展屬性
                img = vod.select_one("img")
                pic = None
                if img:
                    # 檢查多種圖片屬性
                    for attr in ["data-lazy-src", "data-original", "data-src", "src"]:
                        pic = img.get(attr)
                        if pic:
                            break
                    # 檢查背景圖片
                    if not pic:
                        bg_div = vod.select_one("div[style*='background-image']")
                        if bg_div and "background-image" in bg_div.get("style", ""):
                            bg_match = re.search(r'url\([\'"]?(.+?)[\'"]?\)', bg_div["style"])
                            pic = bg_match.group(1) if bg_match else None
                    if pic:
                        pic = urljoin(xurl, pic)
                        alt = img.get("alt", "").lower() if img else ""
                        if any(f in pic.lower() or f in alt for f in IMAGE_FILTER):
                            pic = None
                        print(f"[DEBUG] 項 {i} 圖片: {pic}, 屬性={img.attrs if img else '無img'}")

                banner = re.search(r'loadBannerDirect\s*\(\s*["\x27]([^"\x27]+)', str(vod).replace('\\/', '/'))
                if banner:
                    pic = urljoin(xurl, banner.group(1))

                # 簡介
                desc_match = re.search(r'og:description" content="(.+?)"', html)
                description = desc_match.group(1) if desc_match else ""

                if name and id:
                    video = {
                        "vod_id": id,
                        "vod_name": name[:100],
                        "vod_pic": self._cover(pic),
                        "vod_remarks": remarks,
                        "vod_content": description
                    }
                    videos.append(video)
                    print(f"[DEBUG] 項 {i}: 標題={name[:50]}..., 鏈接={id}, 圖片={pic}")
            except Exception as e:
                print(f"[DEBUG] 項 {i} 錯誤: {e}")
                continue

        print(f"[DEBUG] 提取 {len(videos)} 個項")
        return videos

    def homeVideoContent(self):
        url = f"{xurl}/category/jrgb/1/"
        html = self.fetch_page(url)
        videos = self.extract_content(html, url)
        return {'list': videos}

    def homeContent(self, filter):
        result = {'class': []}
        categories = [
            {"type_id": "/category/jrgb/", "type_name": "最新爆料"},
            {"type_id": "/category/rmgb/", "type_name": "精選大瓜"},
            {"type_id": "/category/blqw/", "type_name": "獵奇吃瓜"},
            {"type_id": "/category/rlph/", "type_name": "TOP5大瓜"},
            {"type_id": "/category/ssdbl/", "type_name": "社會熱點"},
            {"type_id": "/category/hjsq/", "type_name": "海角社區"},
            {"type_id": "/category/mrds/", "type_name": "每日大賽"},
            {"type_id": "/category/xyss/", "type_name": "校園吃瓜"},
            {"type_id": "/category/mxhl/", "type_name": "明星吃瓜"},
            {"type_id": "/category/whbl/", "type_name": "網紅爆料"},
            {"type_id": "/category/bgzq/", "type_name": "反差爆料"},
            {"type_id": "/category/fljq/", "type_name": "網黃福利"},
            {"type_id": "/category/crfys/", "type_name": "午夜劇場"},
            {"type_id": "/category/thjx/", "type_name": "探花經典"},
            {"type_id": "/category/dmhv/", "type_name": "禁漫天堂"},
            {"type_id": "/category/slec/", "type_name": "吃瓜精選"},
            {"type_id": "/category/zksr/", "type_name": "重口調教"},
            {"type_id": "/category/crlz/", "type_name": "精選連載"}
        ]
        result['class'] = categories
        return result

    def categoryContent(self, cid, pg, filter, ext):
        url = f"{xurl}{cid}{pg}/" if pg != "1" else f"{xurl}{cid}"
        html = self.fetch_page(url)
        videos = self.extract_content(html, url)
        return {
            'list': videos,
            'page': pg,
            'pagecount': 9999,
            'limit': 90,
            'total': 999999
        }

    def detailContent(self, ids):
        videos = []
        did = ids[0]
        html = self.fetch_page(did)
        if html:
            # 優先解析 DPlayer 設定裡的 video.url（真正的 m3u8）；
            # 舊寫法取第一個 "url":"..." 會抓到站內共用 GIF 配圖
            purl = ""
            try:
                doc = BeautifulSoup(html, "html.parser")
                for player in doc.select(".dplayer"):
                    cfg = player.get("data-config") or ""
                    if not cfg:
                        continue
                    try:
                        conf = json.loads(cfg)
                    except Exception:
                        continue
                    vurl = (conf.get("video") or {}).get("url") or ""
                    if vurl and (".m3u8" in vurl or ".mp4" in vurl):
                        purl = vurl.replace("\\", "")
                        break
            except Exception:
                pass
            if not purl:
                # 兜底：所有 "url":"..." 裡挑第一個 m3u8/mp4
                for cand in re.findall(r'"url":"([^"]+)"', html):
                    cand = cand.replace("\\", "")
                    if ".m3u8" in cand or ".mp4" in cand:
                        purl = cand
                        break
            videos.append({
                "vod_id": did,
                "vod_play_from": "爆料",
                "vod_play_url": f"播放${purl}" if purl else "",
                "vod_content": re.search(r'og:description" content="(.+?)"', html).group(1) if re.search(r'og:description" content="(.+?)"', html) else ""
            })
        return {'list': videos}

    def playerContent(self, flag, id, vipFlags):
        return {"parse": 0, "playUrl": "", "url": id, "header": headerx}

    def searchContent(self, key, quick, pg="1"):
        return self.searchContentPage(key, quick, pg)

    def searchContentPage(self, key, quick, page):
        url = f"{xurl}/search/{key}/{page}/"
        html = self.fetch_page(url)
        videos = self.extract_content(html, url)
        return {'list': videos, 'page': page, 'pagecount': 9999, 'limit': 90, 'total': 999999}

    def _pic_proxy(self):
        base = self.getProxyUrl()
        if 'siteKey=' not in base:
            base += ('&' if '?' in base else '?') + 'siteKey=' + quote('91吃瓜', safe='')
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

    _COVER_HOSTS = ('pic.hfdqcn.cn', 'pic.biacea.cn')

    def _cover(self, url):
        if not url or urlsplit(url).hostname not in self._COVER_HOSTS:
            return url or ''
        return self._pic_proxy() + '&type=cover&url=' + quote(url, safe='')

    def _load_cover(self, url):
        try:
            target = urlsplit(url)
            if target.scheme != 'https' or target.netloc not in self._COVER_HOSTS:
                return [400, 'text/plain', b'Invalid URL']
            res = requests.get(url, headers=headerx, timeout=10, allow_redirects=False)
            res.raise_for_status()
            data = res.content
            if self._image_response(data)[0] != 200:
                from Crypto.Cipher import AES
                from Crypto.Util.Padding import unpad
                cipher = AES.new(b'f5d965df75336270', AES.MODE_CBC, b'97b60394abc2fbe1')
                data = unpad(cipher.decrypt(data), AES.block_size)
            return self._image_response(data)
        except (requests.RequestException, ValueError, ImportError):
            return [502, 'text/plain', b'Cover unavailable']

    def localProxy(self, params):
        if params.get('type') == 'cover':
            return self._load_cover(params.get('url', ''))
        if params['type'] == "m3u8":
            return self.proxyM3u8(params)
        elif params['type'] == "media":
            return self.proxyMedia(params)
        elif params['type'] == "ts":
            return self.proxyTs(params)
        return None

if __name__ == "__main__":
    spider = Spider()
    # 測試首頁推薦
    result = spider.homeVideoContent()
    print(f"測試首頁推薦: {len(result['list'])} 個項")
    for item in result['list'][:3]:
        print(item)
    # 測試分類
    for cate in ["jrgb", "rmgb", "blqw"]:
        result = spider.categoryContent(f"/category/{cate}/", "1", False, {})
        print(f"測試分類 {cate}: {len(result['list'])} 個項")
        for item in result['list'][:2]:
            print(item)
