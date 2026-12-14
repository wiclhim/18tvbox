# coding=utf-8
# !/python
import sys
import requests
from bs4 import BeautifulSoup
import re
from base.spider import Spider

sys.path.append('..')
xurl = "https://kb11.adultporna-av1sim111.xyz"
headerx = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 6.1; WOW64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/50.0.2661.87 Safari/537.36'
}


class Spider(Spider):
    global xurl
    global headerx

    def getName(self):
        return "首頁"

    def init(self, extend):
        pass

    def isVideoFormat(self, url):
        pass

    def manualVideoCheck(self):
        pass

    def homeVideoContent(self):
        videos = []
        try:
            res = requests.get(xurl + '/show/30/', headers=headerx, timeout=12)
            res.encoding = "utf-8"
            res = res.text
            doc = BeautifulSoup(res, "html.parser")
            vodss = doc.find('ul', class_='row row-space8 row-m-space8')
            vods = vodss.find_all('li') if vodss else []
            for vod in vods:
                name = vod.select_one('section a')['title']
                id = vod.select_one('section a')['href']
                remarks = vod.select_one('section a span small').text
                pic = vod.select_one('section a img')['src']
                video = {
                    "vod_id": id,
                    "vod_name": name,
                    "vod_pic": pic,
                    "vod_remarks": remarks
                }
                videos.append(video)
        except:
            pass
        result = {'list': videos}
        return result

    def homeContent(self, filter):
        res = requests.get(xurl + '/zzzz', headers=headerx, timeout=12)
        res.encoding = "utf-8"
        res = res.text
        doc = BeautifulSoup(res, "html.parser")
        result = {}
        result['class'] = []
        vodss = doc.find_all('dd')        
        result['class'].append({'type_id': '/t/86', 'type_name': '女優'})
        result['class'].append({'type_id': '/t/141', 'type_name': '日本番號'})
        result['class'].append({'type_id': '/t/1', 'type_name': '日本有碼'})
        result['class'].append({'type_id': '/t/5', 'type_name': '日本無碼'})
        result['class'].append({'type_id': '/t/32', 'type_name': '日本巨乳無碼'})
        result['class'].append({'type_id': '/t/34', 'type_name': '日本人妻無碼'})
        result['class'].append({'type_id': '/t/35', 'type_name': '日本製服無碼'})        
        result['class'].append({'type_id': '/t/223', 'type_name': '日本亂倫無碼'})
        result['class'].append({'type_id': '/t/224', 'type_name': '日本強姦無碼'})        
        result['class'].append({'type_id': '/t/36', 'type_name': '日本絲襪美腿'})
        result['class'].append({'type_id': '/t/13', 'type_name': '日本中文字幕'})
        result['class'].append({'type_id': '/t/53', 'type_name': '日本絕美少女'}) 
        result['class'].append({'type_id': '/t/6', 'type_name': '日本強姦亂倫'})
        result['class'].append({'type_id': '/t/7', 'type_name': '日本巨乳'})
        result['class'].append({'type_id': '/t/9', 'type_name': '日本製服誘惑'})
        result['class'].append({'type_id': '/t/11', 'type_name': '日本調教'})
        result['class'].append({'type_id': '/t/58', 'type_name': '日本口爆'})
        result['class'].append({'type_id': '/t/30', 'type_name': '歐美'})
        result['class'].append({'type_id': '/t/164', 'type_name': '成人動漫'})
        result['class'].append({'type_id': '/t/85', 'type_name': '倫理電影'}) 
        result['class'].append({'type_id': '/t/2', 'type_name': '國產傳媒'})
        result['class'].append({'type_id': '/t/163', 'type_name': '國產視頻'})        
        result['class'].append({'type_id': '/t/67', 'type_name': '國產空姐模特'})
        result['class'].append({'type_id': '/t/69', 'type_name': '國產學生'})
        result['class'].append({'type_id': '/t/70', 'type_name': '國產人妻熟女'})
        result['class'].append({'type_id': '/t/71', 'type_name': '國產亂倫'})
        result['class'].append({'type_id': '/t/72', 'type_name': '國產自慰'})
        result['class'].append({'type_id': '/t/73', 'type_name': '國產野合車震'})
        result['class'].append({'type_id': '/t/75', 'type_name': '國產名人'})
        result['class'].append({'type_id': '/t/74', 'type_name': '國產OL'})
        result['class'].append({'type_id': '/t/18', 'type_name': '國產劇情'})
        result['class'].append({'type_id': '/t/19', 'type_name': '國產偷怕'})
        result['class'].append({'type_id': '/t/76', 'type_name': '國產網曝'})        
        result['class'].append({'type_id': '/t/227', 'type_name': '綜合傳媒'})
        result['class'].append({'type_id': '/t/38', 'type_name': '麻豆合集'})
        result['class'].append({'type_id': '/t/109', 'type_name': '葫蘆影業'})        
        result['class'].append({'type_id': '/t/111', 'type_name': '天美傳媒'})
        result['class'].append({'type_id': '/t/112', 'type_name': '果凍傳媒'})
        result['class'].append({'type_id': '/t/131', 'type_name': '91製片廠'})
        result['class'].append({'type_id': '/t/113', 'type_name': '蜜桃傳媒'})
        result['class'].append({'type_id': '/t/114', 'type_name': '精東影業'})
        result['class'].append({'type_id': '/t/115', 'type_name': '皇家華人'})
        result['class'].append({'type_id': '/t/116', 'type_name': 'SWAG'})       
        result['class'].append({'type_id': '/t/120', 'type_name': '兔子先生'})
        result['class'].append({'type_id': '/t/122', 'type_name': 'PsychoPornTW'})        
        result['class'].append({'type_id': '/t/124', 'type_name': '微啪 & 陌麗影像傳媒'})
        result['class'].append({'type_id': '/t/125', 'type_name': '大象傳媒'})
        result['class'].append({'type_id': '/t/126', 'type_name': '烏鴉傳媒'})
        result['class'].append({'type_id': '/t/141', 'type_name': '日本番號'})
        result['class'].append({'type_id': '/t/225', 'type_name': '綜合番號'})
        result['class'].append({'type_id': '/t/142', 'type_name': '200GANA'})
        result['class'].append({'type_id': '/t/146', 'type_name': '259LUXU'})
        result['class'].append({'type_id': '/t/147', 'type_name': '261ARA'})
        result['class'].append({'type_id': '/t/148', 'type_name': '277DCV'})
        result['class'].append({'type_id': '/t/143', 'type_name': '300MIUM'})
        result['class'].append({'type_id': '/t/149', 'type_name': '300MAAN'})
        result['class'].append({'type_id': '/t/150', 'type_name': '300NTK'})
        result['class'].append({'type_id': '/t/152', 'type_name': '328HMDN'})        
        result['class'].append({'type_id': '/t/154', 'type_name': '336KNB'})
        result['class'].append({'type_id': '/t/155', 'type_name': '348NTR'})
        result['class'].append({'type_id': '/t/156', 'type_name': '390JAC'})
        result['class'].append({'type_id': '/t/158', 'type_name': '428SUKE'})
        result['class'].append({'type_id': '/t/181', 'type_name': 'AARM'})
        result['class'].append({'type_id': '/t/180', 'type_name': 'ADN'})
        result['class'].append({'type_id': '/t/185', 'type_name': 'ATID'})        
        result['class'].append({'type_id': '/t/192', 'type_name': 'DFDM'})
        result['class'].append({'type_id': '/t/194', 'type_name': 'DLDSS'})
        
        
        for vod in vodss:
            id = vod.find('a')['href'].rstrip("/")
            name = vod.find('a').text
            if not any(d['type_name'] == name for d in result['class']):
                result['class'].append({'type_id': id, 'type_name': name})
        return result

    def categoryContent(self, cid, pg, filter, ext):
        result = {}
        videos = []
        if str(pg or 1) == '1':
            url = xurl + cid
        else:
            url = xurl + cid + '-' + str(pg)

        
        res = requests.get(url=url, headers=headerx, timeout=12)
        res.encoding = "utf-8"
        res = res.text

        doc = BeautifulSoup(res, "html.parser")
        vodss = doc.find('ul', class_='row row-space8 row-m-space8')
        vods = vodss.find_all('li') if vodss else []
        for vod in vods:
            name = vod.select_one('section a')['title']
            id = vod.select_one('section a')['href']
            remarks = vod.select_one('section a span small').text
            pic = vod.select_one('section a img')['src']
            video = {
                "vod_id": id,
                "vod_name": name,
                "vod_pic": pic,
                "vod_remarks": remarks
            }
            videos.append(video)

        result['list'] = videos
        result['page'] = pg
        result['pagecount'] = 9999
        result['limit'] = 90
        result['total'] = 999999
        return result

    def detailContent(self, ids):
        did = ids[0].replace("voddetail", "v")
        videos = []
        result = {}
        res = requests.get(url=xurl + did, headers=headerx, timeout=12)
        res.encoding = "utf-8"
        res = res.text
        source_match = re.search(r'"","url":"(.*?)"', res)
        if source_match:
            purl = source_match.group(1).replace("\\", "")
            videos.append({
                "vod_id": did,
                "vod_name": '',
                "vod_pic": "",
                "type_name": "",
                "vod_year": "",
                "vod_area": "",
                "vod_remarks": "",
                "vod_actor": "",
                "vod_director": "",
                "vod_content": "",
                "vod_play_from": '直鏈播放',
                "vod_play_url": "播放$" + purl
            })

        result['list'] = videos
        return result

    def playerContent(self, flag, id, vipFlags):

        result = {}
        result["parse"] = 0
        result["playUrl"] = ''
        result["url"] = id
        result["header"] = headerx
        return result

    def searchContent(self, key, quick, pg='1'):
        return self.searchContentPage(key, quick, str(pg or 1))

    def searchContentPage(self, key, quick, page):
        result = {}
        

        header2 = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 6.1; WOW64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/50.0.2661.87 Safari/537.36',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8,en-GB;q=0.7,en-US;q=0.6'
        }
        
        res = requests.get(xurl + '/s/page/' + str(page) + '/wd/' + key, headers=header2, timeout=12)
        res.encoding = "utf-8"
        res = res.text
        videos = []
        doc = BeautifulSoup(res, "html.parser")
        vodss = doc.find('ul', class_='row row-space8 row-m-space8')
        vods = vodss.find_all('li') if vodss else []
        for vod in vods:
            name = vod.select_one('section a')['title']
            id = vod.select_one('section a')['href']
            remarks = vod.select_one('section a span small').text
            pic = vod.select_one('section a img')['src']
            video = {
                "vod_id": id,
                "vod_name": name,
                "vod_pic": pic,
                "vod_remarks": remarks
            }
            videos.append(video)
        result['list'] = videos
        result['page'] = page
        result['pagecount'] = 9999
        result['limit'] = 90
        result['total'] = 999999
        return result

    def localProxy(self, params):
        if params['type'] == "m3u8":
            return self.proxyM3u8(params)
        elif params['type'] == "media":
            return self.proxyMedia(params)
        elif params['type'] == "ts":
            return self.proxyTs(params)
        return None
