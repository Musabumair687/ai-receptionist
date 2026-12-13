#!/usr/bin/env python3
"""Generate CSV files from the canonical JSON files. JSON is the source of truth; never edit the CSVs by hand.
Encoding: UTF-8 (no BOM). Lists/objects are stored as JSON text in a single cell. Booleans are 'true'/'false'. null is an empty cell.
Run from anywhere:  python3 validation/build_csv.py
"""
import csv, json, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def cell(v):
    if v is None: return ""
    if isinstance(v, bool): return "true" if v else "false"
    if isinstance(v, (list, dict)): return json.dumps(v, ensure_ascii=False)
    if isinstance(v, float): return repr(v)
    return str(v)

TARGETS = [("services/services.json", "services", "services/services.csv"),
           ("faqs/faqs.json", "faqs", "faqs/faqs.csv"),
           ("evaluation/evaluation_cases.json", "cases", "evaluation/evaluation_cases.csv")]

def main():
    for src, key, dst in TARGETS:
        with open(os.path.join(ROOT, src), encoding="utf-8") as f:
            records = json.load(f)[key]
        fields = list(records[0].keys())
        with open(os.path.join(ROOT, dst), "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
            w.writeheader()
            for r in records:
                assert list(r.keys()) == fields, f"{src}: inconsistent keys in {r.get(fields[0])}"
                w.writerow({k: cell(r[k]) for k in fields})
        print(f"wrote {dst}: {len(records)} rows, {len(fields)} columns")

if __name__ == "__main__":
    main()
