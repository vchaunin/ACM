#!/usr/bin/env python3
"""Регресс сайта АЦМ.

  python3 tools/regress/regress.py                 # полный прогон тестового сайта (staging/)
  python3 tools/regress/regress.py --quick         # без прохождения тестов и cookie
  python3 tools/regress/regress.py --target prod   # корень репозитория (то, что уже на проде)
  python3 tools/regress/regress.py --only quizzes  # один раздел: static, pages, visual, quizzes, consent, og, weight, sanga

Отчёт: <out>/report.md, итог по ID проверок: <out>/results.json, галерея скриншотов: <out>/gallery.html (по умолчанию out=/tmp/acm-regress).
ID проверок — из таблицы «Регресс АЦМ — каталог проверок»; строки для неё печатает tools/regress/to_sheet.py.
Код выхода 1, если есть ошибки (FAIL). Предупреждения (WARN) выкатку не блокируют.
"""
import argparse, functools, http.server, itertools, json, os, re, shutil, socketserver, sys, tempfile, threading, time, urllib.parse
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import config as C

ROOT = Path(__file__).resolve().parents[2]
BASELINE = Path(__file__).parent / '.baseline'

class R:
    """Строки отчёта. cid — ID проверки из таблицы «Регресс АЦМ — каталог проверок»."""
    def __init__(s): s.rows = []
    def ok(s, sec, msg, cid=None): s.rows.append(('OK', sec, msg, cid))
    def warn(s, sec, msg, cid=None): s.rows.append(('WARN', sec, msg, cid))
    def fail(s, sec, msg, cid=None): s.rows.append(('FAIL', sec, msg, cid))
    def done(s, sec, ids):
        """Проверки раздела без замечаний получают OK, чтобы каждая была видна в отчёте по своему ID."""
        for i in ids:
            if not any(r[3] == i for r in s.rows): s.ok(sec, 'без замечаний', i)
    def failed(s): return any(r[0] == 'FAIL' for r in s.rows)
    def by_id(s):
        """Итог по каждому ID: FAIL важнее WARN, WARN важнее OK; замечания собираются."""
        order = ['OK', 'WARN', 'FAIL']; res = {}
        for st, sec, msg, cid in s.rows:
            if not cid: continue
            cur = res.setdefault(cid, {'result': 'OK', 'notes': []})
            if st != 'OK': cur['notes'].append(msg)
            if order.index(st) > order.index(cur['result']): cur['result'] = st
        return res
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
            if s in t: rep.fail(S, f'{f.relative_to(site)}: {why}', 'STAT-01'); bad += 1
        for ref in re.findall(r'''(?:src|href)=["']([^"'#?]+\.(?:webp|jpg|jpeg|png|svg|js|css))''', t) + \
                   re.findall(r'''['"](\.\./[^'"?]+\.(?:webp|jpg|jpeg|png))['"]''', t):
            if ref.startswith(('http', '//', 'data:')): continue
            target = (f.parent / ref).resolve()
            if not target.exists():
                rep.fail(S, f'{f.relative_to(site)} ссылается на несуществующий {ref}', 'STAT-02'); bad += 1
    # assets/*.js с подставляемыми путями (roles-nav)
    for js in (site / 'assets').glob('*.js'):
        for ref in re.findall(r"assets/img/[\w.-]+", js.read_text(encoding='utf-8')):
            if not (site / ref).exists(): rep.fail(S, f'{js.name} ссылается на несуществующий {ref}', 'STAT-02'); bad += 1
    # версии скриптов совпадают на всех страницах
    vers = {}
    for f in site.rglob('*.html'):
        for name, v in re.findall(r'assets/(roles-nav|consent)\.js(\?v=\d+)?', f.read_text(encoding='utf-8')):
            vers.setdefault(name, set()).add(v or '—')
    for name, vs in vers.items():
        if len(vs) > 1: rep.warn(S, f'{name}.js подключён с разными версиями: {sorted(vs)}', 'STAT-03')
    rep.done(S, ['STAT-01', 'STAT-02', 'STAT-03'])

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
            for e in errs: rep.fail(S, f'{name}: ошибка в консоли: {e[:160]}', 'PAGE-01')
            for x in bad: rep.fail(S, f'{name}: не найден {x}', 'PAGE-02')
            for x in broken: rep.fail(S, f'{name}: не загрузилась картинка {x}', 'PAGE-03')
            if ovf: rep.fail(S, f'{name}: страница шире экрана', 'PAGE-04')
            if pg_path in C.NAV_PAGES:
                cards = pg.evaluate("document.querySelectorAll('#acm-nav .an-card, #acm-nav article, #acm-nav > div > div').length")
                links = pg.evaluate("[...document.querySelectorAll('#acm-nav a[href]')].map(a=>a.href)")
                if len(links) < 3: rep.fail(S, f'{name}: в «Трёх ролях лидера» меньше 3 рабочих ссылок ({len(links)})', 'PAGE-05')
                for l in links:
                    if '127.0.0.1' in l:
                        st = pg.request.get(l.split('#')[0]).status
                        if st >= 400: rep.fail(S, f'{name}: ссылка из «Трёх ролей» {l} → {st}', 'PAGE-05')
            if pg_path in C.ROLE_PAGES and vpn == 'mac':
                crumb = pg.locator('.hero-t a[href="../roles/"]')
                if crumb.count():
                    st = pg.request.get(crumb.first.evaluate('a=>a.href')).status
                    if st >= 400: rep.fail(S, f'{name}: «Три роли лидера» на обложке ведёт на несуществующий обзор ({st})', 'PAGE-06')
                else: rep.fail(S, f'{name}: нет ссылки «Три роли лидера» на обзор на обложке', 'PAGE-06')
            if pg_path in C.NAV_PAGES and pg_path != 'roles/':
                if not pg.locator('#acm-nav a.an-wide[href$="roles/"]').count():
                    rep.fail(S, f'{name}: в «Трёх ролях лидера» нет карточки обзора', 'PAGE-05')
            # внутренние ссылки
            for href in pg.evaluate("[...document.querySelectorAll('a[href]')].map(a=>a.href).filter(h=>h.includes('127.0.0.1'))"):
                u = href.split('#')[0]
                if u and pg.request.get(u).status >= 400: rep.fail(S, f'{name}: битая ссылка {href}', 'PAGE-07')
            pg.close()
    rep.ok(S, f'проверено {len(C.PAGES)} страниц × {len(C.VIEWPORTS)} экрана')
    rep.done(S, [f'PAGE-0{i}' for i in range(1, 8)])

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
                if diff and diff > C.VISUAL_DIFF_WARN: rep.warn(S, f'{key}: изменилось {diff}% экрана с прошлого прогона', 'VIS-02')
            cards.append((key, first.name, full.name, diff))
            pg.close()
    html = ['<meta charset="utf-8"><title>Регресс: скриншоты</title><style>body{font:14px system-ui;background:#eee;margin:20px}'
            '.c{display:inline-block;vertical-align:top;margin:8px;background:#fff;padding:8px;border-radius:8px}'
            '.c img{display:block;max-width:420px;max-height:600px;border:1px solid #ccc}.d{color:#b00;font-weight:700}</style>']
    for key, f1, f2, d in cards:
        html.append(f'<div class="c"><b>{key}</b> {"<span class=d>изменилось "+str(d)+"%</span>" if d else ""}'
                    f'<a href="shots/{f2}"><img src="shots/{f1}"></a></div>')
    (out / 'gallery.html').write_text('\n'.join(html), encoding='utf-8')
    rep.ok(S, f'скриншоты: {out / "gallery.html"}', 'VIS-01')
    rep.done(S, ['VIS-02'])

