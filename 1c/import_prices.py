"""Розничные цены из отчёта 1С «Оценка остатков товаров» (вид цены «Розница») → prices.json для сайта.

В 1С: Склад → Отчёты → «Оценка остатков товаров», вид цены «Розница», сохранить как .xls или .xlsx.
    python 1c/import_prices.py Оценка.xls prices.json

Цена = «Оценка» / «Количество» по каждой строке «Наименование (АРТИКУЛ) сезон, цвет|размер».
Для варианта берётся цена со склада «Лиственная», иначе самая частая цена по магазинам.
В файле: base — цена артикула (самая частая), variants — только варианты с другой ценой.
"""
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

WAREHOUSE = 'Склад Лиственная'
LINE = re.compile(r'^(.*)\(([^()]+)\)\s*([^,]*),\s*(.*)$')


def sheet_rows(path):
    if Path(path).suffix.lower() == '.xls':
        import xlrd
        sheet = xlrd.open_workbook(str(path)).sheet_by_index(0)
        return [sheet.row_values(r) for r in range(sheet.nrows)]
    from openpyxl import load_workbook
    return [list(r) for r in load_workbook(path, read_only=True, data_only=True).active.iter_rows(values_only=True)]


def number(value):
    if isinstance(value, (int, float)):
        return float(value)
    try:
        return float(str(value).replace('\xa0', '').replace(' ', '').replace(',', '.'))
    except ValueError:
        return None


def convert(path):
    rows = sheet_rows(path)
    header = next(i for i, r in enumerate(rows) if any(str(c).strip() == 'Номенклатура, Характеристика' for c in r))
    cols = {str(c).strip(): i for i, c in enumerate(rows[header]) if str(c).strip()}
    name_col, qty_col, sum_col = cols['Номенклатура, Характеристика'], cols['Количество'], cols['Оценка']
    found = defaultdict(lambda: defaultdict(Counter))  # вариант → склад → цена → строк
    store, skipped = None, 0
    for row in rows[header + 1:]:
        first = str(row[0] or '').strip()
        text = str(row[name_col] or '').strip()
        if first and not text:
            store = first
            continue
        match = LINE.match(text)
        qty, total = number(row[qty_col]), number(row[sum_col])
        if not match or not qty or qty <= 0 or total is None or total < 0:
            skipped += 1
            continue
        parts = match.group(4).split('|')
        variant = (match.group(2).strip(), parts[0].strip(), parts[1].strip() if len(parts) > 1 else '')
        found[variant][store][round(total / qty, 2)] += 1
    variant_price = {}
    for variant, stores in found.items():
        pool = stores.get(WAREHOUSE) or sum(stores.values(), Counter())
        variant_price[variant] = pool.most_common(1)[0][0]
    by_article = defaultdict(Counter)
    for (article, _, _), price in variant_price.items():
        by_article[article][price] += 1
    base = {article: prices.most_common(1)[0][0] for article, prices in by_article.items()}
    variants = [[a, c, z, p] for (a, c, z), p in sorted(variant_price.items()) if p != base[a]]
    clean = lambda p: int(p) if p == int(p) else p
    moscow = timezone(timedelta(hours=3))
    return {
        'updatedAt': datetime.now(moscow).isoformat(timespec='seconds'),
        'base': {a: clean(p) for a, p in sorted(base.items())},
        'variants': [[a, c, z, clean(p)] for a, c, z, p in variants],
    }, skipped


if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    body, skipped = convert(sys.argv[1])
    json.dump(body, open(sys.argv[2], 'w', encoding='utf-8'), ensure_ascii=False)
    print(f'{len(body["base"])} артикулов, вариантов с особой ценой: {len(body["variants"])}, пропущено строк: {skipped}')
