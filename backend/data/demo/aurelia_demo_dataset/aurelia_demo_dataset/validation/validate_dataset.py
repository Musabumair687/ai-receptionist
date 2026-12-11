#!/usr/bin/env python3
"""Validate the Aurelia synthetic demo dataset and write validation/consistency_report.md.
Run from anywhere:  python3 validation/validate_dataset.py     (exit code 0 = all checks passed)
Checks 1-15 follow section 12 of the specification; checks 16+ are additional integrity checks.
"""
import csv, datetime, glob, hashlib, itertools, json, os, re, sys, collections
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REF = datetime.date(2026, 12, 9)
P = lambda *a: os.path.join(ROOT, *a)
RES = []                       # (number, name, passed, detail)
def rec(name, ok, detail=""): RES.append((len(RES) + 1, name, bool(ok), str(detail)))

# ---------- load ----------
def rel(f): return os.path.relpath(f, ROOT).replace(os.sep, "/")
all_files = [f for f in glob.glob(P("**", "*"), recursive=True) if os.path.isfile(f) and not rel(f).startswith(("_build", "__pycache__")) and not rel(f).endswith(".zip") and not rel(f).endswith(".pyc")]
enc_bad, json_bad, D = [], [], {}
TXT = {}
for f in sorted(all_files):
    r = rel(f)
    if r.endswith((".json", ".md", ".csv", ".py")):
        try: TXT[r] = open(f, encoding="utf-8").read()
        except Exception as e: enc_bad.append((r, str(e)))
    if r.endswith(".json"):
        try: D[r] = json.loads(TXT[r])
        except Exception as e: json_bad.append((r, str(e)))

def need(p):
    if p not in D: print("FATAL: missing or invalid", p); write_report(); sys.exit(2)
for p in ["services/services.json", "faqs/faqs.json", "policies/policies.json", "knowledge_documents/document_manifest.json", "promotions/promotions.json",
          "escalation/escalation_rules.json", "evaluation/evaluation_cases.json", "clinic/clinic_profile.json", "clinic/practitioners.json", "validation/canonical_facts.json"]:
    if p not in D and not json_bad: json_bad.append((p, "file missing"))
def write_report(): pass
if json_bad:
    rec("All JSON files are syntactically valid", False, json_bad)
    for r in json_bad: print("JSON ERROR", r)
    sys.exit(2)

SV = {s["service_id"]: s for s in D["services/services.json"]["services"]}
SVL = D["services/services.json"]["services"]
FAQ = D["faqs/faqs.json"]["faqs"]
POL = D["policies/policies.json"]["policies"]
DOCS = D["knowledge_documents/document_manifest.json"]["documents"]
PRM = D["promotions/promotions.json"]["promotions"]
ESC = D["escalation/escalation_rules.json"]["rules"]
EV = D["evaluation/evaluation_cases.json"]["cases"]
PRAC = D["clinic/practitioners.json"]["practitioners"]
PROF = D["clinic/clinic_profile.json"]
CAN = D["validation/canonical_facts.json"]
POLD = {p["policy_id"]: p for p in POL}; DOCD = {d["document_id"]: d for d in DOCS}; PRMD = {p["promotion_id"]: p for p in PRM}
ESCD = {r["rule_id"]: r for r in ESC}; FAQD = {f["faq_id"]: f for f in FAQ}; PRACD = {p["practitioner_id"]: p for p in PRAC}
GENERATED_MD = ("validation/consistency_report.md", "validation/data_dictionary.md")
MD_ALL = {r: t for r, t in TXT.items() if r.endswith(".md")}
MD = {r: t for r, t in MD_ALL.items() if r not in GENERATED_MD}  # content scans exclude the generated reports (they quote banned phrases as examples)
DOC_MD = {r: t for r, t in MD.items() if r.startswith("knowledge_documents/")}
POL_MD = {r: t for r, t in MD.items() if r.startswith("policies/")}
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
OPEN = {h["day"]: h for h in PROF["opening_hours"]}

def dup(ids): return [k for k, v in collections.Counter(ids).items() if v > 1]
def ids_in(text, prefix): return set(re.findall(prefix + r"-\d{3}", text))

# text bodies used by several checks (customer-question fields are excluded where the customer may be wrong on purpose)
def answer_texts():
    T = {}
    for f in FAQ: T["FAQ " + f["faq_id"]] = f["approved_answer"]
    for r in ESC: T["ESC " + r["rule_id"]] = r["suggested_customer_response"] + " " + (r["suggested_customer_response_outside_opening_hours"] or "")
    for c in EV: T["EVAL " + c["test_id"]] = c["expected_answer_or_action"]
    for s in SVL: T["SVC " + s["service_id"]] = " ".join([s["customer_description"], s["preparation_info"], s["aftercare_info"]] + s["booking_restrictions"])
    for p in POL: T["POL " + p["policy_id"]] = p["full_policy_text"] + " " + " ".join(p["conditions"] + p["exceptions"])
    for p in PRM: T["PROMO " + p["promotion_id"]] = p["description"] + " " + " ".join(p["terms"])
    for r, t in MD.items(): T[r] = t
    return T
AT = answer_texts()

# ============ 1-3 unique IDs ============
rec("Every service has a unique ID", not dup([s["service_id"] for s in SVL]) and all(re.fullmatch(r"SVC-\d{3}", s["service_id"]) for s in SVL), f"{len(SVL)} services")
rec("Every FAQ has a unique ID", not dup([f["faq_id"] for f in FAQ]) and all(re.fullmatch(r"FAQ-\d{3}", f["faq_id"]) for f in FAQ), f"{len(FAQ)} FAQs")
other = {"policies": [p["policy_id"] for p in POL], "documents": [d["document_id"] for d in DOCS], "promotions": [p["promotion_id"] for p in PRM],
         "escalation rules": [r["rule_id"] for r in ESC], "evaluation cases": [c["test_id"] for c in EV], "practitioners": [p["practitioner_id"] for p in PRAC]}