def save_baseline(out):
    BASELINE.mkdir(exist_ok=True)
    for f in (out / 'shots').glob('*-full.png'): shutil.copy(f, BASELINE / f.name)

# ---------- 3. тесты: все результаты ----------
QID = {'visionary': 'QUIZ-VIS', 'manager': 'QUIZ-MAN', 'carer': 'QUIZ-CAR'}  # префиксы ID в таблице
GID = {'visionary': {'granted': 'CK-08', 'denied': 'CK-09'}, 'manager': {'granted': 'CK-10', 'denied': 'CK-11'}, 'carer': {'granted': 'CK-12', 'denied': 'CK-13'}}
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

def sec_quizzes(base, b, site):
    S = 'Тесты'
    for qn, q in C.QUIZZES.items():
        url = base + f'quizzes/{qn}/'
        sc, dflt = q['scales'], q.get('defaults', {})
        mk = lambda vals, **kw: {**dflt, **dict(zip(sc, vals)), **kw}
        cases = [('/'.join(map(str, v)), mk(v, mode='now', like=5)) for v in itertools.product((3, 0), repeat=len(sc))]
        cases += [(f'нет опыта, природа {l}', mk((0,) * len(sc), mode='none', like=l)) for l in (5, 3, 1)]
        cases += [(f'режим {m}', mk((3,) * len(sc), mode=m, like=4)) for m in q['extra_modes']]
        if q.get('solo', True): cases += [('служу один', mk((2,) * len(sc), mode='now', like=4, solo=1))]
        if q.get('checks'): cases += [('низкий ресурс', mk((3,) * len(sc), mode='now', like=4, res=0))]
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
                rep.fail(S, f'{name}: тест не проходится ({str(e)[:120]})', QID[qn] + '-01'); ctx.close(); continue
            if not done: rep.fail(S, f'{name}: не дошёл до результата', QID[qn] + '-01'); ctx.close(); continue
            title = pg.inner_text('#lvl').strip(); got.add(title)
            img = pg.evaluate("(()=>{const i=document.getElementById('lvlImg');return i?{s:i.getAttribute('src'),w:i.naturalWidth,dw:i.clientWidth*devicePixelRatio}:null})()")
            notes = pg.evaluate("[...document.querySelectorAll('#lvlNotes li')].map(l=>l.textContent)")
            text = pg.inner_text('#lvlText') if pg.locator('#lvlText').count() else ''
            if title not in q['titles']: rep.fail(S, f'{name}: неожиданный заголовок «{title}»', QID[qn] + '-01')
            if not img or not img['w']: rep.fail(S, f'{name}: не загрузилась картинка результата', QID[qn] + '-02')
            elif img['w'] < img['dw'] * 0.75: rep.warn(S, f'{name}: картинка {img["s"]} мыльная ({img["w"]}px при показе {int(img["dw"])}px)', QID[qn] + '-02')
            if not text.strip(): rep.fail(S, f'{name}: пустой текст результата', QID[qn] + '-02')
            if T['mode'] == 'past' and not any('прошлому опыту' in n for n in notes) and 'прошлому опыту' not in text:
                rep.fail(S, f'{name}: нет оговорки про прошлый опыт', QID[qn] + '-02')
            if T.get('solo') and not any('к вам пока не относится' in n for n in notes) and 'к вам пока не относится' not in text:
                rep.fail(S, f'{name}: нет оговорки «служу один»', QID[qn] + '-02')
            if q.get('checks'):
                st = pg.evaluate("({risk:!document.getElementById('risk').hidden,shadow:!document.getElementById('shadow').hidden,"
                                 "ess:[...document.querySelectorAll('details.essay summary')].map(s=>s.closest('details').querySelector('.body').textContent.slice(0,80))})")
                if T.get('res') == 0 and not st['risk']: rep.fail(S, f'{name}: нет предупреждения о низком ресурсе', QID[qn] + '-04')
                if T.get('care') == 0 and T['mode'] == 'now' and not st['shadow']: rep.fail(S, f'{name}: не показалась тень роли', QID[qn] + '-04')
                if len(st['ess']) != len(set(st['ess'])): rep.fail(S, f'{name}: «Суть за 4 минуты» повторяется на странице', QID[qn] + '-04')
            # поделиться в Telegram: ссылка на страницу результата с превью
            share = pg.evaluate("document.getElementById('shareTg').href")
            m = re.search(r'url=([^&]+)', share or '')
            surl = urllib.parse.unquote(m.group(1)) if m else ''
            stext = urllib.parse.unquote(re.search(r'text=([^&]*)', share).group(1)) if 'text=' in (share or '') else ''
            rm = re.search(r'quizzes/' + qn + r'/r/([\w-]+)/(\?v=\d+)?$', surl)
            if not rm: rep.fail(S, f'{name}: «Поделиться» ведёт не на страницу результата ({surl[:80]})', 'QUIZ-SHR-01')
            else:
                rpage = Path(site) / 'quizzes' / qn / 'r' / rm.group(1)
                if not (rpage / 'index.html').exists() or not (rpage / 'preview.jpg').exists():
                    rep.fail(S, f'{name}: нет страницы или картинки результата r/{rm.group(1)}/', 'QUIZ-SHR-01')
                elif title.split(' — ')[0] not in (rpage / 'index.html').read_text(encoding='utf-8'):
                    rep.fail(S, f'{name}: страница r/{rm.group(1)}/ про другой результат', 'QUIZ-SHR-01')
            if len(stext) < 200 or '**' in stext: rep.fail(S, f'{name}: текст «Поделиться» пустой или с разметкой', 'QUIZ-SHR-01')
            # копирование и «пройти заново»
            if pg.locator('#copy').count() and pg.locator('#copy').is_visible():
                pg.click('#copy'); pg.wait_for_timeout(300)
                clip = pg.evaluate('navigator.clipboard.readText().catch(()=>"")')
                html_ = pg.evaluate("document.getElementById('copy').dataset.h||''")
                if title not in clip: rep.warn(S, f'{name}: в скопированном результате нет заголовка', QID[qn] + '-02')
                if '\n\n' not in clip or not re.search(r'\*\*[^*\n]+\*\*', clip) or re.search(r'(^|\s)_[^_\n]+_', clip):
                    rep.fail(S, f'{name}: скопированный результат без пустых строк, без **жирного** или с «_»', 'QUIZ-SHR-02')
            pg.click('#again'); pg.wait_for_timeout(400)
            if pg.locator('#again').is_visible(): rep.fail(S, f'{name}: «Пройти заново» не сбросил тест', QID[qn] + '-03')
            for e in errs: rep.fail(S, f'{name}: ошибка {e[:140]}', QID[qn] + '-02')
            ctx.close()
        missing = [t for t in q['titles'] if t not in got]
        if missing: rep.fail(S, f'{qn}: не удалось получить результаты {missing}', QID[qn] + '-01')
        else: rep.ok(S, f'{qn}: все {len(q["titles"])} результатов показываются', QID[qn] + '-01')
        rep.done(S, [QID[qn] + '-02', QID[qn] + '-03'] + ([QID[qn] + '-04'] if q.get('checks') else []))
    rep.done(S, ['QUIZ-SHR-01', 'QUIZ-SHR-02'])

