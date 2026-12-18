"""Audit civil dates against explicit source contracts before joining CSV data."""
import argparse
import csv
from datetime import date
import json
from pathlib import Path
import re

ORDERS = ('MDY', 'DMY', 'YMD')
PROFILES = (*ORDERS, 'ROC_YMD')
ISO = re.compile(r'[0-9]{4}-[0-9]{2}-[0-9]{2}\Z')
NUMERIC = re.compile(r'([0-9]{1,4})([./-])([0-9]{1,2})\2([0-9]{1,4})\Z')
RULES = {
    'ok_iso': 'DG-01', 'ok_contract': 'DG-02', 'ambiguous': 'DG-03',
    'needs_contract': 'DG-04', 'invalid': 'DG-05', 'missing': 'DG-06',
    'profile_conflict': 'DG-07',
}

def as_date(parts, order):
    layout = order.removeprefix("ROC_")
    y, m, d = (parts[layout.index(c)] for c in 'YMD')
    if len(m) > 2 or len(d) > 2:
        return None
    if order == 'ROC_YMD':
        if len(y) > 3 or int(y) < 1:
            return None
        year = int(y) + 1911
    else:
        if len(y) != 4:
            return None
        year = int(y)
    try:
        return date(year, int(m), int(d)).isoformat()
    except ValueError:
        return None

def inspect_date(raw, profile=None):
    if profile is not None and profile not in PROFILES:
        raise ValueError(f'Unknown profile: {profile}')
    def report(status, normalized=None, candidates=()):
        return dict(status=status, normalized=normalized, candidates=list(candidates),
                    rule_id=RULES[status])
    value = raw.strip()
    if not value:
        return report('missing')
    if ISO.fullmatch(value):
        try:
            return report('ok_iso', date.fromisoformat(value).isoformat())
        except ValueError:
            return report('invalid')
    match = NUMERIC.fullmatch(value)
    if not match:
        return report('invalid')
    parts = match.group(1, 3, 4)
    candidates = sorted({v for p in PROFILES if (v := as_date(parts, p))})
    if profile:
        expected = as_date(parts, profile)
        if expected is not None:
            return report('ok_contract', expected)
        return report('profile_conflict' if candidates else 'invalid', candidates=candidates)
    if len(candidates) > 1:
        return report('ambiguous', candidates=candidates)
    return report('needs_contract' if candidates else 'invalid', candidates=candidates)

def audit(file, config):
    if not isinstance(config, dict) or any(
        not isinstance(k, str) or v not in PROFILES for k,v in config.items()
    ):
        raise ValueError('Contracts must map source IDs to MDY, DMY, YMD or ROC_YMD.')
    reader = csv.DictReader(file, strict=True)
    if not reader.fieldnames or set(('id','source','date')) - set(reader.fieldnames):
        raise ValueError('CSV requires id, source, date headers.')
    if len(reader.fieldnames) != len(set(reader.fieldnames)):
        raise ValueError('CSV has duplicate headers.')
    rows = []
    seen = set()
    for row in reader:
        if None in row or any(v is None for v in row.values()):
            raise ValueError(f'Malformed CSV record ending on line {reader.line_num}.')
        key = (row['source'], row['id'])
        if not all(k.strip() for k in key) or key in seen:
            raise ValueError(f'Blank or repeated source/id on line {reader.line_num}.')
        seen.add(key)
        profile = config.get(row['source'])
        rows.append(dict(id=row['id'], source=row['source'], raw=row['date'],
                         profile=profile, **inspect_date(row['date'], profile)))
    return dict(total=len(rows), released=sum(r['normalized'] is not None for r in rows),
                held=sum(r['normalized'] is None for r in rows), rows=rows)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('csv', type=Path)
    p.add_argument('--contracts', type=Path)
    p.add_argument('--require-clean', action='store_true', help='Exit 2 if any dates are held.')
    args = p.parse_args()
    try:
        config = json.loads(args.contracts.read_text(encoding='utf-8-sig')) if args.contracts else {}
        with args.csv.open(encoding='utf-8-sig', newline='') as f:
            result = audit(f, config)
    except (OSError, ValueError, csv.Error) as exc:
        p.exit(1, f'dategate: {exc}\n')
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 2 if args.require_clean and result['held'] else 0

if __name__ == '__main__':
    raise SystemExit(main())