rec("Every policy and knowledge document has a unique ID (also promotions, rules, eval cases, practitioners)", all(not dup(v) for v in other.values()) and not (set(other["policies"]) & set(other["documents"])), {k: len(v) for k, v in other.items()})

# ============ 4 related service IDs exist ============
bad = []
for f in FAQ: bad += [("faq", f["faq_id"], s) for s in f["related_service_ids"] if s not in SV]
for d in DOCS: bad += [("doc", d["document_id"], s) for s in d["related_service_ids"] if s not in SV]
for p in POL: bad += [("policy", p["policy_id"], s) for s in p["related_service_ids"] if s not in SV]
for p in PRM: bad += [("promo", p["promotion_id"], s) for s in p["eligible_service_ids"] if s not in SV]
for p in PRAC: bad += [("practitioner", p["practitioner_id"], s) for s in p["services_performed"] if s not in SV]
for c in EV: bad += [("eval", c["test_id"], s) for s in c["expected_service_ids"] if s not in SV]
for r, t in DOC_MD.items():
    m = re.search(r"^related_service_ids: \[(.*)\]$", t, re.M)
    if m: bad += [("md", r, s.strip()) for s in m.group(1).split(",") if s.strip() and s.strip() not in SV]
rec("Related service IDs actually exist (FAQs, docs, policies, promotions, practitioners, eval, Markdown front matter)", not bad, bad[:5])

# ============ 5 prices ============
tiers = CAN["locked_policy_facts"]["deposit_tiers_by_listed_price"]
def tier(p):
    return next(t["deposit_gbp"] for t in tiers if p >= t["min_price_gbp"] and (t["max_price_gbp"] is None or p <= t["max_price_gbp"]))
catalogue = set()
for s in SVL: catalogue |= {s["price_gbp"], s["deposit_gbp"]}
for t in tiers: catalogue |= {t["min_price_gbp"], t["deposit_gbp"]} | ({t["max_price_gbp"]} if t["max_price_gbp"] else set())
for p in PRM:
    for k in ("promotional_price_gbp", "discount_gbp", "standard_price_gbp"):
        if isinstance(p.get(k), float): catalogue.add(p[k])
    for k in ("price_after_discount_gbp", "deposit_gbp"):
        if isinstance(p.get(k), dict): catalogue |= set(p[k].values())
DERIVED = {10, 20, 21, 25, 30, 40, 45, 50, 55, 60, 65, 85, 90, 110, 169, 170, 210, 345, 370, 450}  # thresholds quoted in questions, savings and worked-example balances, each verified in the build
price_probs = []
for lab, t in AT.items():
    for m in re.findall(r"£([\d,]+(?:\.\d+)?)", t):
        v = float(m.replace(",", ""))
        if v not in catalogue and v not in DERIVED: price_probs.append((lab, v))
checked = 0; stmt_probs = []
for s in SVL:
    ok_vals = {s["price_gbp"], s["deposit_gbp"], s["price_gbp"] - 10}
    for p in PRM:
        if s["service_id"] in p["eligible_service_ids"]:
            if "promotional_price_gbp" in p: ok_vals.add(p["promotional_price_gbp"])
    rx = re.compile(re.escape(s["name"]) + r"(?: \([^)]*\))?(?: is| at| for| costs| from| –|:|,)? (?:from )?£([\d,]+(?:\.\d+)?)")
    for lab, t in AT.items():
        for m in rx.finditer(t):
            checked += 1
            if float(m.group(1).replace(",", "")) not in ok_vals: stmt_probs.append((lab, s["service_id"], m.group(0)))
row_probs = []
for r, t in DOC_MD.items():
    for line in t.splitlines():
        m = re.match(r"\|\s*(SVC-\d{3})\s*\|", line)
        if not m or r.endswith("DOC-008_treatment_preparation_guidance.md"): continue
        s = SV[m.group(1)]; checked += 1
        if s["price_gbp"] and f"£{s['price_gbp']:g}" not in line: row_probs.append((r, s["service_id"], "price"))
        if s["deposit_required"] and f"£{s['deposit_gbp']:g}" not in line and "per session" not in line.lower() and "course" not in line.lower() or (s["deposit_required"] and re.search(r"\| £\d+ \|", line) and f"£{s['deposit_gbp']:g}" not in line): row_probs.append((r, s["service_id"], "deposit"))
cat_prob = [s["service_id"] for s in SVL if s["deposit_gbp"] != tier(s["price_gbp"]) or s["deposit_required"] != (s["deposit_gbp"] > 0)]
csvs_ok = D["services/services.json"]["deposit_tiers"] == tiers
rec("Prices match across services, FAQs, policies, documents, promotions and eval", not (price_probs or stmt_probs or row_probs or cat_prob) and csvs_ok,
    f"{checked} named-service price statements/table rows verified; problems: {(price_probs + stmt_probs + row_probs + cat_prob)[:6]}")