# ---------- 4–5. cookie и цели Метрики ----------
def sec_consent(base, b):
    S = 'Cookie'
    ctx = b.new_context(viewport={'width': 1280, 'height': 800})
    pg = ctx.new_page(); ym = []
    pg.on('request', lambda r: ym.append(r.url) if 'mc.yandex' in r.url else None)
    u = base + 'manager/'
    pg.goto(u, wait_until='networkidle')
    chk = lambda cond, msg, cid=None: rep.ok(S, msg, cid) if cond else rep.fail(S, 'НЕ ' + msg, cid)
    chk(pg.locator('#acm-cookie').count() == 1 and not ym and pg.evaluate('typeof ym') == 'undefined', 'до выбора баннер есть, Метрика не грузится', 'CK-01')
    pg.click('#acm-cookie .n'); pg.reload(wait_until='networkidle')
    chk(pg.locator('#acm-cookie').count() == 0 and not ym, 'отказ сохраняется, Метрики нет', 'CK-02')
    pg.click('[data-cookie-settings]'); pg.wait_for_timeout(200)
    chk(pg.locator('#acm-cookie').count() == 1, '«Настройки cookie» открывают баннер', 'CK-03')
    pg.click('#acm-cookie .y'); pg.wait_for_timeout(800)
    chk(pg.evaluate('typeof ym') == 'function' and len(ym) > 0, '«Принять» включает Метрику', 'CK-04')
    pg.reload(wait_until='networkidle'); pg.wait_for_timeout(500)
    chk(pg.locator('#acm-cookie').count() == 0 and pg.evaluate('typeof ym') == 'function', 'после согласия баннера нет, Метрика работает', 'CK-05')
    pg.evaluate("document.cookie='_ym_uid=1; path=/'")
    pg.click('[data-cookie-settings]'); pg.wait_for_timeout(200)
    with pg.expect_navigation(): pg.click('#acm-cookie .n')
    pg.wait_for_timeout(400)
    chk(pg.evaluate('typeof ym') == 'undefined' and '_ym_uid' not in pg.evaluate('document.cookie'), 'отзыв согласия выключает Метрику и удаляет её cookie', 'CK-06')
    pg.evaluate("localStorage.setItem('acm_consent_v2',JSON.stringify({c:'granted',t:Date.now()-400*864e5}))"); pg.reload(wait_until='networkidle')
    chk(pg.locator('#acm-cookie').count() == 1 and pg.evaluate('typeof ym') == 'undefined', 'через 12 месяцев баннер снова', 'CK-07')
    for p in ['cookies/', 'privacy/', 'quizzes/visionary/']:
        q = ctx.new_page(); q.goto(base + p, wait_until='networkidle')
        if q.locator('[data-cookie-settings]').count() == 0: rep.fail(S, f'{p}: нет ссылки «Настройки cookie»', 'CK-03')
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
            run_quiz(pg, base + f'quizzes/{qn}/', {**C.QUIZZES[qn].get('defaults', {}), **{k: 3 for k in sc}, 'mode': 'now', 'like': 5})
            goals = pg.evaluate('window.__goals')
            if consent == 'granted':
                miss = [g for g in C.GOALS if g not in goals]
                chk(not miss, f'{qn}: цели Метрики после согласия отправляются' + (f' (нет {miss})' if miss else ''), GID[qn]['granted'])
            else:
                chk(not goals, f'{qn}: после отказа цели не отправляются', GID[qn]['denied'])
            ctx.close()

