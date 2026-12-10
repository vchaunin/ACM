#!/usr/bin/env python3
"""Регресс сайта АЦМ.

  python3 tools/regress/regress.py                 # полный прогон тестового сайта (staging/)
  python3 tools/regress/regress.py --quick         # без прохождения тестов и cookie
  python3 tools/regress/regress.py --target prod   # корень репозитория (то, что уже на проде)
  python3 tools/regress/regress.py --only quizzes  # один раздел: static, pages, visual, quizzes, consent, og, weight

Отчёт: <out>/report.md, галерея скриншотов: <out>/gallery.html (по умолчанию out=/tmp/acm-regress).
Код выхода 1, если есть ошибки (FAIL). Предупреждения (WARN) выкатку не блокируют.
"""
import argparse, functools, http.server, json, os, re, shutil, socketserver, sys, tempfile, threading, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import config as C

ROOT = Path(__file__).resolve().parents[2]
BASELINE = Path(__file__).parent / '.baseline'

class R:
    def __init__(s): s.rows = []
    def ok(s, sec, msg): s.rows.append(('OK', sec, msg))
    def warn(s, sec, msg): s.rows.append(('WARN', sec, msg))
    def fail(s, sec, msg): s.rows.append(('FAIL', sec, msg))
    def failed(s): return any(r[0] == 'FAIL' for r in s.rows)
rep = R()

