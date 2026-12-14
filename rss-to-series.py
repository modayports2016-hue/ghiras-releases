#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""تحديث كتالوج سلسلة بودكاست في غراس من ملف RSS.

بيقرأ الـfeed ويكتب/يحدّث حلقات السلسلة في talks.json (نفس الملف اللي التطبيق بيقراه
من الموقع)، من غير ما يلمس أي حلقة أو سلسلة تانية.

الاستخدام:
  ./rss-to-series.py --feed "https://example.com/feed.xml" --series seerah
  ./rss-to-series.py --feed feed.xml --series seerah --title "السيرة النبوية" \
      --author "د. عصام جاد قاسم" --cover "https://.../covers/seerah-01.png" --apply

خيارات:
  --feed    رابط الـRSS أو مسار ملف محلي (مطلوب)
  --series  معرّف السلسلة بالحروف اللاتينية (مطلوب) — بيتحول لـ id الحلقة: seerah-01
  --talks   مسار talks.json (افتراضي: assets/talks.json)
  --title   اسم السلسلة (افتراضي: نفس المعرّف)
  --author  اسم الشيخ/المقدّم
  --cover   رابط صورة الغلاف
  --apply   يكتب الملف فعلًا (من غيرها بيطبع ملخص بس)
  --audio-base  بادئة تُضاف للينك الصوت لو الـfeed بيرجّع مسار نسبي

ملاحظات:
  • رقم الحلقة من itunes:episode، ولو مش موجود الترتيب في الـfeed.
  • المدة من itunes:duration (ثواني أو hh:mm:ss) وتتحول لدقائق:ثواني + seconds.
  • السكربت بيحدّث الكتالوج بس؛ ملفات الصوت بترفع على فرع audio على جيت هاب.
"""
import argparse, json, os, re, sys, urllib.request
import xml.etree.ElementTree as ET

NS = {'itunes': 'http://www.itunes.com/dtds/podcast-1.0.dtd'}

def load_feed(src):
    if re.match(r'^https?://', src):
        req = urllib.request.Request(src, headers={'User-Agent': 'ghiras-rss/1.0'})
        data = urllib.request.urlopen(req, timeout=60).read()
    else:
        data = open(src, 'rb').read()
    return ET.fromstring(data)

def text(el, path, default=''):
    n = el.find(path, NS)
    return (n.text or '').strip() if n is not None and n.text else default

def parse_dur(s):
    s = (s or '').strip()
    if not s:
        return '', 0
    if re.match(r'^\d+$', s):
        sec = int(s)
    else:
        parts = [int(p) for p in re.findall(r'\d+', s)]
        while len(parts) < 3:
            parts.insert(0, 0)
        sec = parts[0] * 3600 + parts[1] * 60 + parts[2]
    return '%d:%02d' % (sec // 60, sec % 60), sec

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--feed', required=True)
    ap.add_argument('--series', required=True)
    ap.add_argument('--talks', default='assets/talks.json')
    ap.add_argument('--title')
    ap.add_argument('--author', default='')
    ap.add_argument('--cover', default='')
    ap.add_argument('--audio-base', default='')
    ap.add_argument('--apply', action='store_true')
    a = ap.parse_args()

    root = load_feed(a.feed)
    ch = root.find('channel') if root.tag != 'channel' else root
    if ch is None:
        sys.exit('مفيش channel في الـfeed')

    eps = []
    for i, it in enumerate(ch.findall('item')):
        enc = it.find('enclosure')
        audio = enc.get('url') if enc is not None else ''
        if not audio:
            continue
        if a.audio_base and not re.match(r'^https?://', audio):
            audio = a.audio_base.rstrip('/') + '/' + audio.lstrip('/')
        ep_no = text(it, 'itunes:episode')
        ep = int(ep_no) if ep_no.isdigit() else (i + 1)
        dur, sec = parse_dur(text(it, 'itunes:duration'))
        eps.append({
            'id': '%s-%02d' % (a.series, ep),
            'title': text(it, 'title', 'الحلقة %d' % ep),
            'series': a.series,
            'ep': ep,
            'audio': audio,
            'dur': dur,
            'seconds': sec,
            'track': 'young',
            'topics': [a.series],
            'desc': re.sub(r'<[^>]+>', '', text(it, 'description'))[:200],
        })
    eps.sort(key=lambda e: e['ep'])
    if not eps:
        sys.exit('مفيش حلقات فيها صوت في الـfeed')

    path = a.talks
    d = json.load(open(path, encoding='utf-8'))
    items = [t for t in d.get('items', []) if t.get('series') != a.series]
    items.extend(eps)
    d['items'] = items
    d['version'] = int(d.get('version', 1)) + 1
    d['updated'] = __import__('datetime').date.today().isoformat()
    series = [s for s in d.get('series', []) if s.get('id') != a.series]
    series.append({'id': a.series, 'title': a.title or a.series, 'author': a.author,
                   'cover': a.cover, 'desc': 'سلسلة صوتية'})
    d['series'] = series

    print('السلسلة: %s — %d حلقة' % (a.series, len(eps)))
    for e in eps:
        print('  %s | %s | %s | %s' % (e['id'], e['title'], e['dur'], e['audio'][:70]))
    if a.apply:
        json.dump(d, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('اتكتب: %s (version=%s)' % (path, d['version']))
    else:
        print('(معاينة بس — ضيف --apply عشان يتكتب)')

if __name__ == '__main__':
    main()