# ---------- 5б. закрытый тест «Санга в команде» (в демо-режиме, данные только в браузере) ----------
def sec_sanga(base, b, site):
    S = 'Санга'
    url = base + C.SANGA
    page_file = site / C.SANGA / 'index.html'
    src = page_file.read_text(encoding='utf-8')
    chk = lambda cond, msg, cid=None: rep.ok(S, msg, cid) if cond else rep.fail(S, 'НЕ ' + msg, cid)
    chk('noindex' in src, 'страница закрыта от поисковиков (noindex)', 'SAN-01')
    refs = [str(f.relative_to(site)) for f in site.rglob('*.html') if f != page_file and 'practicum/sanga' in f.read_text(encoding='utf-8', errors='ignore')]
    chk(not refs, 'на тест нет ссылок с других страниц' + (f' (есть в {refs})' if refs else ''), 'SAN-02')
    real = re.search(r"const API_URL='([^']+)'", src)
    errs = []
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, reduced_motion='reduce')
    if real:
        # Подключён настоящий сервер: сценарии гоняем в демо-режиме (подменяем API_URL на пустой), чтобы не писать тестовые данные
        chk(real.group(1).startswith('https://script.google.com/macros/s/') and real.group(1).endswith('/exec'), 'API_URL — адрес веб-приложения Apps Script (/exec)')
        demo_src = src.replace(real.group(0), "const API_URL=''")
        ctx.route(lambda u: u.split('#')[0].split('?')[0].rstrip('/').endswith(C.SANGA.rstrip('/')),
                  lambda r: r.fulfill(status=200, body=demo_src, content_type='text/html; charset=utf-8'))
    pg = ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.clock.install()
    DB = "JSON.parse(localStorage.getItem('sanga_demo_db'))"
    def setteam(code, **kw):
        pg.evaluate("([c,k])=>{const d=%s;Object.assign(d.teams[c],k);localStorage.setItem('sanga_demo_db',JSON.stringify(d))}" % DB, [code, kw])
    def answer(picks):
        for i, v in enumerate(picks):
            pg.wait_for_selector('#quiz.on .opt'); pg.locator('#q .opt').nth(v).click(); pg.clock.run_for(300); pg.wait_for_timeout(30)
    def open_hash(h):
        pg.goto(url + h); pg.reload(); pg.wait_for_timeout(300)
    def no_overflow(where):
        w = pg.evaluate('document.documentElement.scrollWidth')
        if w > 391: rep.fail(S, f'{where}: страница шире экрана ({w}px)', 'SAN-44')
    # 1. создание
    pg.goto(url); pg.wait_for_selector('#create.on')
    chk(pg.locator('#prevBars .par').count() == 5 and pg.text_content('#prevSum').strip() != '', 'на первой странице есть превью результата', 'SAN-03')
    pg.click('#createBtn'); chk(pg.text_content('#createErr') != '', 'пустая форма показывает ошибку', 'SAN-04')
    pg.fill('#fLeader', 'Лидер'); pg.fill('#fTeam', '<b>Кухня</b>'); pg.fill('#fEmail', 'a@b.ru'); pg.fill('#fSize', '6'); pg.check('#fAgree')
    pg.click('#createBtn'); pg.clock.run_for(400); pg.wait_for_selector('#created.on')
    team_link = pg.text_content('#cdTeamLink'); key_link = pg.text_content('#cdLeaderLink')
    code, key = team_link.split('#t=')[1], key_link.split('#r=')[1]
    chk(team_link in pg.text_content('#cdInvite'), 'текст-приглашение содержит ссылку для команды', 'SAN-05')
    no_overflow('создание')
    # 2. севак: тест, двойной клик, результат, повторный заход
    open_hash('#t=' + code); pg.wait_for_selector('#intro.on')
    chk('<b>' in pg.text_content('#inTeam'), 'название команды выводится как текст, а не HTML', 'SAN-06')
    pg.click('#inStart'); answer([1] * 13)
    pg.wait_for_selector('#quiz.on .opt'); pg.locator('#q .opt').nth(1).click(); pg.clock.run_for(240)
    try: pg.locator('#q .opt').nth(2).click(timeout=300)
    except Exception: pass
    pg.clock.run_for(800); pg.wait_for_selector('#result.on')
    chk(len(pg.evaluate(DB)['teams'][code]['rows']) == 1, 'двойной клик на последнем вопросе даёт один ответ', 'SAN-07')
    chk(pg.locator('#resPars .par').count() == 5 and pg.locator('#resSteps .cta').count() == 1, 'севак видит свой профиль и шаг', 'SAN-08')
    no_overflow('результат севака')
    open_hash('#t=' + code); pg.wait_for_selector('#intro.on')
    chk(pg.is_visible('#inMine') and not pg.is_visible('#inStart'), 'при повторном заходе предлагается свой результат, «Начать» скрыта', 'SAN-09')
    # 3. лидер: меньше 4 ответов
    open_hash('#r=' + key); pg.wait_for_selector('#leader.on')
    chk(pg.locator('#ldActions button').first.is_disabled(), 'при <4 ответах завершить тест нельзя', 'SAN-10')
    chk(pg.locator('#report .rz').count() == 0, 'пока тест открыт, статистики нет', 'SAN-11')
    # 4. автообновление
    setteam(code, rows=[[2] * 14] * 4)
    pg.clock.run_for(61000); pg.wait_for_timeout(300)
    chk(pg.text_content('#ldCount') == '4' and not pg.locator('#ldActions button').first.is_disabled(), 'число ответивших обновляется само, кнопка завершения включается', 'SAN-12')
    # 5. тест лидера: свои формулировки
    pg.click('#ldPred'); answer([3] * 10)
    chk('с вами' in pg.text_content('#q h2'), 'в тесте лидера свои формулировки вопросов', 'SAN-13')
    answer([3] * 4); pg.wait_for_selector('#leader.on')
    # 6. срок прошёл, <4 → продление
    setteam(code, rows=[[2] * 14] * 3, deadline=0)
    open_hash('#r=' + key); pg.wait_for_selector('#leader.on')
    chk('Продлить' in pg.text_content('#ldActions'), 'после срока при <4 ответах предлагается продлить', 'SAN-14')
    pg.locator('#ldActions button').first.click(); pg.clock.run_for(400); pg.wait_for_timeout(200)
    chk(not pg.evaluate(DB)['teams'][code]['closedAt'] and pg.evaluate(DB)['teams'][code]['deadline'] > 0, 'продление открывает тест снова', 'SAN-15')
    # 7. отчёт: три разных команды
    rows_a = [[3,2,2,3,2,3,2,3,3,3,3,2,3,3],[2,1,1,1,1,2,1,2,2,2,2,0,2,2],[1,0,0,0,1,0,1,1,1,1,0,0,1,4],[0,0,0,1,1,1,1,2,1,2,4,0,4,4],[2,2,1,2,1,1,0,1,0,1,1,1,1,1]]
    cases = [
        ('SAN-16', 'лидер выше команды', [3,3,2,3,2,3,2,3,3,3,3,3,3,3], rows_a, ['заметно лучше', 'Средние цифры прячут']),
        ('SAN-17', 'сильная команда', [3,2,2,3,2,3,3,3,3,3,3,2,3,3], [[3,3,2,3,2,3,3,3,3,3,3,2,3,3],[3,2,2,3,3,3,2,3,3,3,2,3,3,3],[2,2,2,2,2,3,2,2,3,3,3,2,3,2],[3,3,3,3,2,3,3,3,2,3,3,3,2,3]], ['живая санга', 'сильна по всем']),
        ('SAN-18', 'неровная, лидер строже', [2,1,1,2,1,1,0,1,1,1,1,1,1,1], [[3,3,2,3,3,3,0,1,1,3,1,0,2,4],[3,3,2,3,3,3,1,1,2,3,1,0,2,4],[3,2,1,3,2,3,1,0,1,2,0,0,1,4],[3,3,3,3,3,2,0,1,1,3,1,1,2,3]], ['Картина неровная', 'Кришны на них мало', 'строже']),
    ]
    for cid, name, pred, rows, must in cases:
        setteam(code, rows=rows, pred=pred, closedAt=1, deadline=9e15)
        open_hash('#r=' + key); pg.wait_for_selector('#leader.on'); pg.wait_for_timeout(200)
        txt = pg.text_content('#report')
        miss = [m for m in must if m not in txt]
        chk(not miss, f'разбор «{name}»' + (f': нет {miss}' if miss else ''), cid)
        if txt.count('чувствуют себя своими') and 'лишними' in pg.text_content('.rz'):
            rep.fail(S, f'разбор «{name}»: «чувствуют себя своими» рядом с сигналом «лишние»', 'SAN-31')
    chk(pg.locator('#report .rz p').count() >= 4, 'разбор отчёта из нескольких абзацев', 'SAN-19')
    chk(pg.locator('#report .keep .par').count() == 1 and pg.locator('#report .par').count() == 5, 'профиль из 5 параметров', 'SAN-20')
    chk(pg.locator('#report .track .pred').count() == 5, 'ответы лидера отмечены на профиле', 'SAN-21')
    chk(pg.locator('#report .dist, #report .dq').count() == 0, 'нет ответов по каждому вопросу', 'SAN-22')
    prompt = pg.text_content('#aiText')
    chk('Знание соратников: команда' in prompt and '(мой ответ)' not in prompt and '— 0' not in prompt, 'промпт для ИИ без распределения ответов', 'SAN-23')
    chk('Скачать PDF' in pg.text_content('#ldActions'), 'есть кнопка «Скачать PDF»', 'SAN-24')
    pg.emulate_media(media='print')
    hidden = pg.evaluate("['#ldLinkCard','#ldActions','.ai','#ldPredCard'].every(s=>{const e=document.querySelector(s);return !e||getComputedStyle(e).display==='none'})")
    chk(hidden, 'при печати скрыты ссылки, кнопки и блок ИИ', 'SAN-25')
    pg.emulate_media(media='screen')
    no_overflow('отчёт лидера')
    # 8. пример отчёта
    open_hash('#example'); pg.wait_for_selector('#example.on')
    chk(pg.locator('#exReport .rz').count() == 1 and pg.locator('#exReport .par').count() == 5, 'пример отчёта открывается', 'SAN-26')
    no_overflow('пример отчёта')
    # 9. битые ссылки
    open_hash('#t=nope12345'); chk(pg.evaluate("document.querySelector('.screen.on').id") == 'msg', 'неверная ссылка команды → сообщение', 'SAN-27')
    open_hash('#r=nope1234567890'); chk(pg.evaluate("document.querySelector('.screen.on').id") == 'msg', 'неверная ссылка лидера → сообщение', 'SAN-28')
    # 9б. крайние случаи (перенесены из ручного прогона 13–14.12.2026)
    pg.goto(url); pg.reload(); pg.wait_for_selector('#create.on')
    pg.fill('#fLeader', 'Л'); pg.fill('#fTeam', 'К'); pg.fill('#fEmail', 'плохой'); pg.fill('#fSize', '6'); pg.check('#fAgree'); pg.click('#createBtn')
    e1 = pg.text_content('#createErr'); pg.fill('#fEmail', 'a@b.ru'); pg.fill('#fSize', '1'); pg.click('#createBtn'); e2 = pg.text_content('#createErr')
    chk('email' in e1 and 'от 2' in e2, 'форма объясняет неверную почту и размер команды', 'SAN-34')
    fs = pg.evaluate("Math.min(...[...document.querySelectorAll('input[type=text],input[type=email],input[type=number]')].map(i=>parseFloat(getComputedStyle(i).fontSize)))")
    chk(fs >= 16, f'поля ввода не мельче 16px, iPhone не увеличивает страницу ({fs}px)', 'SAN-39')
    pg.click('#lostLink'); pg.fill('#rEmail', 'a@b.ru'); pg.locator('#resendForm button').click(); pg.clock.run_for(400); pg.wait_for_timeout(100)
    chk('отправили' in pg.text_content('#resendMsg'), 'форма «Прислать ссылку на почту» отвечает', 'SAN-42')
    setteam(code, rows=[[2] * 14] * 5, size=3, pred=None, closedAt=None, deadline=9e15)
    open_hash('#r=' + key); pg.wait_for_selector('#leader.on')
    chk(pg.text_content('#ldCountL').strip() == 'ответили', 'счётчик без «из N», если ответило больше заявленного', 'SAN-35')
    setteam(code, rows=[[1,1,1,1,1,1,1,1,1,1,4,1,4,4]] * 5, size=6, closedAt=1)
    open_hash('#r=' + key); pg.wait_for_selector('#leader.on'); pg.wait_for_timeout(200)
    chk(pg.locator('#report .rz').count() == 1 and pg.locator('#report .par').count() == 4, 'отчёт строится, если все ответили «⚑» в «Трудностях»', 'SAN-36')
    setteam(code, rows=[[2] * 14] * 4, pred=[2] * 14)
    open_hash('#r=' + key); pg.wait_for_selector('#leader.on'); pg.wait_for_timeout(200)
    t = pg.text_content('.rz')
    chk('Слабее всего' not in t and 'Ближе всего к опоре' not in t, 'при одинаковых параметрах нет «слабее всего» и «ближе к опоре»', 'SAN-37')
    setteam(code, pred=None)
    open_hash('#r=' + key); pg.wait_for_selector('#leader.on'); pg.click('#ldPred'); answer([3] * 14); pg.wait_for_selector('#leader.on'); pg.wait_for_timeout(200)
    chk(pg.locator('#report .track .pred').count() == 5, 'лидер может пройти тест после завершения, его ответы появляются на профиле', 'SAN-41')
    setteam(code, closedAt=None, deadline=0)
    pg.evaluate("c=>localStorage.removeItem('sanga_done_'+c)", code)
    open_hash('#t=' + code)
    chk(pg.evaluate("document.querySelector('.screen.on').id") == 'msg' and 'завершён' in pg.text_content('#msgT'), 'после срока севак видит «Тест завершён»', 'SAN-40')
    setteam(code, deadline=9e15)
    open_hash('#t=' + code); pg.wait_for_selector('#intro.on'); pg.click('#inStart'); pg.wait_for_selector('#quiz.on')
    pg.keyboard.press('3'); pg.clock.run_for(300); pg.wait_for_timeout(50)
    chk(pg.text_content('#qCount').startswith('2 из'), 'клавиши 1–5 выбирают ответ', 'SAN-38')
    # 10. тёмная тема
    dctx = b.new_context(viewport={'width': 360, 'height': 780}, color_scheme='dark', reduced_motion='reduce')
    dp = dctx.new_page(); dp.on('pageerror', lambda e: errs.append(str(e)))
    dp.goto(url + '#example'); dp.wait_for_timeout(600)
    chk(dp.evaluate('document.documentElement.scrollWidth') <= 361, 'тёмная тема 360px: страница не шире экрана', 'SAN-29')
    dctx.close()
    chk(not errs, 'без ошибок JavaScript' + (f': {errs[:3]}' if errs else ''), 'SAN-30')
    ctx.close()
    rep.done(S, ['SAN-31', 'SAN-44'])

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
            if not meta.get(k): rep.fail(S, f'{p or "/"}: нет {k}', 'OG-01')
        d = meta.get('og:description', '')
        if len(d) > C.OG_DESC_MAX: rep.warn(S, f'{p or "/"}: описание длиннее {C.OG_DESC_MAX} знаков ({len(d)})', 'OG-03')
        img = meta.get('og:image', '')
        m = re.search(r'/ACM/(.+)$', img)
        if m:
            pth = site / m.group(1)
            if not pth.exists(): rep.fail(S, f'{p or "/"}: картинка превью {m.group(1)} не существует', 'OG-02')
            elif Image.open(pth).size != C.OG_SIZE: rep.warn(S, f'{p or "/"}: картинка превью {Image.open(pth).size}, а нужно {C.OG_SIZE}', 'OG-02')
    rep.ok(S, 'мета-теги превью проверены', 'OG-01')
    rep.done(S, ['OG-02', 'OG-03'])

