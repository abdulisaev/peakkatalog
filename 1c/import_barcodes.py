"""Штрихкоды из 1С → тело запроса POST /api/sync/barcodes.

В 1С: «Штрихкоды номенклатуры» → Еще → Вывести список… → ОК → сохранить как .mxl или .xlsx.
    python 1c/import_barcodes.py Штрихкоды.mxl barcodes-sync.json

Артикул берётся из скобок в наименовании («Кроссовки PEAK kids (EK2369H)»),
цвет и размер — из характеристики «black/blue|30», как в выгрузке остатков.
"""
import json
import re
import sys
from datetime import datetime, timedelta, timezone


def mxl_cells(path):
    data = open(path, 'rb').read()
    text = data[data.index(b'{'):].decode('utf-8-sig', errors='replace')
    head = '"Единица хранения"}'
    text = text[text.index(head) + len(head):]
    end = text.find('\n{5,0,00000000')
    text = text[:end if end > 0 else None]
    found = re.finditer(r'\{"#","((?:[^"]|"")*)"\}|\{1,0\}', text)
    cells = [m.group(1).replace('""', '"') if m.group(1) is not None else '' for m in found]
    if len(cells) % 5:
        raise SystemExit('Неожиданная структура .mxl: ожидалось 5 колонок')
    return [cells[i:i + 5] for i in range(0, len(cells), 5)]


def xlsx_cells(path):
    from openpyxl import load_workbook
    sheet = load_workbook(path, read_only=True, data_only=True).active
    rows = [[str(v or '') for v in row] for row in sheet.iter_rows(values_only=True)]
    header = [h.strip() for h in rows[0]]
    pick = [header.index(name) for name in ('Штрихкод', 'Номенклатура', 'Характеристика')]
    return [[row[i] for i in pick] for row in rows[1:] if any(row)]


def convert(path):
    table = mxl_cells(path) if path.lower().endswith('.mxl') else xlsx_cells(path)
    rows, seen, skipped = [], {}, 0
    for code, name, characteristic, *_ in table:
        code = code.strip()
        article = re.search(r'\(([^()]+)\)', name)
        if not code or not article or not re.fullmatch(r'[\x21-\x7e]{4,48}', code):
            skipped += 1
            continue
        parts = characteristic.split('|')
        row = [code, article.group(1).strip(), parts[0].strip(), parts[1].strip() if len(parts) > 1 else '']
        target = (row[1].upper(), row[2].lower(), row[3].upper())
        if code in seen:
            if seen[code] != target:
                raise SystemExit(f'Штрихкод {code} привязан к разным товарам')
            continue
        seen[code] = target
        rows.append(row)
    moscow = timezone(timedelta(hours=3))
    return {'updatedAt': datetime.now(moscow).isoformat(timespec='seconds'), 'rows': rows}, skipped


if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    body, skipped = convert(sys.argv[1])
    json.dump(body, open(sys.argv[2], 'w', encoding='utf-8'), ensure_ascii=False)
    print(f'{len(body["rows"])} штрихкодов, пропущено строк: {skipped}')