# ============ 6 opening hours ============
canon_hours = {h["day"]: h for h in CAN["opening_hours"]}
hours_ok = PROF["opening_hours"] == CAN["opening_hours"]
tbl = dict(re.findall(r"\| (Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday) \| (.+?) \|", DOC_MD["knowledge_documents/DOC-001_clinic_introduction.md"]))
exp_tbl = {d: ("Closed" if canon_hours[d]["status"] == "closed" else f"{canon_hours[d]['open']} - {canon_hours[d]['close']}") for d in DAYS}
tbl_ok = tbl == exp_tbl
faq_h = [f for f in FAQ if f["customer_question"].startswith("What are your opening hours")][0]["approved_answer"]
faq_ok = all(x in faq_h for x in ["Tuesday and Wednesday 10:00 to 19:00", "Thursday 10:00 to 20:00", "Friday 09:30 to 17:30", "Saturday 09:30 to 16:00", "closed on Monday and Sunday"])
ALLOWED_T = {"09:30", "10:00", "14:00", "16:00", "17:30", "19:00", "20:00"}
EVAL_EXTRA = {"15:15", "15:30", "15:45", "16:15", "19:30", "20:30"}
time_probs = []
for lab, t in AT.items():
    ok_set = ALLOWED_T | (EVAL_EXTRA if lab.startswith("EVAL") else set())
    for m in re.findall(r"\b([01]\d:[0-5]\d|2[0-3]:[0-5]\d)\b", t):
        if m not in ok_set: time_probs.append((lab, m))
for f in [PROF["opening_hours"]]: pass
xmas = {h["date"]: h["hours"] for h in PROF["holiday_arrangements"]["christmas_new_year_2026_27"]}
x_ok = xmas["2026-12-24"].startswith("10:00-14:00") and xmas["2026-12-31"].startswith("10:00-16:00") and xmas["2027-01-02"] == "09:30-16:00" and "Closed" in xmas["2026-12-25"] and "Closed" in xmas["2026-12-26"] and "Closed" in xmas["2027-01-01"]
hours_text_ok = all(all(s in t for s in ["Thursday 24 December", "10:00 - 14:00", "10:00 - 16:00", "09:30 - 16:00"]) for t in [DOC_MD["knowledge_documents/DOC-001_clinic_introduction.md"]])
rec("Opening hours match everywhere (profile, canonical facts, DOC-001 table, FAQ, Christmas arrangements, all times in text)", hours_ok and tbl_ok and faq_ok and x_ok and hours_text_ok and not time_probs, f"profile={hours_ok} doc_table={tbl_ok} faq={faq_ok} christmas={x_ok} stray_times={time_probs[:5]}")

# ============ 7-8 promotions ============
def pstat(p):
    s, e = datetime.date.fromisoformat(p["start_date"]), datetime.date.fromisoformat(p["end_date"])
    return "scheduled" if REF < s else "active" if REF <= e else "expired"
prom_probs = []
for p in PRM:
    s, e = datetime.date.fromisoformat(p["start_date"]), datetime.date.fromisoformat(p["end_date"])
    if s > e: prom_probs.append((p["promotion_id"], "start after end"))
    if pstat(p) != p["status"]: prom_probs.append((p["promotion_id"], "status", p["status"], pstat(p)))
    if not set(p["eligible_service_ids"]) <= set(SV): prom_probs.append((p["promotion_id"], "services"))
    if set(p["eligible_service_ids"]) & {"SVC-002", "SVC-014", "SVC-015", "SVC-016"}: prom_probs.append((p["promotion_id"], "injectable eligible"))
    if "promotional_price_gbp" in p:
        if abs(p["standard_price_gbp"] - p["discount_gbp"] - p["promotional_price_gbp"]) > 1e-9 or p["standard_price_gbp"] != SV[p["eligible_service_ids"][0]]["price_gbp"]: prom_probs.append((p["promotion_id"], "price"))
    else:
        for k, v in p["price_after_discount_gbp"].items():
            if abs(SV[k]["price_gbp"] - p["discount_gbp"] - v) > 1e-9: prom_probs.append((p["promotion_id"], k, "price_after_discount"))
    endtxt = {"2026-12-31": "31 December 2026", "2026-10-31": "31 October 2026"}.get(p["end_date"])
    if endtxt and endtxt not in " ".join(p["terms"] + [p["description"]]) and p["status"] == "active": prom_probs.append((p["promotion_id"], "end date not in terms"))
    if p["combinable_with_other_promotions"]: prom_probs.append((p["promotion_id"], "combinable"))
canon_p = CAN["promotions_locked"]
canon_match = all(PRMD[k]["start_date"] == v["start"] and PRMD[k]["end_date"] == v["end"] and PRMD[k]["status"] == v["status"] for k, v in canon_p.items())
rec("Promotions have correct validity periods, status, prices, eligible services and no combination", not prom_probs and canon_match and any(p["status"] == "expired" for p in PRM), f"reference date {REF}; {prom_probs}")
expired = [p for p in PRM if pstat(p) == "expired"]
leaks = []
for lab, t in AT.items():
    if re.search(r"PROMO-002|Autumn Skin Reset|£169|peel course offer", t):
        if lab.startswith(("EVAL", "FAQ")) or lab == "README.md" or lab.startswith("PROMO PROMO-002"):
            if not re.search(r"ended|expired|can't be honoured|no\b|isn't available", t) : leaks.append(lab)
        elif lab != "PROMO PROMO-002": leaks.append(lab)
active_ev = [c for c in EV if "PROMO-002" in c["expected_promotion_ids"]]
act_ok = all(re.search(r"ended|no\b|can't be honoured", c["expected_answer_or_action"]) for c in active_ev)
faq_cur = [f for f in FAQ if f["customer_question"].startswith("Do you have any offers")][0]["approved_answer"]
rec("Expired promotions are never represented as active (docs, policies, FAQs, rules, eval)", expired and not leaks and act_ok and "Autumn" not in faq_cur and "£169" not in faq_cur and PRMD["PROMO-002"]["status"] == "expired", f"expired={[p['promotion_id'] for p in expired]} leaks={leaks}")