# ---------- 7. вес ----------
def sec_weight(base, b, site):
    S = 'Вес'
    for f in site.rglob('*'):
        if f.suffix in ('.webp', '.jpg', '.png') and f.stat().st_size > C.MAX_IMAGE_KB * 1024 and 'preview' not in f.name:
            rep.warn(S, f'{f.relative_to(site)}: {f.stat().st_size // 1024} КБ (больше {C.MAX_IMAGE_KB})', 'WGT-01')
    for p in C.ROLE_PAGES + list(f'quizzes/{q}/' for q in C.QUIZZES):
        pg = b.new_page(viewport={'width': 1440, 'height': 900}); sizes = []
        pg.on('response', lambda r: sizes.append(int(r.headers.get('content-length', 0) or 0)) if '127.0.0.1' in r.url else None)
        pg.goto(base + p, wait_until='networkidle'); pg.wait_for_timeout(300)
        kb = sum(sizes) // 1024
        (rep.warn if kb > C.MAX_FIRST_SCREEN_KB else rep.ok)(S, f'{p}: первый экран {kb} КБ', 'WGT-02')
        if p in C.ROLE_PAGES:
            eager = pg.evaluate("[...document.images].filter(i=>i.getBoundingClientRect().top>innerHeight*1.5&&i.loading!=='lazy').map(i=>i.getAttribute('src'))")
            for e in eager: rep.warn(S, f'{p}: картинка ниже первого экрана без ленивой подгрузки: {e}', 'WGT-03')
        pg.close()
    rep.done(S, ['WGT-01', 'WGT-02', 'WGT-03'])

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
    secs = ['static', 'pages', 'visual', 'og', 'weight'] + ([] if a.quick else ['quizzes', 'consent', 'sanga'])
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
        if 'quizzes' in secs: sec_quizzes(base, b, site)
        if 'consent' in secs: sec_consent(base, b)
        if 'sanga' in secs: sec_sanga(base, b, site)
        b.close()
    if a.save_baseline and (out / 'shots').exists(): save_baseline(out)
    lines = [f'# Регресс: {a.target}, {time.strftime("%Y-%m-%d %H:%M")}, {int(time.time() - t0)} c', '']
    for st in ('FAIL', 'WARN', 'OK'):
        rows = [r for r in rep.rows if r[0] == st]
        if rows:
            lines.append(f'## {st} ({len(rows)})')
            lines += [f'- [{r[1]}] ' + (f'{r[3]}: ' if r[3] else '') + r[2] for r in rows]; lines.append('')
    (out / 'report.md').write_text('\n'.join(lines), encoding='utf-8')
    # итог по ID для таблицы «Регресс АЦМ — каталог проверок»: {ID: {result, notes}}
    (out / 'results.json').write_text(json.dumps({'target': a.target, 'sections': secs, 'checks': rep.by_id()}, ensure_ascii=False, indent=1), encoding='utf-8')
    print('\n'.join(lines))
    sys.exit(1 if rep.failed() else 0)

if __name__ == '__main__':
    main()
