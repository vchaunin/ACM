#!/usr/bin/env python3
"""Строки для листа «Результаты» таблицы «Регресс АЦМ — каталог проверок».

  python3 tools/regress/to_sheet.py RUN_ID [--results /tmp/acm-regress/results.json] [--extra SRV-01=OK] [--extra SAN-32=FAIL:что не так]

Печатает JSON-массив строк [Прогон, Дата, ID, Результат, Комментарий] — его целиком передают в update_values
на следующие пустые строки листа «Результаты». Дата — сегодняшняя, ДД.ММ.ГГГГ.
"""
import argparse, json, time
ap = argparse.ArgumentParser()
ap.add_argument('run_id')
ap.add_argument('--results', default='/tmp/acm-regress/results.json')
ap.add_argument('--extra', action='append', default=[], help='ID=РЕЗУЛЬТАТ[:комментарий] для скриптов и ручных проверок')
a = ap.parse_args()
checks = json.load(open(a.results, encoding='utf-8'))['checks'] if a.results != '-' else {}
for e in a.extra:
    cid, _, rest = e.partition('='); res, _, note = rest.partition(':')
    checks[cid] = {'result': res, 'notes': [note] if note else []}
day = time.strftime('%d.%m.%Y')
rows = [[a.run_id, day, cid, v['result'], '; '.join(v['notes'])[:300]] for cid, v in sorted(checks.items())]
print(json.dumps(rows, ensure_ascii=False))
