#!/usr/bin/env python3
"""Страницы-превью результатов тестов для «Поделиться в Telegram».

Для каждого результата теста делает staging/quizzes/<тест>/r/<id>/:
  index.html  — og-теги (заголовок, описание, картинка) и переход на сам тест;
  preview.jpg — картинка 1200×630 с названием результата.
Telegram показывает превью по og-тегам ссылки, поэтому у каждого результата своя ссылка.
Переход на тест — только скриптом: meta refresh и canonical Telegram выполняет и берёт превью самого теста.

Запуск из корня репозитория:  python3 tools/share/build.py
Тексты и картинки берутся из самих страниц тестов (tools/share/extract.js), так что после
правки типов или картинок достаточно перезапустить скрипт.
"""
import asyncio, html, json, re, subprocess, pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
SITE = 'https://vchaunin.github.io/ACM/staging/'  # картинки берём со staging: он остаётся и после выкатки
QUIZZES = {'visionary': '🔥', 'manager': '🏗', 'carer': '🌳'}
NAT_TEASER = {
    'high': 'Признаки говорят, что это моя роль по природе. Осталось вырастить навыки в деле.',
    'mid': 'Эта роль может стать моей опорой, хотя наполняет меня не больше других.',
    'low': 'Похоже, моя сила в другой роли. Но минимум навыков этой роли пригодится любому лидеру.',
}


def first_sentences(t, limit=200):
    t = re.sub(r'<[^>]+>', '', t).strip()
    parts = re.split(r'(?<=[.!?])\s+', t)
    out = parts[0]
    for p in parts[1:]:
        if len(out) + 1 + len(p) > limit:
            break
        out += ' ' + p
    return out


def entries(quiz):
    d = json.loads(subprocess.check_output(['node', 'tools/share/extract.js', quiz], cwd=ROOT))
    res = []
    for k, m in d['MX'].items():
        rid = k or 'start'
        if d['IMG']:
            img, pos = d['IMG'][k][0] + '.webp', '50% 50%'
        else:
            img, pos = m['img'][0].split('/')[-1], m.get('pos', '50% 50%')
        res.append(dict(id=rid, t=m['t'], teaser=first_sentences(m['x']), img=img, pos=pos))
    for nk in ('high', 'mid', 'low'):
        img = d['IMG'][nk][0] + '.webp' if d['IMG'] else d['natImg'][nk][0].split('/')[-1]
        res.append(dict(id='n-' + nk, t=d['natHead'][nk], teaser=NAT_TEASER[nk], img=img, pos='50% 50%'))
    return d['title'], d['len'], res


CARD = '''<!doctype html><html><head><meta charset="utf-8">
<link rel="stylesheet" href="file://{fonts}">
<style>
*{{margin:0;box-sizing:border-box}}
body{{width:1200px;height:630px;overflow:hidden;background:#141a2e}}
img{{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;object-position:{pos}}}
.shade{{position:absolute;left:0;right:0;bottom:0;height:62%;background:linear-gradient(to top,rgba(14,19,38,.92) 0%,rgba(14,19,38,.7) 45%,rgba(14,19,38,0) 100%)}}
.txt{{position:absolute;left:56px;right:56px;bottom:46px}}
.kick{{font:600 27px/1.25 Manrope,sans-serif;color:#fff;opacity:.92;margin-bottom:14px;text-shadow:0 1px 6px rgba(0,0,0,.5)}}
.name{{display:inline-block;font:700 {size}px/1.1 Caveat,cursive;color:#1d2b5a;background:#fbe089;padding:.04em .32em .08em;border-radius:.22em;box-shadow:0 4px 0 rgba(0,0,0,.25)}}
</style></head><body><img src="file://{img}"><div class="shade"></div>
<div class="txt"><div class="kick">Мой результат в тесте АЦМ «{title}»</div><div class="name">{t}</div></div></body></html>'''

PAGE = '''<!DOCTYPE html>
<html lang="ru"><head><meta charset="utf-8">
<title>{t} · {title} · Тест АЦМ</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex">
<meta name="description" content="{desc}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Атма-центричный менеджмент">
<meta property="og:title" content="{t} — мой результат в тесте «{title}»">
<meta property="og:description" content="{desc}">
<meta property="og:image" content="{image}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<script>location.replace('../../')</script>
</head><body style="font-family:sans-serif;padding:24px"><p><a href="../../">Пройти тест «{title}»</a></p></body></html>
'''


async def main():
    from playwright.async_api import async_playwright
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await b.new_page(viewport={'width': 1200, 'height': 630})
        for quiz in QUIZZES:
            title, ln, items = entries(quiz)
            for e in items:
                out = ROOT / 'staging/quizzes' / quiz / 'r' / e['id']
                out.mkdir(parents=True, exist_ok=True)
                size = 96 if len(e['t']) <= 22 else 72 if len(e['t']) <= 30 else 60
                card = CARD.format(fonts=ROOT / 'staging/assets/fonts/fonts.css', img=ROOT / 'staging/assets/img' / e['img'],
                                   pos=e['pos'], title=html.escape(title), t=html.escape(e['t']), size=size)
                (pathlib.Path('/tmp') / 'share-card.html').write_text(card)
                await pg.goto('file:///tmp/share-card.html')
                await pg.wait_for_timeout(250)
                await pg.screenshot(path=str(out / 'preview.jpg'), type='jpeg', quality=82)
                desc = e['teaser'] + f' Пройдите тест сами: {ln}.'
                image = f"{SITE}quizzes/{quiz}/r/{e['id']}/preview.jpg"
                (out / 'index.html').write_text(PAGE.format(t=html.escape(e['t']), title=html.escape(title),
                                                            desc=html.escape(desc, quote=True), image=image))
                print(quiz, e['id'], e['t'])
        await b.close()

asyncio.run(main())