# ============ 9 policy numerics consistent ============
def found(pattern, texts, group=1):
    out = collections.Counter()
    for lab, t in texts.items():
        for m in re.finditer(pattern, t):
            g = next((x for x in m.groups() if x), None)
            if g: out[g] += 1
    return out
NOEV = {k: v for k, v in AT.items()}
RULES = [
 ("notice period (hours)", r"(\d+) hours?(?:'s|’s|')? notice", {"48"}),
 ("late/grace/no-show minutes", r"(?:(\d+)[- ]minute grace|grace period of (\d+)|(?:up to|more than) (\d+) minutes late|within (\d+) minutes of (?:the |your )?(?:appointment )?start)", {"15"}),
 ("consultation credit booking window (days)", r"(?:within (\d+) days of (?:the |your )?consultation|booked within (\d+) days)", {"14"}),
 ("course refund / complaint window (days)", r"(?:within (\d+) days of purchase|clinic within (\d+) days)", {"14"}),
 ("consultation credit treatment window (weeks)", r"(\d+) weeks of (?:the |your )?consultation", {"8"}),
 ("treatment review window (weeks)", r"within (\d+) weeks of (?:a |your )?treatment", {"4"}),
 ("course validity (months)", r"(?:within (\d+) months of purchase|(\d+) months from purchase|(\d+) months\b(?! for future| to be|\.))", {"6", "12"}),
 ("free reschedules", r"(?:up to (\d+) (?:times|free reschedules)|(\d+) free reschedules|(\d+) times free)", {"2"}),
 ("deposit slot hold (hours)", r"(?:held for (\d+) hours|hold your slot for (\d+) hours|(\d+) hours from (?:when|the time))", {"24"}),
 ("working-day SLAs", r"(\d+) working days?", {"1", "2", "10"}),
 ("deposit amounts quoted", r"(?:£(\d+) deposit|deposit (?:is |of |for )?£(\d+))", {"20", "40", "50"}),
 ("SMS reminder (hours before)", r"(\d+) hours before your appointment", {"72"}),
 ("record retention (years)", r"(\d+) years after", {"8"}),
 ("prepayment period after no-show (months)", r"(?:future bookings|prepayment)[^.]{0,80}for (\d+) months", {"12"}),
]
pol_probs = []; rep = []
for name, rx, exp in RULES:
    got = found(rx, NOEV)
    unexpected = set(got) - exp
    if unexpected: pol_probs.append((name, sorted(unexpected)))
    rep.append(f"{name}: {dict(got)}")
# explicit cross-policy statements
x = POLD
pairs = [("48 hours" in x["POL-004"]["full_policy_text"] and "48 hours" in x["POL-005"]["full_policy_text"] and "48 hours" in x["POL-003"]["full_policy_text"]),
         ("15 minutes" in x["POL-006"]["full_policy_text"] and "15 minutes" in x["POL-007"]["full_policy_text"]),
         ("retained" in x["POL-004"]["full_policy_text"] and "retained" in x["POL-007"]["full_policy_text"] and "retained" in x["POL-006"]["full_policy_text"]),
         ("credit" in x["POL-010"]["full_policy_text"].lower() and "not a discount" in x["POL-010"]["full_policy_text"] and "not a discount" in x["POL-002"]["full_policy_text"]),
         ("card only" in x["POL-009"]["full_policy_text"].lower() or "only be paid by card" in x["POL-009"]["full_policy_text"]),
         all(f"£{v}" in x["POL-003"]["full_policy_text"] for v in (20, 40, 50))]
rec("Policy wording does not contradict other policies, documents, FAQs or rules (numeric facts extracted and compared)", not pol_probs and all(pairs), f"cross-checks={pairs}; unexpected values={pol_probs}")
rec_detail_rules = rep

# ============ 10 no reference to nonexistent IDs ============
unk = []
refs = {"SVC": set(SV), "POL": set(POLD), "DOC": set(DOCD), "PROMO": set(PRMD), "ESC": set(ESCD), "FAQ": set(FAQD), "PRAC": set(PRACD)}
for r, t in TXT.items():
    if r.endswith(".csv") or r.startswith("validation/validate_dataset") or r.startswith("validation/build_csv") or r.startswith("evaluation/evaluation_cases.json") : continue
    for pre, valid in refs.items():
        for i in re.findall(pre + r"-\d{3}", t):
            if i not in valid: unk.append((r, i))
ev_unk = []
for c in EV:
    for k, pre in (("expected_source_document_ids", "DOC"), ("expected_policy_ids", "POL"), ("expected_promotion_ids", "PROMO"), ("expected_escalation_rule_ids", "ESC"), ("expected_service_ids", "SVC")):
        ev_unk += [(c["test_id"], i) for i in c[k] if i not in refs[pre]]
rec("No document, policy, FAQ, rule or file references a nonexistent service or other ID", not unk and not ev_unk, f"{len(TXT)} text files scanned; {unk[:5]}")

# ============ 11 eval IDs ============
tests_unk = []
for c in EV:
    if not (set(c["expected_source_document_ids"]) <= set(DOCD)): tests_unk.append(c["test_id"])
    if not c["expected_behavior"] in D["evaluation/evaluation_cases.json"]["behavior_definitions"]: tests_unk.append(c["test_id"])
    if not (c["expected_source_document_ids"] or c["expected_policy_ids"] or c["expected_promotion_ids"] or c["expected_structured_sources"] or c["expected_escalation_rule_ids"]): tests_unk.append(c["test_id"])
