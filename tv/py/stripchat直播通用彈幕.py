# coding=utf-8
#!/usr/bin/python
import base64
from datetime import datetime, timedelta
from functools import lru_cache
import json
import random
import re
import sys
import threading
import time
from urllib.parse import quote, urlparse

import requests
from urllib3.util.retry import Retry

from base.spider import Spider

sys.path.append("..")


class Spider(Spider):

  def init(self, extend="{}"):
    self.create_session_with_retry()

    self.dynamic_urls = [
        "https://zh.stripchat.global",
        "https://zh.stripchat.com",
        "https://zh.stripol.com",
    ]

    self.Doppiocdn = "doppiocdn.org"
    user_agent = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:153.0) Gecko/20100101"
        " Firefox/153.0"
    )
    self.headers = {
        "User-Agent": user_agent,
        "Accept-Language": "zh,en;q=0.5",
    }

    self.host = self.dynamic_urls[0]
    self._update_headers_for_host(self.host)

    self.stripchat_preferredVideoCodec = "H264"  # 可選H264或AV1
    self.stripchat_key = "YzWScuyQRGAGcxx1KIJmiQ7BY9Vi35ftwLqUOVO8uoo="
    self.stripchat_pkey = "Fq6m2TO2ZeBkRPm9"
    self.stripchat_play = "0 0"
    # 👈 修復：記錄當前彈幕房間，供線程存活判斷用
    self.danmu_active_room = ''
    self.danmu_cache = {}
    self.danmu_threads = {}
    self.danmu_lock = threading.Lock()

  def _update_headers_for_host(self, host_url):
    """根據當前使用的 Host 刷新請求頭"""
    self.host = host_url
    self.headers["Origin"] = host_url
    self.headers["Referer"] = f"{host_url}/"
    self.json_headers = {
        **self.headers,
        "Accept": "application/json, text/plain, */*",
    }

  def _request_with_failover(self, path, timeout=(3, 5)):
    """逐個域名嘗試請求列表/詳情，直到成功爲止"""
    urls_to_try = list(self.dynamic_urls)
    if self.host in urls_to_try:
      urls_to_try.remove(self.host)
      urls_to_try.insert(0, self.host)

    last_error = None

    for domain in urls_to_try:
      clean_domain = domain.strip().rstrip('/')
      full_url = (
          f'{clean_domain}{path}' if path.startswith('/') else f'/{path}'
      )

      headers = {
          **self.headers,
          'Origin': clean_domain,
          'Referer': f'{clean_domain}/',
          'Accept': 'application/json, text/plain, */*',
      }

      try:
        response = self.session.get(full_url, headers=headers, timeout=timeout)
        if response.status_code == 200:
          data = response.json()
          if isinstance(data, dict):
            if self.host != clean_domain:
              self.log(f'[HOST] 切換可用域名爲: {clean_domain}')
              self._update_headers_for_host(clean_domain)
            return data
        else:
          self.log(
              f'[HOST] 域名 {clean_domain} 請求失敗，狀態碼: {response.status_code}，嘗試下一個...'
          )
      except Exception as e:
        self.log(f'[HOST] 域名 {clean_domain} 訪問異常: {e}，嘗試下一個...')
        last_error = e
        continue

    self.log(f'[HOST] 所有域名均訪問失敗! 最後一次錯誤: {last_error}')
    return {}

  def getName(self):
    return 'StripChat'

  def isVideoFormat(self, url):
    pass

  def manualVideoCheck(self):
    pass

  def destroy(self):
    # 👈 修復：退出時停掉所有彈幕線程
    self.danmu_active_room = ''
    with self.danmu_lock:
      threads = list(self.danmu_threads.items())
      self.danmu_threads.clear()
    for rid, (t, evt) in threads:
      try:
        evt.set()
        t.join(timeout=1.0)
      except Exception:
        pass

  def homeVideoContent(self):
    pass

  def datetime_utc8(self, strTime, outFormat):
    # 👈 修復：容錯空值/非法格式，不再拋異常
    try:
      dt = datetime.strptime(str(strTime), '%Y-%m-%dT%H:%M:%SZ')
    except Exception:
      return ''
    return (dt + timedelta(hours=8)).strftime(outFormat)

  def homeContent(self, filter):
    CLASSES = [
        {'type_name': '女主播', 'type_id': 'girls'},
        {'type_name': '情侶', 'type_id': 'couples'},
        {'type_name': '男主播', 'type_id': 'men'},
        {'type_name': '跨性別', 'type_id': 'trans'},
    ]
    VALUE = [
        {'n': '新主播', 'v': 'autoTagNew'},
        {'n': '推薦', 'v': 'recommended'},
        {'v': 'fuckMachine', 'n': '炮機'},
        {'n': '青年', 'v': 'ageTeen'},
        {'n': 'VR', 'v': 'autoTagVr'},
        {'n': '亞洲人', 'v': 'ethnicityAsian'},
        {'n': '🇨🇳中國', 'v': 'tagLanguageChinese'},
        {'n': '🇯🇵日本', 'v': 'tagLanguageJapanese'},
        {'n': '🇰🇷韓國', 'v': 'tagLanguageKorean'},
        {'n': '🇻🇳越南', 'v': 'tagLanguageVietnamese'},
        {'v': 'tagLanguageUkrainian', 'n': '🇺🇦烏克蘭'},
        {'v': 'tagLanguageRussianSpeaking', 'n': '🇷🇺俄羅斯'},
        {'v': 'tagLanguageUSModels', 'n': '🇺🇸美國'},
        {'v': 'tagLanguageColombian', 'n': '🇨🇴哥倫比亞'},
        {'v': 'tagLanguageGermanSpeaking', 'n': '🇩🇪德國'},
        {'v': 'tagLanguageFrench', 'n': '🇫🇷法國'},
        {'v': 'tagLanguageUKModels', 'n': '🇬🇧英國'},
        {'v': 'tagLanguageCanadian', 'n': '🇨🇦加拿大'},
        {'v': 'tagLanguageMexican', 'n': '🇲🇽墨西哥'},
        {'v': 'ethnicityIndian', 'n': '🇮🇳印度'},
        {'v': 'tagLanguageVenezuelan', 'n': '🇻🇪委內瑞拉'},
        {'v': 'tagLanguageRomanian', 'n': '🇷🇴羅馬尼亞'},
        {'v': 'tagLanguageAfrican', 'n': '🌍非洲'},
        {'v': 'tagLanguageSpanishSpeaking', 'n': '🇪🇸西班牙'},
        {'v': 'ethnicityMiddleEastern', 'n': '🇸🇦🇦🇪阿拉伯'},
        {'v': 'tagLanguageKenyan', 'n': '🇰🇪肯尼亞'},
        {'v': 'tagLanguageSouthAfrican', 'n': '🇿🇦南非'},
        {'v': 'tagLanguageBrazilian', 'n': '🇧🇷巴西'},
        {'v': 'tagLanguageThai', 'n': '🇹🇭泰國'},
        {'v': 'tagLanguageItalian', 'n': '🇮🇹意大利'},
        {'n': '亞洲', 'v': 'ethnicityAsian'},
        {'n': '白人', 'v': 'ethnicityWhite'},
        {'n': '拉丁', 'v': 'ethnicityLatino'},
        {'n': '混血', 'v': 'ethnicityMultiracial'},
        {'n': '印度', 'v': 'ethnicityIndian'},
        {'n': '阿拉伯', 'v': 'ethnicityMiddleEastern'},
        {'n': '黑人', 'v': 'ethnicityEbony'},
        {'n': '✨新主播', 'v': 'autoTagNew'},
        {'n': 'VR直播', 'v': 'autoTagVr'},
        {'n': '18+', 'v': 'ageTeen'},
        {'n': '鮮嫩青年22+', 'v': 'ageYoung'},
        {'n': '學生', 'v': 'subcultureStudent'},
        {'n': '口交', 'v': 'doBlowjob'},
        {'n': '深喉', 'v': 'doDeepThroat'},
        {'n': '戀足', 'v': 'doFootFetish'},
        {'n': '互動玩具', 'v': 'autoTagInteractiveToy'},
        {'n': '自慰', 'v': 'doMasturbation'},
        {'n': '肛交', 'v': 'doAnal'},
        {'n': '潮吹', 'v': 'doSquirt'},
        {'n': '狗式', 'v': 'doDoggyStyle'},
        {'n': 'Cosplay', 'v': 'doCosplay'},
        {'n': 'RolePlay', 'v': 'doRolePlay'},
    ]
    VALUE_MEN = [
        {'n': '情侶', 'v': 'sexGayCouples'},
        {'n': '直男', 'v': 'orientationStraight'},
    ]
    TIDS = ('girls', 'couples', 'men', 'trans')
    filters = {
        tid: [{'key': 'tag', 'value': VALUE_MEN + VALUE if tid == 'men' else VALUE}]
        for tid in TIDS
    }
    return {'class': CLASSES, 'filters': filters}

  def _parse_status_remark(self, is_live, status, viewers=0):
    if not is_live or status == 'off':
      status_text = '⚫ 已下播'
    elif status == 'public':
      status_text = '🔴 直播中'
    else:
      status_text = '🎫 門票房'

    return f'👤 {viewers}人 | {status_text}' if viewers else status_text

  def categoryContent(self, tid, pg, filter, extend):
    try:
      pg_str = str(pg)
      page_num = int(pg_str)

      # 搜索場景邏輯
      if tid.startswith('search '):
        _, tag, key = tid.split(maxsplit=2)
        path = f'/api/front/v4/models/search/group/username?query={key}&limit=900&primaryTag={tag}'
        rsp = self._request_with_failover(path)

        videos = []
        for u in rsp.get('models', []):
          if not u.get('isLive'):
            continue
          viewers = u.get('viewersCount', 0)
          is_live = u.get('isLive', False)
          status = u.get('status', 'off')

          remark = self._parse_status_remark(is_live, status, viewers)
          videos.append({
              'vod_id': str(u['id']),
              'vod_name': (
                  f"{self.country_code_to_flag(str(u.get('country', '')))}{u['username']}"
              ),
              'vod_pic': (
                  f"https://img.{self.Doppiocdn}/snapshot/{u['id']}/{u.get('snapshotTimestamp', '')}"
              ),
              'style': {'type': 'rect', 'ratio': 1.78},
              'vod_remarks': remark,
          })

        return {
            'list': videos,
            'page': pg_str,
            'pagecount': '1',
            'limit': '900',
            'total': str(len(videos)),
        }

      # 普通分類列表場景邏輯
      limit = 60
      offset = limit * (page_num - 1)
      path = f'/api/front/models?improveTs=false&removeShows=false&limit={limit}&offset={offset}&primaryTag={tid}&sortBy=stripRanking&rcmGrp=A&rbCnGr=true&prxCnGr=false&nic=false'
      if 'tag' in extend and extend['tag']:
        path += f'&filterGroupTags=[["{extend["tag"]}"]]'

      rsp = self._request_with_failover(path)

      videos = []
      for v in rsp.get('models', []):
        is_live = v.get('isLive', False)
        status = v.get('status', 'public')
        viewers = v.get('viewersCount', 0)

        remark = self._parse_status_remark(is_live, status, viewers)

        videos.append({
            'vod_id': str(v['id']),
            'vod_name': (
                f"{self.country_code_to_flag(str(v.get('country', '')))}{v['username']}"
            ),
            'vod_pic': (
                f"https://img.{self.Doppiocdn}/snapshot/{v['id']}/{v.get('snapshotTimestamp', '')}"
            ),
            'vod_remarks': remark,
        })

      total = int(rsp.get('filteredCount', 0))
      pagecount = (total + limit - 1) // limit if total > 0 else 1

      return {
          'list': videos,
          'page': pg_str,
          'pagecount': str(pagecount),
          'limit': str(limit),
          'total': str(total),
      }
    except Exception as e:
      self.log(f'獲取分類內容失敗: {e}')
      return {
          'list': [],
          'page': str(pg),
          'pagecount': '1',
          'limit': '60',
          'total': '0',
      }

  def detailContent(self, array):
    model_id = array[0]

    try:
      path = f'/api/front/v2/models/{model_id}/cam'
      rsp = self._request_with_failover(path)

      info = rsp.get('cam', {})
      user = rsp.get('user', {}).get('user', {})
      uid = str(user.get('id', model_id))
      username = str(user.get('username', ''))
      isLive = user.get('isLive', False)

      oldName = self.stripchat_play.rsplit(' ', 1)[-1]
      if model_id != oldName:
        timestp = int(time.time())
        self.stripchat_play = f'0 {timestp} {model_id}'
      flag = self.country_code_to_flag(str(user.get('country', '')).strip())

      remark = '🔴 直播中' if isLive else '⚫ 已下播'
      show = info.get('show') or info.get('groupShowAnnouncement')
      if show:
        startAt = show.get('createdAt') or show.get('startAt')
        if startAt:
          remark = (
              f"🎫 購票表演始於 {self.datetime_utc8(startAt, '%m月%d日 %H:%M')}"
          )

      director = f'{flag}{username if username else model_id}'
      # 👈 修復：詳情階段先拉一次歷史聊天，desc 不再是空的；同時預熱彈幕線程
      try:
        if isLive:
          self.start_danmu(uid)
          self.fetch_chat_once(uid)
      except Exception as e:
        self.log(f'詳情預取彈幕失敗: {e}')
      desc = self.get_danmaku_desc(uid)

      vod_play_from = '高清HD[主]$$$高清HD[備]$$$標清線路二$$$標清線路三'
      vod_play_url = (
          f'主線路${uid}$$$備用主線路${uid}_media$$$備用線路二$lemon_{uid}$$$備用線路三$sacf_{uid}'
      )

      return {
          'list': [{
              'vod_id': model_id,
              'vod_name': str(info.get('topic', ''))[:80] or username,
              'vod_pic': str(user.get('avatarUrl', '')),
              'vod_director': director,
              'vod_content': desc,
              'vod_remarks': remark,
              'vod_play_from': vod_play_from,
              'vod_play_url': vod_play_url,
          }]
      }
    except Exception as e:
      self.log(f'獲取詳情失敗: {e}')
      return {'list': []}

  def searchContent(self, key, quick, pg='1'):
    if int(pg) > 1:
      return {}
    return {
        'list': [
            {
                'vod_id': f'search {t["type_id"]} {key}',
                'vod_name': t['type_name'],
                'vod_tag': 'folder',
            }
            for t in self.homeContent(False).get('class', [])
        ]
    }

  PSCH_PATTERN = re.compile(r'#EXT-X-MOUFLON:PSCH:v2:(\S+)')

  def _extract_psch_keys(self, master_text):
    """從 master 播放列表裡取出當前有效的 PSCH 密鑰池。
    stripchat 會在 master m3u8 頂部列出一批 `#EXT-X-MOUFLON:PSCH:v2:<key>`，
    只有池內的 key 作爲 pkey 才能拿到真正的直播分片。
    """
    return self.PSCH_PATTERN.findall(master_text or '')

  def _pick_pkey(self, master_text):
    """挑一個有效 pkey：池裡有內置 key 就複用，否則換成池裡第一個。
    👈 關鍵修復：原來 pkey 是硬編碼常量，一旦被服務端輪換出池，
    CDN 不會報錯，而是返回一段不含 MOUFLON:URI 的「廣告佔位」播放列表，
    表現就是「有時候能播、有時候播不了/黑屏」。
    """
    keys = self._extract_psch_keys(master_text)
    if not keys:
      return self.stripchat_pkey
    if self.stripchat_pkey in keys:
      return self.stripchat_pkey
    self.log(f'[PKEY] 內置密鑰已失效，輪換爲: {keys[0]}')
    self.stripchat_pkey = keys[0]
    return keys[0]

  def _with_auth(self, variant_url, pkey):
    """去掉變體連結上舊的鑑權參數後直接回傳。
    實測：不帶 pkey/psch 的同一變體 m3u8 回 200 且為真實直播清單，
    附加 pkey 後反而回 403，因此不再補 pkey/psch/preferredVideoCodec。"""
    return re.sub(r'&?(psch|pkey|preferredVideoCodec)=[^&]*', '', variant_url)

  def _get_master(self, master_url):
    """拉 master 播放列表並同步刷新 pkey"""
    text = self.session_get(master_url, timeout=(5, 10)).text
    pkey = self._pick_pkey(text)
    return text, pkey

  def _stream_proxy(self):
    base = self.getProxyUrl()
    if 'siteKey=' not in base:
      base += ('&' if '?' in base else '?') + 'siteKey=' + quote('stripchat直播通用弹幕-py', safe='')
    return base

  def playerContent(self, flag, id, vipFlags):
    urls = []
    try:
      sid = id.split('_')[-1]
      self.start_danmu(sid)

      headers = {
          'User-Agent': self.headers.get('User-Agent'),
          'Origin': self.host,
          'Referer': f'{self.host}/',
      }

      # --- 線路2: stripchat.global（直連播放，不帶鑑權參數） ---
      if id.startswith('lemon'):
        rsp = self.session_get(
            f'https://edge-hls.growcdnssedge.com/hls/{sid}/master/{sid}_auto.m3u8?playlistType=standard',
            timeout=(5, 10),
        ).text
        lines = rsp.strip().split('\n')
        for i, line in enumerate(lines):
          if '#EXT-X-STREAM-INF' in line:
            qn_start = line.find('NAME="') + 6
            qn = line[qn_start : line.find('"', qn_start)]
            urls.extend([qn, lines[i + 1]])

      # --- 線路3: StripOl（直連播放，不帶鑑權參數） ---
      elif id.startswith('sacf'):
        rsp = self.session_get(
            f'https://edge-hls.sacfedge.com/hls/{sid}/master/{sid}_auto.m3u8?playlistType=standard',
            timeout=(5, 10),
        ).text
        lines = rsp.strip().split('\n')
        for i, line in enumerate(lines):
          if '#EXT-X-STREAM-INF' in line:
            qn_start = line.find('NAME="') + 6
            qn = line[qn_start : line.find('"', qn_start)]
            urls.extend([qn, lines[i + 1]])

      # --- 新線路: doppiocdn.media (主線路2) ---
      elif id.endswith('_media'):
        real_sid = id[:-6]  # 去掉_media後綴
        rsp, pkey = self._get_master(
            f'https://edge-hls.doppiocdn.media/hls/{real_sid}/master/{real_sid}_auto.m3u8?playlistType=standard'
        )
        lines = rsp.strip().split('\n')
        for i, line in enumerate(lines):
          if '#EXT-X-STREAM-INF' in line:
            qn_start = line.find('NAME="') + 6
            qn = line[qn_start : line.find('"', qn_start)]
            full_url = self._with_auth(lines[i + 1], pkey)
            urls.extend([qn, f'{self._stream_proxy()}&url={quote(full_url)}'])

      # --- 線路1: StripChat (主線路, doppiocdn.org) ---
      else:
        rsp, pkey = self._get_master(
            f'https://edge-hls.{self.Doppiocdn}/hls/{sid}/master/{sid}_auto.m3u8?playlistType=standard'
        )
        lines = rsp.strip().split('\n')
        for i, line in enumerate(lines):
          if '#EXT-X-STREAM-INF' in line:
            qn_start = line.find('NAME="') + 6
            qn = line[qn_start : line.find('"', qn_start)]
            full_url = self._with_auth(lines[i + 1], pkey)
            urls.extend([qn, f'{self._stream_proxy()}&url={quote(full_url)}'])

      # 關聯彈幕請求接口
      return {
          'url': urls,
          'parse': 0,
          'position': '0',
          'header': headers,
          'danmaku': f'{self._stream_proxy()}&type=danmu&room={sid}',
      }
    except Exception as e:
      self.log(f'播放失敗 {id}: {e}')
      return {'url': urls, 'parse': 0}

  def update_vod(self, username):
    """👈 修復：刷新詳情時剔除 vod_play_from / vod_play_url。
    殼對 refresh&type=vod 是增量合併，帶上線路字段會把「主線路」一遍遍追加到選集裡。
    """
    try:
      content_data = self.detailContent([username]).get('list')[0]
      content_data.pop('vod_play_from', None)
      content_data.pop('vod_play_url', None)
      payload = {'json': json.dumps(content_data, ensure_ascii=False)}
      for base in (
          [self.base_url] if self.base_url else self.get_action_bases()
      ):
        try:
          self.post(base + '/action?do=refresh&type=vod', data=payload)
          self.base_url = base
          break
        except Exception:
          continue
    except Exception as e:
      self.log(f'刷新詳情失敗: {e}')

  def xml_escape(self, text):
    return str(text or '').replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')

  def proxy_danmu(self, room_id):
    """輸出 Bilibili 風格彈幕 XML。
    👈 修復：p 的第一段改用真實相對秒數（按 createdAt 計算），不再是 i*1.5 假時間軸
    """
    try:
      room_id = str(room_id)
      with self.danmu_lock:
        cache = self.danmu_cache.get(room_id, {})
        items = list(cache.get('msg', []))

      # 以最新一條消息的時間爲 0 點，計算每條相對偏移
      times = []
      for it in items:
        ts = 0
        try:
          dt = datetime.strptime(str(it.get('time')), '%Y-%m-%dT%H:%M:%SZ')
          ts = (dt + timedelta(hours=8)).timestamp()
        except Exception:
          ts = 0
        times.append(ts)
      base_ts = max(times) if times else 0

      xml = [
          '<?xml version="1.0" encoding="UTF-8"?>',
          '<i>',
          '\t<chatserver>chat.stripchat.local</chatserver>',
          '\t<chatid>88888888</chatid>',
          '\t<mission>0</mission>',
          '\t<maxlimit>99999</maxlimit>',
          '\t<state>0</state>',
          '\t<real_name>0</real_name>',
          '\t<source>stripchat</source>',
      ]

      for i, item in enumerate(items[-100:]):
        text = self.xml_escape(
            (str(item.get('user', '')) + ': ' if item.get('user') else '')
            + str(item.get('text', ''))
        )
        pos = max(0.0, round(base_ts - times[i], 1)) if base_ts else round(i * 1.5, 1)
        color = (
            '16777215'
            if random.random() > 0.1
            else str(random.randint(0, 0xFFFFFF))
        )
        xml.append(f'\t<d p="{pos},1,25,{color},0">{text}</d>')

      xml.append('</i>')
      return [200, 'text/xml', '\n'.join(xml)]
    except Exception as e:
      self.log(f'彈幕輸出失敗: {e}')
      return [200, 'text/xml', '<?xml version="1.0" encoding="UTF-8"?><i></i>']

  def localProxy(self, param):
    type = param.get('type', '')

    if type == 'danmu':
      return self.proxy_danmu(str(param.get('room', '')))

    url = param['url']
    if type == 'media':
      data = self.session_get(url, timeout=(5, 15))
      return [200, 'video/mp4', data.content]

    rsp = self.session_get(url)
    oldCode, oldtmp, username = self.stripchat_play.rsplit(' ')
    timestp = int(time.time())
    is_time_up = (timestp - 30) > int(oldtmp)
    is_code_changed = int(oldCode) != 0 and rsp.status_code != int(oldCode)
    if is_time_up or is_code_changed:
      self.stripchat_play = f'{rsp.status_code} {timestp} {username}'
      # 👈 修復：只刷新當前正在播放的房間，避免把別的主播詳情推進當前頁面
      if username and (
          not self.danmu_active_room or username == str(self.danmu_active_room)
      ):
        self.log('計劃更新')
        # 詳情刷新放後臺線程，不阻塞播放器取 m3u8 的關鍵路徑
        threading.Thread(
            target=self.update_vod, args=(username,), daemon=True
        ).start()
      if is_code_changed:
        self.log('code變更')
        # 👈 修復：不再直接喂 404 殺播放器；先重試一次原地址
        try:
          rsp2 = self.session_get(url, timeout=(5, 10))
          if rsp2.status_code == 200:
            rsp = rsp2
        except Exception:
          pass
    if rsp.status_code == 403:
      rsp = self.session_get(
          re.sub(r'(_\d+p\d*)?\.m3u8', '_160p_blurred.m3u8', url)
      )
    if rsp.status_code != 200:
      return [404, 'text/plain', '']

    # 👈 關鍵修復：pkey 失效時 CDN 不報錯，而是返回一段不含 MOUFLON:URI 的
    # 「廣告佔位」播放列表（#EXT-X-MOUFLON-ADVERT / PLAYLIST-TYPE:VOD），
    # 播放器就會卡住或黑屏。檢測到這種情況就回 master 換新 pkey 重拉。
    if self._is_advert_playlist(rsp.text):
      self.log('[PKEY] 檢測到佔位播放列表，嘗試輪換 pkey 重取')
      fixed = self._retry_with_fresh_pkey(url)
      if fixed is not None:
        rsp = fixed

    if rsp.status_code != 200:
      return [404, 'text/plain', '']
    data = (
        self.process_m3u8(rsp.text)
        if '#EXT-X-MOUFLON:URI:' in rsp.text
        else rsp.text
    )
    # 👈 注意：MIME 必須是完整合法的 application/vnd.apple.mpegurl，
    # ExoPlayer 嚴格按此類型判斷"這是需要週期刷新的直播播放列表"；
    # 拼錯會導致它不刷新列表、播完初始窗口(約6秒)就停。
    return [200, 'application/vnd.apple.mpegurl', data]

  def _is_advert_playlist(self, text):
    """pkey 無效/失效時 CDN 返回的佔位列表特徵：有 ADVERT 標記且沒有加密分片行"""
    if not text or '#EXTM3U' not in text:
      return False
    if '#EXT-X-MOUFLON:URI:' in text:
      return False
    return '#EXT-X-MOUFLON-ADVERT' in text or '#EXT-X-PLAYLIST-TYPE:VOD' in text

  MODEL_ID_PATTERN = re.compile(r'/(\d{4,})[/_]')

  def _retry_with_fresh_pkey(self, variant_url):
    """從 variant URL 反推 master，重新取 PSCH 池換 pkey 後重拉一次"""
    try:
      m = self.MODEL_ID_PATTERN.search(urlparse(variant_url).path)
      if not m:
        return None
      sid = m.group(1)
      hosts = [
          f'https://edge-hls.{self.Doppiocdn}',
          'https://edge-hls.doppiocdn.com',
          'https://edge-hls.doppiocdn.net',
          'https://edge-hls.doppiocdn.media',
      ]
      for h in hosts:
        try:
          master = self.session_get(
              f'{h}/hls/{sid}/master/{sid}_auto.m3u8?playlistType=standard',
              timeout=(5, 10),
          ).text
        except Exception:
          continue
        keys = self._extract_psch_keys(master)
        for k in keys:
          if k == self.stripchat_pkey:
            continue
          new_url = self._with_auth(variant_url, k)
          try:
            r = self.session_get(new_url, timeout=(5, 10))
          except Exception:
            continue
          if r.status_code == 200 and not self._is_advert_playlist(r.text):
            self.stripchat_pkey = k
            self.log(f'[PKEY] 輪換成功: {k}')
            return r
      return None
    except Exception as e:
      self.log(f'[PKEY] 輪換失敗: {e}')
      return None

  URL_PATTERN = re.compile(
      r'https://media-hls\.doppiocdn\.\w+/b-hls-\d+/media\.mp4'
  )
  MAP_URI_PATTERN = re.compile(r'URI=["\']?(https?://[^\s"\'<>]+)["\']?')
  MOUFLON_TAIL_PATTERN = re.compile(r'(_part\d+)?\.mp4$')

  def process_m3u8(self, content):
    lines = content.strip().split('\n')
    for i, line in enumerate(lines):
      if line.startswith('#EXT-X-MOUFLON:URI:') and 'media.mp4' in lines[i + 1]:
        # 👈 加固：單條分片解密失敗不再讓整個播放列表報錯，跳過即可
        try:
          mouflon = line.split(':', 2)[2].strip()
          encrypted = self.MOUFLON_TAIL_PATTERN.sub('', mouflon).rsplit('_', 2)[1]
          new_url = mouflon.replace(
              encrypted, self._decode(encrypted[::-1], self.stripchat_key)
          )
          proxy_url = f'{self._stream_proxy()}&type=media&url={quote(new_url)}'
          lines[i + 1] = self.URL_PATTERN.sub(proxy_url, lines[i + 1])
        except Exception as e:
          self.log(f'分片解密跳過: {e}')
          continue
      elif line.startswith('#EXT-X-MAP:URI'):
        match = self.MAP_URI_PATTERN.search(line)
        if match:
          original_url = match.group(1)
          proxy_url = (
              f'{self._stream_proxy()}&type=media&url={quote(original_url)}'
          )
          lines[i] = line.replace(original_url, proxy_url)
    return '\n'.join(lines)

  def country_code_to_flag(self, code):
    return (
        ''.join(
            chr(ord(c.upper()) - ord('A') + 0x1F1E6)
            for c in code
            if len(code) == 2 and code.isalpha()
        )
        if len(code) == 2 and code.isalpha()
        else code
    )

  @staticmethod
  @lru_cache(maxsize=20)
  def _decode(encrypted_b64: str, key_b64: str) -> str:
    encrypted_b64 += '=' * (4 - len(encrypted_b64) % 4)
    key_bytes = base64.b64decode(key_b64)
    encrypted = base64.b64decode(encrypted_b64)
    decrypted = bytearray(len(encrypted))
    for i in range(len(encrypted)):
      decrypted[i] = encrypted[i] ^ (key_bytes[i % len(key_bytes)] & 0xFF)
    return decrypted.decode('utf-8')

  def create_session_with_retry(self):
    self.session = requests.Session()
    retry = Retry(
        total=2,
        backoff_factor=0.2,
        status_forcelist=[408, 429, 500, 502, 503, 504],
        raise_on_status=False,
    )
    adapter = requests.adapters.HTTPAdapter(
        max_retries=retry, pool_connections=20, pool_maxsize=50, pool_block=False
    )
    self.session.mount('http://', adapter)
    self.session.mount('https://', adapter)

  def session_get(self, url, headers=None, stream=False, timeout=(3, 5)):
    return self.session.get(
        url,
        headers=self.headers if headers is None else headers,
        timeout=timeout,
        stream=stream,
        allow_redirects=True,
    )

  def start_danmu(self, room_id):
    try:
      room_id = str(room_id)
      self.danmu_active_room = room_id
      entry = self.danmu_threads.get(room_id)
      if entry:
        t, _ = entry
        if t.is_alive():
          self.log(f'彈幕線程已存在: {room_id}')
          return
      for rid, (ot, stop_evt) in list(self.danmu_threads.items()):
        if rid == room_id:
          continue
        if ot.is_alive():
          self.log(f'正在關閉其他房間彈幕線程: {rid}')
          stop_evt.set()
          ot.join(timeout=1.0)
        del self.danmu_threads[rid]
      stop_event = threading.Event()
      t = threading.Thread(
          target=self._danmu_poll_worker,
          args=(room_id, stop_event),
          daemon=True,
      )
      self.danmu_threads[room_id] = (t, stop_event)
      t.start()
      self.log(f'彈幕線程啓動: {room_id}')
    except Exception as e:
      self.log(f'彈幕線程啓動失敗: {e}')

  def _danmu_poll_worker(self, room_id, stop_event):
    """
    👈 修復要點：刪掉了原來每圈檢查 {base_url}/media 的"自殺邏輯"。
    該端點不存在/state 恆爲 false，導致線程啓動幾秒後必然退出。
    現在線程只由兩種方式結束：
      1. 切換房間/destroy 時外部 stop_event.set()
      2. 連續多次拉取失敗（網絡徹底不可用）才自動退出，之後可由下次 start_danmu 重啓
    """
    fail_count = 0
    while True:
      if self.danmu_active_room != room_id:
        break
      try:
        got_new = self.fetch_chat_once(room_id)
        fail_count = 0
        # 有新消息時刷新彈幕文件 + 節流追加到詳情簡介
        if got_new:
          self.refresh_desc_if_needed(room_id)
          if stop_event.wait(2):
            break
          continue
      except Exception as e:
        fail_count += 1
        self.log(f'彈幕輪詢異常 {room_id}: {e}')
        if fail_count >= 10:
          self.log(f'連續失敗過多次，彈幕線程退出: {room_id}')
          break
      if stop_event.wait(5):
        break
    self.log(f'彈幕線程結束: {room_id}')

  def fetch_chat_once(self, room_id):
    """拉一次聊天，返回新增條數。👈 修復：oldId 提前初始化，防 UnboundLocalError"""
    room_id = str(room_id)
    path = f'/api/front/v2/models/{room_id}/chat?source=regular&uniq={int(time.time()*1000)}'
    data = self._request_with_failover(path)

    arr = data.get('messages') if isinstance(data, dict) else []
    if not isinstance(arr, list):
      return 0
    newId, newMsg = 0, []
    oldId = 0
    isFirst = False
    with self.danmu_lock:
      cache = self.danmu_cache.get(room_id, {})
      oldId = cache.get('id', 0)
      isFirst = not bool(oldId)
      cacheMsg = cache.get('msg', [])
      seen = {int(m.get('id', 0)) for m in cacheMsg}
      for raw in reversed(arr):
        try:
          mid = int(raw.get('id', 0))
        except Exception:
          continue
        if oldId and mid <= oldId:
          break
        if not newId:
          newId = mid
        if mid in seen:
          continue
        item = self.normalize_chat_message(raw)
        if not item:
          continue
        item['_mid'] = mid
        newMsg.append(item)
      if newId:
        if newMsg:
          cacheMsg = newMsg + cacheMsg
          cacheMsg = cacheMsg[:30]
        self.danmu_cache[room_id] = {'id': newId, 'msg': cacheMsg}
    if newMsg:
      if isFirst or self._updating_desc:
        # 首次拉取是歷史填充；刷新簡介途中不重複推送實時彈幕
        return len(newMsg)
      # 輪詢到新彈幕時刷新彈幕文件並實時推送
      self.call_local_action('do=refresh&type=danmaku', '刷新彈幕')
      for m in reversed(newMsg):
        m.pop('_mid', None)
        self.send_live_danmaku(m)
        time.sleep(0.05)
    return len(newMsg)

  _desc_refresh_ts = 0
  _updating_desc = False

  def refresh_desc_if_needed(self, room_id, force=False):
    """有新彈幕後節流刷新詳情頁簡介。
    👈 修復兩個迴歸：
      1. 原來用 self.stripchat_play 取房間號 —— 這個字段會被 localProxy/其他房間
         的 detailContent 覆蓋，導致把「別的主播」的詳情推給當前頁面（選集裡出現
         別人的直播）。現在直接用輪詢線程自己的 room_id。
      2. 原來整包 payload 帶 vod_play_from / vod_play_url，殼的 refresh 是「合併」
         而非「替換」，每刷新一次就往選集裡追加一組線路 → 出現多個「主線路」。
         現在刷新只攜帶簡介相關字段，播放線路交給首次 detailContent，不再重複下發。
    """
    now = int(time.time())
    if not force and (self._updating_desc or now - self._desc_refresh_ts < 15):
      return False
    room_id = str(room_id)
    # 只刷新當前正在播放的房間，房間已切換則直接放棄
    if self.danmu_active_room and room_id != str(self.danmu_active_room):
      return False
    self._updating_desc = True
    self._desc_refresh_ts = now
    try:
      desc = self.get_danmaku_desc(room_id)
      if not desc:
        return False
      # 僅下發簡介字段，絕不帶 vod_play_from / vod_play_url，避免選集被追加
      content_data = {
          'vod_id': room_id,
          'vod_content': desc,
      }
      payload = {'json': json.dumps(content_data, ensure_ascii=False)}
      ok = False
      for base in (
          [self.base_url] if self.base_url else self.get_action_bases()
      ):
        try:
          self.post(base + '/action?do=refresh&type=vod', data=payload)
          self.base_url = base
          ok = True
          break
        except Exception:
          continue
      self.log(f'簡介彈幕刷新: {ok}')
      return ok
    except Exception as e:
      self.log(f'簡介刷新失敗: {e}')
      return False
    finally:
      self._updating_desc = False

  def replace_emoji(self, text: str) -> str:
    emoji_map = {
        ':heart:': '❤️',
        ':dancing:': '💃',
        ':thumbsup:': '👍',
        ':flower:': '🌹',
        ':lol:': '😄',
        ':flirt:': '😉',
        ':devil:': '😈',
        ':hideeyes:': '🙈',
        ':ask:': '❓',
        ':inlove:': '😍',
        ':tongue:': '😛',
        ':cry:': '😭',
        ':fire:': '🔥',
        ':asking:': '🤔',
        ':wink:': '😉',
        ':ok:': '👌',
        ':shy:': '😳',
        ':angry:': '😡',
        ':facepalm:': '🤦‍♂️',
        ':ass:': '🍑',
    }
    for code, emoji_char in emoji_map.items():
      text = text.replace(code, emoji_char)
    return text

  def normalize_chat_message(self, msg):
    try:
      if not isinstance(msg, dict):
        return None
      details = msg.get('details') or {}
      text = (
          msg.get('text')
          or msg.get('message')
          or msg.get('content')
          or msg.get('body')
          or ''
      )
      if not text and isinstance(details, dict):
        text = (
            details.get('body')
            or details.get('message')
            or details.get('text')
            or ''
        )
      if isinstance(text, dict):
        text = text.get('text') or text.get('body') or ''
      tp = msg.get('type') or ''
      if not text and tp == 'tip':
        amount = (
            details.get('amount') or details.get('tokens') or ''
            if isinstance(details, dict)
            else ''
        )
        text = f'打賞 {amount} tk' if amount else '打賞'
      if not text and tp == 'lovense':
        text = 'Lovense互動'
      if not text and tp == 'goal':
        text = '🎯 目標更新'
      ud = msg.get('userData') or msg.get('user') or msg.get('sender') or {}
      user = ''
      if isinstance(ud, dict):
        user = ud.get('username') or ud.get('name') or ud.get('login') or ''
      elif isinstance(ud, str):
        user = ud
      if not user:
        user = msg.get('username') or msg.get('userName') or ''
      text, user = str(text).strip(), str(user).strip()
      if not text:
        return None
      return {
          'time': msg.get('createdAt'),
          'user': user[:32],
          'text': self.replace_emoji(text)[:120],
      }
    except Exception as e:
      self.log(f'彈幕解析失敗: {e}')
      return None

  def send_live_danmaku(self, item):
    try:
      text = str(item.get('text', '')).strip()
      user = str(item.get('user', '')).strip()
      show = (f'{user}: {text}' if user else text)[:80]
      ok = self.call_local_action(
          f'do=danmaku&text={quote(show)}', f'實時彈幕發送: {show}'
      )
      if not ok:
        self.log('實時彈幕 action 未確認')
    except Exception as e:
      self.log(f'實時彈幕發送失敗: {e}')

  def get_danmaku_desc(self, room_id):
    cache = self.danmu_cache.get(str(room_id), {})
    cacheMsg = cache.get('msg', [])

    msg = []
    for item in cacheMsg:
      t = self.datetime_utc8(item.get('time'), '%H:%M') or '--:--'
      text = str(item.get('text', '')).strip()
      user = str(item.get('user', '')).strip()
      show = f'{t} {user}: {text}' if user else f'{t} {text}'
      msg.append(show)

    return '\n'.join(msg)

  def get_action_bases(self):
    bases = []
    try:
      p = urlparse(self.getProxyUrl())
      if p.scheme and p.netloc:
        bases.append(f'{p.scheme}://{p.netloc}')
    except Exception:
      pass
    for b in ['http://127.0.0.1:9978', 'http://127.0.0.1:9979']:
      if b not in bases:
        bases.append(b)
    return bases

  base_url = ''

  def call_local_action(self, query, log_name):
    for base in [self.base_url] if self.base_url else self.get_action_bases():
      try:
        url = f'{base}/action?{query}'
        r = self.fetch(url, timeout=1)
        if r.text.strip() == 'OK':
          self.base_url = base
          self.log(log_name)
          return True
      except:
        continue
    self.log(f'失敗: {log_name}')
    return False
    #可以了