# ---------- сервер: копия сайта без /staging/ в пути, чтобы работать как прод ----------
def serve(site_dir):
    tmp = Path(tempfile.mkdtemp(prefix='acm-site-'))
    shutil.copytree(site_dir, tmp / 'ACM', ignore=shutil.ignore_patterns('staging', '.git', 'tools'))
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a): pass
    h = functools.partial(Quiet, directory=str(tmp))
    class Srv(socketserver.ThreadingTCPServer):
        daemon_threads = True
        def handle_error(self, *a): pass
    srv = Srv(('127.0.0.1', 0), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return f'http://127.0.0.1:{srv.server_address[1]}/ACM/', tmp / 'ACM'

def browser(p):
    for exe in ['/usr/bin/google-chrome', '/usr/bin/chromium', None]:
        if exe is None or os.path.exists(exe):
            try: return p.chromium.launch(executable_path=exe) if exe else p.chromium.launch()
            except Exception: continue
    raise SystemExit('Нет браузера Chrome/Chromium')

def goto(pg, url):
    pg.goto(url, wait_until='networkidle')
    for _ in range(3):  # страница может перекинуть дальше (главная → тест)
        u = pg.url; pg.wait_for_timeout(1300)
        if pg.url == u: break
        pg.wait_for_load_state('networkidle')

def site_files(site):
    return [f for f in site.rglob('*') if f.is_file() and f.suffix in ('.html', '.js', '.css')]

# ---------- 0. статика ----------
def sec_static(site):
    S = 'Статика'
    bad = 0
    for f in site_files(site):
        t = f.read_text(encoding='utf-8', errors='ignore')
        for s, why in C.FORBIDDEN:
            if s in t: rep.fail(S, f'{f.relative_to(site)}: {why}'); bad += 1
        for ref in re.findall(r'''(?:src|href)=["']([^"'#?]+\.(?:webp|jpg|jpeg|png|svg|js|css))''', t) + \
                   re.findall(r'''['"](\.\./[^'"?]+\.(?:webp|jpg|jpeg|png))['"]''', t):
            if ref.startswith(('http', '//', 'data:')): continue
            target = (f.parent / ref).resolve()
            if not target.exists():
                rep.fail(S, f'{f.relative_to(site)} ссылается на несуществующий {ref}'); bad += 1
    # assets/*.js с подставляемыми путями (roles-nav)
    for js in (site / 'assets').glob('*.js'):
        for ref in re.findall(r"assets/img/[\w.-]+", js.read_text(encoding='utf-8')):
            if not (site / ref).exists(): rep.fail(S, f'{js.name} ссылается на несуществующий {ref}'); bad += 1
    # версии скриптов совпадают на всех страницах
    vers = {}
    for f in site.rglob('*.html'):
        for name, v in re.findall(r'assets/(roles-nav|consent)\.js(\?v=\d+)?', f.read_text(encoding='utf-8')):
            vers.setdefault(name, set()).add(v or '—')
    for name, vs in vers.items():
        if len(vs) > 1: rep.warn(S, f'{name}.js подключён с разными версиями: {sorted(vs)}')
    if not bad: rep.ok(S, 'запрещённые строки и битые ссылки на файлы не найдены')

# ---------- 1. страницы ----------
def sec_pages(base, b):
    S = 'Страницы'
    for vpn, vp in C.VIEWPORTS.items():
        for pg_path in C.PAGES:
            pg = b.new_page(viewport={'width': vp[0], 'height': vp[1]}, reduced_motion='reduce')
            errs, bad = [], []
            pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
            pg.on('pageerror', lambda e: errs.append(str(e)))
            pg.on('response', lambda r: bad.append(f'{r.status} {r.url}') if r.status >= 400 and '127.0.0.1' in r.url else None)
            goto(pg, base + pg_path)
            pg.evaluate('window.scrollTo(0,document.body.scrollHeight)'); pg.wait_for_timeout(500)
            name = f'{pg_path or "/"} [{vpn}]'
            errs = [e for e in errs if not any(k in e for k in C.KNOWN_CONSOLE) and 'ERR_TUNNEL' not in e and 'mc.yandex' not in e and 'status of 404' not in e]
            bad = [x for x in bad if not any(k in x for k in C.KNOWN_CONSOLE)]
            broken = pg.evaluate("[...document.images].filter(i=>i.complete&&i.naturalWidth===0&&!%s.includes(i.id)).map(i=>i.getAttribute('src'))" % json.dumps(C.KNOWN_EMPTY_IMG_IDS))
            ovf = pg.evaluate('document.documentElement.scrollWidth>window.innerWidth+1')
            for e in errs: rep.fail(S, f'{name}: ошибка в консоли: {e[:160]}')
            for x in bad: rep.fail(S, f'{name}: не найден {x}')
            for x in broken: rep.fail(S, f'{name}: не загрузилась картинка {x}')
            if ovf: rep.fail(S, f'{name}: страница шире экрана')
            if pg_path in C.NAV_PAGES:
                cards = pg.evaluate("document.querySelectorAll('#acm-nav .an-card, #acm-nav article, #acm-nav > div > div').length")
                links = pg.evaluate("[...document.querySelectorAll('#acm-nav a[href]')].map(a=>a.href)")
                if len(links) < 3: rep.fail(S, f'{name}: в «Трёх ролях лидера» меньше 3 рабочих ссылок ({len(links)})')
                for l in links:
                    if '127.0.0.1' in l:
                        st = pg.request.get(l.split('#')[0]).status
                        if st >= 400: rep.fail(S, f'{name}: ссылка из «Трёх ролей» {l} → {st}')
            if pg_path in C.ROLE_PAGES and vpn == 'mac':
                crumb = pg.locator('.hero-t a[href="../roles/"]')
                if crumb.count():
                    st = pg.request.get(crumb.first.evaluate('a=>a.href')).status
                    if st >= 400: rep.fail(S, f'{name}: «Три роли лидера» на обложке ведёт на несуществующий обзор ({st})')
                else: rep.fail(S, f'{name}: нет ссылки «Три роли лидера» на обзор на обложке')
            if pg_path in C.NAV_PAGES and pg_path != 'roles/':
                if not pg.locator('#acm-nav a.an-wide[href$="roles/"]').count():
                    rep.fail(S, f'{name}: в «Трёх ролях лидера» нет карточки обзора')
            # внутренние ссылки
            for href in pg.evaluate("[...document.querySelectorAll('a[href]')].map(a=>a.href).filter(h=>h.includes('127.0.0.1'))"):
                u = href.split('#')[0]
                if u and pg.request.get(u).status >= 400: rep.fail(S, f'{name}: битая ссылка {href}')
            pg.close()
    rep.ok(S, f'проверено {len(C.PAGES)} страниц × {len(C.VIEWPORTS)} экрана')

# ---------- 2. внешний вид: скриншоты, галерея, сравнение ----------
def sec_visual(base, b, out):
    S = 'Вид'
    from PIL import Image, ImageChops
    shots = out / 'shots'; shots.mkdir(parents=True, exist_ok=True); BASELINE.mkdir(exist_ok=True)
    cards = []
    for vpn, vp in C.VIEWPORTS.items():
        for pg_path in C.PAGES:
            pg = b.new_page(viewport={'width': vp[0], 'height': vp[1]}, reduced_motion='reduce')
            goto(pg, base + pg_path)
            pg.evaluate("document.getElementById('acm-cookie')&&document.getElementById('acm-cookie').remove()")
            for y in range(0, pg.evaluate('document.body.scrollHeight'), 700):  # прогрузить ленивые картинки
                pg.evaluate(f'window.scrollTo(0,{y})'); pg.wait_for_timeout(60)
            pg.evaluate('window.scrollTo(0,0)'); pg.wait_for_timeout(400)
            key = f"{(pg_path or 'root').strip('/').replace('/', '_')}-{vpn}"
            first, full = shots / f'{key}-first.png', shots / f'{key}-full.png'
            pg.screenshot(path=str(first)); pg.screenshot(path=str(full), full_page=True)
            diff = None
            old = BASELINE / full.name
            if old.exists():
                a, c = Image.open(old).convert('RGB'), Image.open(full).convert('RGB')
                if a.size != c.size: diff = 100.0
                else:
                    d = ImageChops.difference(a, c).convert('L').point(lambda v: 255 if v > 24 else 0)
                    diff = round(100 * sum(d.histogram()[255:]) / (a.width * a.height), 2)
                if diff and diff > C.VISUAL_DIFF_WARN: rep.warn(S, f'{key}: изменилось {diff}% экрана с прошлого прогона')
            cards.append((key, first.name, full.name, diff))
            pg.close()
    html = ['<meta charset="utf-8"><title>Регресс: скриншоты</title><style>body{font:14px system-ui;background:#eee;margin:20px}'
            '.c{display:inline-block;vertical-align:top;margin:8px;background:#fff;padding:8px;border-radius:8px}'
            '.c img{display:block;max-width:420px;max-height:600px;border:1px solid #ccc}.d{color:#b00;font-weight:700}</style>']
    for key, f1, f2, d in cards:
        html.append(f'<div class="c"><b>{key}</b> {"<span class=d>изменилось "+str(d)+"%</span>" if d else ""}'
                    f'<a href="shots/{f2}"><img src="shots/{f1}"></a></div>')
    (out / 'gallery.html').write_text('\n'.join(html), encoding='utf-8')
    rep.ok(S, f'скриншоты: {out / "gallery.html"}')

def save_baseline(out):
    BASELINE.mkdir(exist_ok=True)
    for f in (out / 'shots').glob('*-full.png'): shutil.copy(f, BASELINE / f.name)

# ---------- 3. тесты: все результаты ----------
PICK_JS = """(T)=>{const Q=window.__acmQuiz,f=Q.flow[Q.i],P1=Q.P1,COUNT=Q.COUNT,STAGE=Q.STAGE,qOpts=Q.qOpts;
 if(f.t==='gate')return {t:'one',v:T.mode};
 if(f.t==='stage')return {t:'one',v:String(STAGE.o[0][0])};
 if(f.t==='p2')return {t:'one',v:String(T.like)};
 const q=P1[f.j],tg=T[q.k];
 if(q.count){ if(T.solo)return {t:'one',v:'solo'};
   const c=COUNT.filter(c=>c[0]!=='solo'&&c[0]!=='x').reduce((a,c)=>Math.abs(c[2]-tg)<Math.abs(a[2]-tg)?c:a);return {t:'one',v:c[0]} }
 if(q.multi){const sc=[0,0,1,2,3];let n=0;for(let k=0;k<=q.o.length&&k<sc.length;k++)if(Math.abs(sc[k]-tg)<Math.abs(sc[n]-tg))n=k;
   return {t:'multi',v:[...Array(n).keys()].map(String)} }
 const o=qOpts(q);let best=0;o.forEach((x,n)=>{if(Math.abs(x[0]-tg)<Math.abs(o[best][0]-tg))best=n});return {t:'one',v:String(best)} }"""

def run_quiz(pg, url, T):
    pg.goto(url, wait_until='networkidle')
    if pg.locator('#acm-cookie .n').count(): pg.click('#acm-cookie .n')
    pg.click('#go'); pg.wait_for_timeout(250)
    if pg.locator('#begin').is_visible(): pg.click('#begin')
    for _ in range(200):
        if pg.locator('#result.on, #result:visible').count() and pg.locator('#again').is_visible(): return True
        pg.wait_for_function('window.__acmQuiz&&window.__acmQuiz.timer===null', timeout=3000)
        a = pg.evaluate(PICK_JS, T)
        if a['t'] == 'one':
            pg.locator(f'#q .opt[data-v="{a["v"]}"]').first.click()
        else:
            for v in a['v']: pg.locator(f'#q .opt[data-v="{v}"]').first.click()
            pg.click('#nextMulti')
        pg.wait_for_timeout(330)
    return False

def sec_quizzes(base, b):
    S = 'Тесты'
    for qn, q in C.QUIZZES.items():
        url = base + f'quizzes/{qn}/'
        a, c = q['scales']
        cases = [(f'{x}/{y}', {'mode': 'now', a: x, c: y, 'like': 5}) for x in (3, 0) for y in (3, 0)]
        cases += [(f'нет опыта, природа {l}', {'mode': 'none', 'like': l, a: 0, c: 0}) for l in (5, 3, 1)]
        cases += [(f'режим {m}', {'mode': m, a: 3, c: 3, 'like': 4}) for m in q['extra_modes']]
        cases += [('служу один', {'mode': 'now', a: 2, c: 2, 'like': 4, 'solo': 1})]
        got = set()
        for label, T in cases:
            ctx = b.new_context(viewport={'width': 1280, 'height': 900}, reduced_motion='reduce',
                                permissions=['clipboard-read', 'clipboard-write'])
            pg = ctx.new_page(); errs = []
            pg.on('pageerror', lambda e: errs.append(str(e)))
            name = f'{qn} · {label}'
            try:
                done = run_quiz(pg, url, T)
            except Exception as e:
                rep.fail(S, f'{name}: тест не проходится ({str(e)[:120]})'); ctx.close(); continue
            if not done: rep.fail(S, f'{name}: не дошёл до результата'); ctx.close(); continue
            title = pg.inner_text('#lvl').strip(); got.add(title)
            img = pg.evaluate("(()=>{const i=document.getElementById('lvlImg');return i?{s:i.getAttribute('src'),w:i.naturalWidth,dw:i.clientWidth*devicePixelRatio}:null})()")
            notes = pg.evaluate("[...document.querySelectorAll('#lvlNotes li')].map(l=>l.textContent)")
            text = pg.inner_text('#lvlText') if pg.locator('#lvlText').count() else ''
            if title not in q['titles']: rep.fail(S, f'{name}: неожиданный заголовок «{title}»')
            if not img or not img['w']: rep.fail(S, f'{name}: не загрузилась картинка результата')
            elif img['w'] < img['dw'] * 0.75: rep.warn(S, f'{name}: картинка {img["s"]} мыльная ({img["w"]}px при показе {int(img["dw"])}px)')
            if not text.strip(): rep.fail(S, f'{name}: пустой текст результата')
            if T['mode'] == 'past' and not any('прошлому опыту' in n for n in notes) and 'прошлому опыту' not in text:
                rep.fail(S, f'{name}: нет оговорки про прошлый опыт')
            if T.get('solo') and not any('к вам пока не относится' in n for n in notes) and 'к вам пока не относится' not in text:
                rep.fail(S, f'{name}: нет оговорки «служу один»')
            # копирование и «пройти заново»
            if pg.locator('#copy').count() and pg.locator('#copy').is_visible():
                pg.click('#copy'); pg.wait_for_timeout(300)
                clip = pg.evaluate('navigator.clipboard.readText().catch(()=>"")')
                if title not in clip: rep.warn(S, f'{name}: в скопированном результате нет заголовка')
            pg.click('#again'); pg.wait_for_timeout(400)
            if pg.locator('#again').is_visible(): rep.fail(S, f'{name}: «Пройти заново» не сбросил тест')
            for e in errs: rep.fail(S, f'{name}: ошибка {e[:140]}')
            ctx.close()
        missing = [t for t in q['titles'] if t not in got]
        if missing: rep.fail(S, f'{qn}: не удалось получить результаты {missing}')
        else: rep.ok(S, f'{qn}: все {len(q["titles"])} результатов показываются')

# ---------- 4–5. cookie и цели Метрики ----------
def sec_consent(base, b):
    S = 'Cookie'
    ctx = b.new_context(viewport={'width': 1280, 'height': 800})
    pg = ctx.new_page(); ym = []
    pg.on('request', lambda r: ym.append(r.url) if 'mc.yandex' in r.url else None)
    u = base + 'manager/'
    pg.goto(u, wait_until='networkidle')
    chk = lambda cond, msg: rep.ok(S, msg) if cond else rep.fail(S, 'НЕ ' + msg)
    chk(pg.locator('#acm-cookie').count() == 1 and not ym and pg.evaluate('typeof ym') == 'undefined', 'до выбора баннер есть, Метрика не грузится')
    pg.click('#acm-cookie .n'); pg.reload(wait_until='networkidle')
    chk(pg.locator('#acm-cookie').count() == 0 and not ym, 'отказ сохраняется, Метрики нет')
    pg.click('[data-cookie-settings]'); pg.wait_for_timeout(200)
    chk(pg.locator('#acm-cookie').count() == 1, '«Настройки cookie» открывают баннер')
    pg.click('#acm-cookie .y'); pg.wait_for_timeout(800)
    chk(pg.evaluate('typeof ym') == 'function' and len(ym) > 0, '«Принять» включает Метрику')
    pg.reload(wait_until='networkidle'); pg.wait_for_timeout(500)
    chk(pg.locator('#acm-cookie').count() == 0 and pg.evaluate('typeof ym') == 'function', 'после согласия баннера нет, Метрика работает')
    pg.evaluate("document.cookie='_ym_uid=1; path=/'")
    pg.click('[data-cookie-settings]'); pg.wait_for_timeout(200)
    with pg.expect_navigation(): pg.click('#acm-cookie .n')
    pg.wait_for_timeout(400)
    chk(pg.evaluate('typeof ym') == 'undefined' and '_ym_uid' not in pg.evaluate('document.cookie'), 'отзыв согласия выключает Метрику и удаляет её cookie')
    pg.evaluate("localStorage.setItem('acm_consent_v2',JSON.stringify({c:'granted',t:Date.now()-400*864e5}))"); pg.reload(wait_until='networkidle')
    chk(pg.locator('#acm-cookie').count() == 1 and pg.evaluate('typeof ym') == 'undefined', 'через 12 месяцев баннер снова')
    for p in ['cookies/', 'privacy/', 'quizzes/visionary/']:
        q = ctx.new_page(); q.goto(base + p, wait_until='networkidle')
        if q.locator('[data-cookie-settings]').count() == 0: rep.fail(S, f'{p}: нет ссылки «Настройки cookie»')
        q.close()
    ctx.close()
    # цели Метрики: подменяем ym и смотрим вызовы
    for qn in C.QUIZZES:
        for consent in ('granted', 'denied'):
            ctx = b.new_context(viewport={'width': 1280, 'height': 900}, reduced_motion='reduce')
            ctx.route('**/mc.yandex.ru/**', lambda r: r.fulfill(status=200, body='window.__ymLoaded=1'))
            ctx.add_init_script("localStorage.setItem('acm_consent_v2',JSON.stringify({c:'%s',t:Date.now()}));"
                                "window.__goals=[];Object.defineProperty(window,'ym',{configurable:true,set(f){this.__ym=f},get(){const g=this.__ym;return g?function(){if(arguments[1]==='reachGoal')window.__goals.push(arguments[2]);return g.apply(this,arguments)}:undefined}});" % consent)
            pg = ctx.new_page()
            sc = C.QUIZZES[qn]['scales']
            run_quiz(pg, base + f'quizzes/{qn}/', {'mode': 'now', sc[0]: 3, sc[1]: 3, 'like': 5})
            goals = pg.evaluate('window.__goals')
            if consent == 'granted':
                miss = [g for g in C.GOALS if g not in goals]
                chk(not miss, f'{qn}: цели Метрики после согласия отправляются' + (f' (нет {miss})' if miss else ''))
            else:
                chk(not goals, f'{qn}: после отказа цели не отправляются')
            ctx.close()

# ---------- 6. превью ----------
def sec_og(site):
    S = 'Превью'
    from PIL import Image
    for p in C.OG_PAGES:
        f = site / p / 'index.html'
        if not f.exists(): continue
        t = f.read_text(encoding='utf-8')
        if 'http-equiv="refresh"' in t: continue
        meta = dict(re.findall(r'<meta (?:property|name)="(og:[a-z:]+|description)" content="([^"]*)"', t))
        for k in ('og:title', 'og:description', 'og:image'):
            if not meta.get(k): rep.fail(S, f'{p or "/"}: нет {k}')
        d = meta.get('og:description', '')
        if len(d) > C.OG_DESC_MAX: rep.warn(S, f'{p or "/"}: описание длиннее {C.OG_DESC_MAX} знаков ({len(d)})')
        img = meta.get('og:image', '')
        m = re.search(r'/ACM/(.+)$', img)
        if m:
            pth = site / m.group(1)
            if not pth.exists(): rep.fail(S, f'{p or "/"}: картинка превью {m.group(1)} не существует')
            elif Image.open(pth).size != C.OG_SIZE: rep.warn(S, f'{p or "/"}: картинка превью {Image.open(pth).size}, а нужно {C.OG_SIZE}')
    rep.ok(S, 'мета-теги превью проверены')

# ---------- 7. вес ----------
def sec_weight(base, b, site):
    S = 'Вес'
    for f in site.rglob('*'):
        if f.suffix in ('.webp', '.jpg', '.png') and f.stat().st_size > C.MAX_IMAGE_KB * 1024 and 'preview' not in f.name:
            rep.warn(S, f'{f.relative_to(site)}: {f.stat().st_size // 1024} КБ (больше {C.MAX_IMAGE_KB})')
    for p in C.ROLE_PAGES + list(f'quizzes/{q}/' for q in C.QUIZZES):
        pg = b.new_page(viewport={'width': 1440, 'height': 900}); sizes = []
        pg.on('response', lambda r: sizes.append(int(r.headers.get('content-length', 0) or 0)) if '127.0.0.1' in r.url else None)
        pg.goto(base + p, wait_until='networkidle'); pg.wait_for_timeout(300)
        kb = sum(sizes) // 1024
        (rep.warn if kb > C.MAX_FIRST_SCREEN_KB else rep.ok)(S, f'{p}: первый экран {kb} КБ')
        if p in C.ROLE_PAGES:
            eager = pg.evaluate("[...document.images].filter(i=>i.getBoundingClientRect().top>innerHeight*1.5&&i.loading!=='lazy').map(i=>i.getAttribute('src'))")
            for e in eager: rep.warn(S, f'{p}: картинка ниже первого экрана без ленивой подгрузки: {e}')
        pg.close()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--target', choices=['staging', 'prod'], default='staging')
    ap.add_argument('--quick', action='store_true')
    ap.add_argument('--only')
    ap.add_argument('--out', default='/tmp/acm-regress')
    ap.add_argument('--save-baseline', action='store_true', help='запомнить скриншоты как эталон (после выкатки)')
    a = ap.parse_args()
    out = Path(a.out); shutil.rmtree(out, ignore_errors=True); out.mkdir(parents=True)
    src = ROOT / 'staging' if a.target == 'staging' else ROOT
    base, site = serve(src)
    secs = ['static', 'pages', 'visual', 'og', 'weight'] + ([] if a.quick else ['quizzes', 'consent'])
    if a.only: secs = a.only.split(',')
    from playwright.sync_api import sync_playwright
    t0 = time.time()
    if 'static' in secs: sec_static(site)
    if 'og' in secs: sec_og(site)
    with sync_playwright() as p:
        b = browser(p)
        if 'pages' in secs: sec_pages(base, b)
        if 'visual' in secs: sec_visual(base, b, out)
        if 'weight' in secs: sec_weight(base, b, site)
        if 'quizzes' in secs: sec_quizzes(base, b)
        if 'consent' in secs: sec_consent(base, b)
        b.close()
    if a.save_baseline and (out / 'shots').exists(): save_baseline(out)
    lines = [f'# Регресс: {a.target}, {time.strftime("%Y-%m-%d %H:%M")}, {int(time.time() - t0)} c', '']
    for st in ('FAIL', 'WARN', 'OK'):
        rows = [r for r in rep.rows if r[0] == st]
        if rows:
            lines.append(f'## {st} ({len(rows)})')
            lines += [f'- [{r[1]}] {r[2]}' for r in rows]; lines.append('')
    (out / 'report.md').write_text('\n'.join(lines), encoding='utf-8')
    print('\n'.join(lines))
    sys.exit(1 if rep.failed() else 0)

if __name__ == '__main__':
    main()