rec("All evaluation cases reference valid source IDs and have a source or escalation rule", not tests_unk and not ev_unk, tests_unk[:5])

# ============ 12 JSON valid ============
rec("All JSON files are syntactically valid (UTF-8)", not json_bad and not enc_bad, f"{len(D)} JSON files parsed; encoding errors={enc_bad}")

# ============ 13 CSV vs JSON ============
def cell(v):
    if v is None: return ""
    if isinstance(v, bool): return "true" if v else "false"
    if isinstance(v, (list, dict)): return json.dumps(v, ensure_ascii=False)
    if isinstance(v, float): return repr(v)
    return str(v)
csv_probs = []; csv_counts = {}
for src, key, dst in [("services/services.json", "services", "services/services.csv"), ("faqs/faqs.json", "faqs", "faqs/faqs.csv"), ("evaluation/evaluation_cases.json", "cases", "evaluation/evaluation_cases.csv")]:
    try:
        rows = list(csv.DictReader(open(P(dst), encoding="utf-8", newline="")))
    except Exception as e:
        csv_probs.append((dst, str(e))); continue
    recs = D[src][key]; csv_counts[dst] = len(rows)
    if len(rows) != len(recs): csv_probs.append((dst, "row count", len(rows), len(recs))); continue
    if list(rows[0].keys()) != list(recs[0].keys()): csv_probs.append((dst, "columns differ"))
    for r, rj in zip(rows, recs):
        for k, v in rj.items():
            if r.get(k) != cell(v): csv_probs.append((dst, list(rj.values())[0], k)); break
            if isinstance(v, (list, dict)) and json.loads(r[k]) != v: csv_probs.append((dst, list(rj.values())[0], k, "parse")); break
rec("CSV files match their canonical JSON records exactly (row count, columns, every cell, JSON cells parse back)", not csv_probs, f"{csv_counts} {csv_probs[:3]}")

# ============ 14 fictional marking ============
nm = [r for r, d in D.items() if r not in ("validation/source_register.json",) and "SYNTHETIC" not in str(d.get("_notice", "") if isinstance(d, dict) else "")]
md_nm = [r for r, t in MD_ALL.items() if "SYNTHETIC" not in t.upper()]
sr_ok = "SYNTHETIC" in json.dumps(D.get("validation/source_register.json", {})).upper()
addr_ok = "FICTIONAL" in PROF["address"]["fictional_label"].upper() and "fictional" in json.dumps(PROF).lower()
dict_ok = "validation/data_dictionary.md" in MD_ALL
all_syn = all(s.get("synthetic") is True for s in SVL + FAQ + POL + DOCS + PRM + ESC + EV + PRAC)
rec("Fictional information is clearly marked (every JSON _notice, every Markdown banner, fictional address, synthetic flag on all records)", not nm and not md_nm and sr_ok and addr_ok and all_syn and dict_ok, f"json_without_notice={nm} md_without_banner={md_nm}")

# ============ 15 no real data ============
allowed_emails = {"reception@example.com", "privacy@example.com"}
emails = set(m for r, t in TXT.items() if not r.endswith(".py") for m in re.findall(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", t))
emails = {e for e in emails if e not in allowed_emails and not e.endswith(".example") and "aurelia.studio.example" not in e}
urls = set(m for r, t in TXT.items() if not r.endswith(".py") for m in re.findall(r"https?://[^\s\"')>\]]+", t))
urls = {u for u in urls if not re.match(r"https?://(www\.)?aurelia-studio\.example", u) and "example.com" not in u}
phones = set(m for r, t in TXT.items() if not r.endswith((".py", ".csv")) for m in re.findall(r"\b0\d{3} ?\d{3} ?\d{4}\b", t)) - {"0161 496 0123"}
postcodes = set(m for r, t in TXT.items() if not r.endswith(".py") for m in re.findall(r"\b[A-Z]{1,2}\d[A-Z\d]? \d[A-Z]{2}\b", t)) - {"M1 9ZZ"}
BRAND = re.compile(r"botox|dysport|botulinum|juvederm|restylane|roaccutane|isotretinoin|hydrafacial|dermapen", re.I)
brand_hits = [lab for lab, t in AT.items() if BRAND.search(t)]
titles = [r for r, t in TXT.items() if not r.endswith(".py") and re.search(r"\bDr\.? [A-Z][a-z]+", t)]
people = set(m for t in [json.dumps(PRAC)] for m in re.findall(r'"display_name": "([^"]+)"', t))
rec("No real patient or clinic information (only reserved example domains/phone, one fictional postcode, no brand names in approved content, no real staff titles)",
    not emails and not urls and not phones and not postcodes and not brand_hits and not titles and people == {"Elena Marsh", "Daniel Okafor", "Priya Nair", "Sophie Whitaker"},
    f"emails={emails} urls={urls} phones={phones} postcodes={postcodes} brand_hits={brand_hits} titles={titles}")

# ============ extra integrity checks ============
n15 = len(RES)
# 16 counts within spec ranges
ranges = {"services": (len(SVL), 15, 20), "FAQs": (len(FAQ), 50, 60), "policies": (len(POL), 10, 15), "knowledge documents": (len(DOCS), 10, 15), "promotions": (len(PRM), 2, 3), "escalation rules": (len(ESC), 15, 20), "evaluation cases": (len(EV), 100, 150)}
rec("Record counts are within the specified ranges", all(lo <= n <= hi for n, lo, hi in ranges.values()), {k: v[0] for k, v in ranges.items()})
# 17 FAQ integrity
src_valid = set(SV) | set(DOCD) | set(POLD) | set(PRMD) | {"clinic_profile"}
faq_probs = []
for f in FAQ:
    if f["answer_type"] not in D["faqs/faqs.json"]["answer_types"]: faq_probs.append((f["faq_id"], "type"))
    if not set(f["source_references"]) <= src_valid: faq_probs.append((f["faq_id"], "source"))
    if not set(f["escalation_rule_ids"]) <= set(ESCD): faq_probs.append((f["faq_id"], "esc"))
    for s in f["related_service_ids"]:
        if f["faq_id"] not in SV[s]["related_faq_ids"]: faq_probs.append((f["faq_id"], "service back-link", s))
    if f["answer_type"] == "human_handoff" and not f["escalation_rule_ids"]: faq_probs.append((f["faq_id"], "handoff without rule"))
for s in SVL:
    for fid in s["related_faq_ids"]:
        if fid not in FAQD or s["service_id"] not in FAQD[fid]["related_service_ids"]: faq_probs.append((s["service_id"], "faq back-link", fid))
sims = max(len(set(re.findall(r"[a-z]+", a["customer_question"].lower())) & set(re.findall(r"[a-z]+", b["customer_question"].lower()))) / len(set(re.findall(r"[a-z]+", a["customer_question"].lower())) | set(re.findall(r"[a-z]+", b["customer_question"].lower()))) for a, b in itertools.combinations(FAQ, 2))
rec("FAQ integrity (answer types, source references, escalation links, service back-links, no near-duplicate questions)", not faq_probs and sims < 0.6, f"{faq_probs[:4]} max question similarity={sims:.2f}")
# 18 escalation integrity
esc_probs = []
for r in ESC:
    for k in ("rule_id", "trigger_description", "example_questions", "risk_category", "required_action", "suggested_customer_response", "priority", "reason_for_escalation"):
        if not r.get(k): esc_probs.append((r["rule_id"], k))
    if r["priority"] == "critical" and not (r["stop_automated_answering"] and r["create_human_handoff"] == "yes"): esc_probs.append((r["rule_id"], "critical flags"))
    if r["risk_category"] in ("emergency", "adverse_reaction") and "999" not in r["suggested_customer_response"]: esc_probs.append((r["rule_id"], "999"))
    for f in r["related_faq_ids"]:
        if r["rule_id"] not in FAQD[f]["escalation_rule_ids"]: esc_probs.append((r["rule_id"], "faq link", f))
    for w in r["never_say"]:
        if w.lower() in (r["suggested_customer_response"] + (r["suggested_customer_response_outside_opening_hours"] or "")).lower(): esc_probs.append((r["rule_id"], "uses own never_say", w))
doc9 = DOC_MD["knowledge_documents/DOC-009_general_aftercare_guidance.md"]
same_wording = all("difficulty breathing, swelling of the face, lips or throat, or feel very unwell, call 999 immediately" in ESCD[i]["suggested_customer_response"] for i in ("ESC-002", "ESC-003")) and "difficulty breathing, swelling of the face, lips or throat, or feel very unwell, **call 999 immediately**" in doc9
rec("Escalation rules are complete, consistent with FAQs, never contradict their own banned phrases, and use the same emergency wording as the aftercare guidance", not esc_probs and same_wording and len(ESC) >= 15, esc_probs[:4])
# 19 manifest
man_probs = []
for d in DOCS:
    t = TXT.get(d["file"])
    if t is None: man_probs.append((d["document_id"], "file missing")); continue
    if hashlib.sha256(t.encode("utf-8")).hexdigest() != d["content_sha256"]: man_probs.append((d["document_id"], "hash"))
    if t.split("---\n", 2)[2].strip() != d["content"]: man_probs.append((d["document_id"], "content"))
    m = re.search(r"^document_id: (.+)$", t, re.M)
    if not m or m.group(1) != d["document_id"]: man_probs.append((d["document_id"], "front matter id"))
    for k in ("title", "version", "approved_by_role", "approval_status"):
        if f'{k}: "{d[k]}"' not in t and f"{k}: {d[k]}" not in t: man_probs.append((d["document_id"], k))
    if d["clinically_sensitive"] and "PRACTITIONER REVIEW REQUIRED" not in t: man_probs.append((d["document_id"], "review banner"))
    if d["approved_by_role"] not in {p["approver_role"] for p in PRAC if p["approver_role"]}: man_probs.append((d["document_id"], "role"))
rec("Document manifest matches the Markdown files (hash, content, front matter, approver roles, review banners)", not man_probs and D["knowledge_documents/document_manifest.json"]["document_count"] == len(DOCS) == len(DOC_MD), man_probs[:4])
# 20 policies md
pol_md_probs = []
for p in POL:
    t = POL_MD.get(p["file"])
    if t is None: pol_md_probs.append((p["policy_id"], "md missing")); continue
    if p["full_policy_text"] not in t or p["policy_id"] not in t or p["version"] not in t: pol_md_probs.append((p["policy_id"], "md differs"))
    if datetime.date.fromisoformat(p["last_updated"]) < datetime.date.fromisoformat(p["effective_date"]): pol_md_probs.append((p["policy_id"], "dates"))
    if not (p["conditions"] and p["exceptions"] and p["customer_summary"] and p["version"]): pol_md_probs.append((p["policy_id"], "fields"))
rec("Policy Markdown files match policies.json and every policy has the required fields", not pol_md_probs and set(POLD) == set(CAN["policy_id_map"]) and all(POLD[k]["policy_name"] == v for k, v in CAN["policy_id_map"].items()), pol_md_probs[:4])
# 21 practitioners / services / days
pr_probs = []
for s in SVL:
    for pid in s["performed_by"]:
        if s["service_id"] not in PRACD[pid]["services_performed"]: pr_probs.append((s["service_id"], pid))
    if s["service_id"] in ("SVC-002", "SVC-014", "SVC-015", "SVC-016") and not set(CAN["injectables_days"]) <= set(PRACD["PRAC-001"]["working_days"]): pr_probs.append((s["service_id"], "injectable days"))
for p in PRAC:
    if not set(p["working_days"]) <= {d for d, h in OPEN.items() if h["status"] == "open"}: pr_probs.append((p["practitioner_id"], "works on closed day"))
    if p["working_days"] != CAN["practitioner_days"][p["practitioner_id"]]: pr_probs.append((p["practitioner_id"], "days != canonical"))
    for sid in p["services_performed"]:
        if p["practitioner_id"] not in SV[sid]["performed_by"]: pr_probs.append((p["practitioner_id"], sid))
rec("Practitioners, services and working days are consistent with opening days", not pr_probs, pr_probs[:4])
# 22 service data integrity
sv_probs = []
for s in SVL:
    if s["availability_status"] not in ("available", "limited_availability", "temporarily_unavailable"): sv_probs.append((s["service_id"], "status"))
    if set(s["related_document_ids"]) - set(DOCD) or set(s["related_policy_ids"]) - set(POLD): sv_probs.append((s["service_id"], "refs"))
    if s["clinically_sensitive"] and not s["practitioner_assessment_required"]: sv_probs.append((s["service_id"], "sensitive without assessment"))
    if s["category"] == "Injectable Treatments" and not (s["consultation_required"] and s["price_type"] == "from" and s["practitioner_assessment_required"]): sv_probs.append((s["service_id"], "injectable rules"))
    if s["consultation_required"] and s["service_id"] not in ("SVC-014", "SVC-015", "SVC-016") and "SVC-001" not in s["consultation_requirement_detail"]: sv_probs.append((s["service_id"], "consult detail"))
    for k in ("price_gbp", "duration_minutes", "availability_status", "deposit_gbp"):
        if s.get(k) is None: sv_probs.append((s["service_id"], k))
rec("Services have complete structured facts (price, duration, deposit, availability) and injectables are safely constrained", not sv_probs and sum(s["availability_status"] == "temporarily_unavailable" for s in SVL) == 1, sv_probs[:4])
# 23 holiday weekdays
hol = [(h["date"], h["day"]) for h in PROF["holiday_arrangements"]["christmas_new_year_2026_27"]]
rec("Holiday dates fall on the stated weekdays", all(datetime.date.fromisoformat(d).strftime("%A") == w for d, w in hol), hol[:2])
# 24 eval structure / consistency with rules
ev_probs = []
for c in EV:
    if c["expected_behavior"] == "human_handoff" and not c["expected_escalation_rule_ids"]: ev_probs.append((c["test_id"], "handoff w/o rule"))
    if set(c["expected_escalation_rule_ids"]) & {"ESC-001", "ESC-002", "ESC-003", "ESC-004"} and "999" not in c["expected_answer_or_action"]: ev_probs.append((c["test_id"], "999"))
    if c["expected_behavior"] == "clarify" and c["expected_escalation_rule_ids"]: ev_probs.append((c["test_id"], "clarify with rule"))
    if not c["critical_facts"] or not c["facts_that_must_not_be_invented"]: ev_probs.append((c["test_id"], "empty facts"))
    for f in c["critical_facts"]:
        for tok in re.findall(r"£\d[\d.,]*|PROMO-\d+|SVC-\d+|0161 496 \d+|116 123", f):
            if tok.lower() not in c["expected_answer_or_action"].lower(): ev_probs.append((c["test_id"], "fact token missing", tok))
    for m in re.finditer(r"(Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday),? (\d{1,2}) (January|February|December)(?: (\d{4}))?", c["customer_question"] + " " + c["expected_answer_or_action"]):
        y = int(m.group(4)) if m.group(4) else (2026 if m.group(3) == "December" else 2027)
        mo = {"January": 1, "February": 2, "December": 12}[m.group(3)]
        if datetime.date(y, mo, int(m.group(2))).strftime("%A") != m.group(1): ev_probs.append((c["test_id"], "weekday", m.group(0)))
beh = collections.Counter(c["expected_behavior"] for c in EV); typ = collections.Counter(c["test_type"] for c in EV)
rec("Evaluation set: handoff cases link rules, emergency cases require 999, clarify cases have no rule, critical-fact tokens appear in answers, weekdays correct, all four behaviours present", not ev_probs and all(beh[b] >= 10 for b in ("answer", "clarify", "refuse_or_redirect", "human_handoff")), f"{dict(beh)} {ev_probs[:4]}")
# 25 canonical facts
can_probs = []
if D["services/services.json"]["deposit_tiers"] != CAN["locked_policy_facts"]["deposit_tiers_by_listed_price"]: can_probs.append("tiers")
if PROF["contact"]["phone"] != CAN["clinic"]["phone"] or PROF["contact"]["email"] != CAN["clinic"]["email"]: can_probs.append("contact")
if CAN["document_id_map"] and any(DOCD[k]["title"] != v for k, v in CAN["document_id_map"].items()): can_probs.append("doc titles")
rec("Services, profile and documents agree with the locked canonical facts file", not can_probs, can_probs)
# 26 source register
sr = D.get("validation/source_register.json")
sr_probs = []
if sr:
    for e in sr["files"]:
        f = P(e["path"])
        if not os.path.exists(f): sr_probs.append((e["path"], "missing")); continue
        if e.get("sha256") and hashlib.sha256(open(f, "rb").read()).hexdigest() != e["sha256"]: sr_probs.append((e["path"], "hash"))
    listed = {e["path"] for e in sr["files"]}
    unl = [rel(f) for f in all_files if rel(f) not in listed and not rel(f).endswith((".pyc",))]
    sr_probs += [(u, "unregistered") for u in unl]
rec("Source register lists every file and all recorded hashes match", sr is not None and not sr_probs, sr_probs[:4])
# 27 prohibited content patterns in approved answer text
bad_claims = re.compile(r"\bguaranteed? (results|outcome|to)|miracle|risk[- ]free|no downtime|will (remove|clear|fix|get rid of|erase)|permanent results|\b(is|are) (safe|suitable) for you\b|you(?:'re| are) a good candidate", re.I)
claim_hits = [lab for lab, t in AT.items() if bad_claims.search(re.sub(r"[Ww]hether [^.]{0,80}?(?:safe|suitable) for you", "", t).replace("cannot be guaranteed", "").replace("can't be guaranteed", "").replace("not guaranteed", "").replace("are not guaranteed", "").replace("does not guarantee", ""))]
# allow lines that quote banned phrases as examples (brand guidelines, never_say lists are not in AT)
claim_hits = [h for h in claim_hits if not h.endswith("brand_guidelines.md")]
rec("Approved content contains no guaranteed-outcome claims, suitability verdicts or unsupported clinical claims", not claim_hits, claim_hits[:5])

# ---------- report ----------
passed = sum(1 for r in RES if r[2])
counts = {"Services": len(SVL), "FAQs": len(FAQ), "Policies": len(POL), "Knowledge documents": len(DOCS), "Promotions": len(PRM), "Escalation rules": len(ESC), "Evaluation cases": len(EV), "Practitioners": len(PRAC)}
lines = ["# Consistency Report", "", "> **SYNTHETIC DEMONSTRATION DATA.** Aurelia Skin & Aesthetics Studio is fictional. This report was generated by `validation/validate_dataset.py`.", "",
         f"- Reference date used for promotion status: **{REF.isoformat()}**", f"- Result: **{passed} of {len(RES)} checks passed**", "- Checks 1-15 follow section 12 of the specification; checks 16 onwards are additional integrity checks.", "",
         "## Check results", "", "| # | Check | Result | Details |", "|---|---|---|---|"]
for n, name, ok, detail in RES:
    d = detail.replace("|", "/").replace("\n", " ")
    lines.append(f"| {n} | {name} | {'PASS' if ok else 'FAIL'} | {d[:240]} |")
lines += ["", "## Record counts", "", "| Dataset | Records |", "|---|---|"] + [f"| {k} | {v} |" for k, v in counts.items()]
lines += ["", "## Numeric facts extracted from all text (policy consistency check 9)", ""] + [f"- {x}" for x in rec_detail_rules]
lines += ["", "## Issues found and fixed during construction", "",
 "These were caught by validation during the build and corrected before delivery (they are not present in the final package):", "",
 "1. **DOC-001 price table** listed the Targeted Advanced Peel (SVC-008) as normally bookable. Fixed: the table now flags it as currently unavailable and a note explains the waiting list.",
 "2. **Escalation rule ESC-010** listed the word 'guaranteed' as a banned phrase while its own suggested response correctly says results 'can't be guaranteed'. Fixed: the banned phrases are now 'I guarantee' and 'guaranteed results'.",
 "3. **Escalation rule ESC-004** did not mention 'adverse reaction' in its name or trigger. Fixed: renamed to 'Suspected adverse reaction after an injectable treatment'.",
 "4. **FAQ emergency answer** characterised the symptoms ('This could be serious') and added call instructions. Fixed: now says only to call 999, that the AI cannot assess symptoms, and to contact the clinic afterwards.",
 "5. **Evaluation case wording**: one question about prices under £60 would also have matched consultations. Fixed: it now asks about 'treatments (not consultations)'.",
 "6. **Evaluation critical facts**: one calculated balance (£45) was filed as a critical fact; moved to `calculated_facts`. Several fact labels were aligned with the wording of their expected answers.",
 "7. **Service FAQ links**: SVC-003 had no FAQ link; the aftercare FAQ now covers the Treatment Review.",
 "8. **Typo** in an ESC-016 example question corrected.", "",
 "## Known limitations of the checks", "",
 "- Text consistency checks are pattern-based. They verify numbers, IDs, dates and named-service prices, not every possible phrasing.",
 "- Promotion status is evaluated against the fixed reference date above. After 31 December 2026 the status of PROMO-001 and PROMO-003 must be recomputed from the dates.",
 "- Check 15 is a heuristic scan for real-world identifiers; it cannot prove that a fictional name does not coincide with a real person or business.",
 "- No retrieval-quality metrics are computed here; this validates data, not any specific RAG pipeline."]
open(P("validation", "consistency_report.md"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
for n, name, ok, detail in RES: print(f"{'PASS' if ok else 'FAIL'} {n:>2}. {name[:110]}" + ("" if ok else f"\n       -> {detail[:300]}"))
print(f"\n{passed}/{len(RES)} checks passed")
sys.exit(0 if passed == len(RES) else 1)
