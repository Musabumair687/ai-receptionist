# Aurelia Skin & Aesthetics Studio: Synthetic Demo Dataset

> **SYNTHETIC DEMONSTRATION DATA. Aurelia Skin & Aesthetics Studio is entirely fictional. Not real medical guidance, a real clinic, or real practitioners.**
> Every name, address, phone number, price, policy and document in this package is invented for development, RAG ingestion and demonstrations. Nothing here is real clinical guidance, and nothing should be used for real treatment decisions.

## What this is

A complete, internally consistent knowledge package for a fictional independent aesthetic clinic in Manchester, England (British English, GBP, Europe/London), built to onboard and test an AI receptionist. Reference date for promotion status: **2026-12-09**.

| Dataset | Records |
|---|---|
| Services | 18 |
| FAQs | 60 |
| Policies (JSON + Markdown) | 12 |
| Knowledge documents (Markdown + manifest) | 12 |
| Promotions (1 expired) | 3 |
| Escalation rules | 18 |
| Evaluation cases | 131 |
| Practitioners (fictional) | 4 |

## Folder structure

```text
aurelia_demo_dataset/
├── README.md
├── clinic/
│   ├── clinic_profile.json
│   ├── practitioners.json
│   └── brand_guidelines.md
├── services/
│   ├── services.json
│   └── services.csv
├── faqs/
│   ├── faqs.json
│   └── faqs.csv
├── policies/
│   ├── policies.json
│   └── POL-001 ... POL-012 (12 Markdown files)
├── knowledge_documents/
│   ├── DOC-001 ... DOC-012 (12 Markdown files)
│   └── document_manifest.json
├── promotions/
│   └── promotions.json
├── escalation/
│   └── escalation_rules.json
├── evaluation/
│   ├── evaluation_cases.json
│   └── evaluation_cases.csv
└── validation/
    ├── data_dictionary.md
    ├── consistency_report.md
    ├── source_register.json
    ├── canonical_facts.json
    ├── build_csv.py
    └── validate_dataset.py
```

**JSON files are canonical.** CSVs are generated from them (`python3 validation/build_csv.py`). Markdown files are realistic source documents for ingestion tests.

## Quick start

```bash
python3 validation/build_csv.py          # regenerate CSVs from JSON (optional)
python3 validation/validate_dataset.py   # run all consistency checks, rewrites validation/consistency_report.md
```

Requires Python 3.9+ and only the standard library.

## Importing into FastAPI + PostgreSQL + Chroma + BM25

### Design in one paragraph

Use **PostgreSQL for exact facts** (prices, durations, deposits, hours, availability, promotions, escalation rules), and **Chroma + BM25 for language retrieval** (documents, policies, FAQs). Run the **escalation check first**, then retrieve, then answer from retrieved text and structured facts. Never let the model take prices, hours, promotion status or availability from retrieved prose alone.

### 1. PostgreSQL

Load each canonical JSON file into a table with a key column and a JSONB `data` column, then add generated columns for the fields you filter on.

```python
import json, psycopg   # pip install "psycopg[binary]"
from pathlib import Path
ROOT = Path("aurelia_demo_dataset")
TABLES = {  # table: (file, array key, primary key)
  "services": ("services/services.json", "services", "service_id"),
  "faqs": ("faqs/faqs.json", "faqs", "faq_id"),
  "policies": ("policies/policies.json", "policies", "policy_id"),
  "documents": ("knowledge_documents/document_manifest.json", "documents", "document_id"),
  "promotions": ("promotions/promotions.json", "promotions", "promotion_id"),
  "escalation_rules": ("escalation/escalation_rules.json", "rules", "rule_id"),
  "practitioners": ("clinic/practitioners.json", "practitioners", "practitioner_id"),
  "eval_cases": ("evaluation/evaluation_cases.json", "cases", "test_id"),
}
with psycopg.connect(DSN) as conn:
    for table, (path, key, pk) in TABLES.items():
        conn.execute(f"CREATE TABLE IF NOT EXISTS {table} ({pk} TEXT PRIMARY KEY, data JSONB NOT NULL)")
        for rec in json.loads((ROOT / path).read_text(encoding="utf-8"))[key]:
            conn.execute(f"INSERT INTO {table} ({pk}, data) VALUES (%s, %s::jsonb) "
                         f"ON CONFLICT ({pk}) DO UPDATE SET data = EXCLUDED.data", (rec[pk], json.dumps(rec)))
    conn.execute("ALTER TABLE services ADD COLUMN IF NOT EXISTS price_gbp NUMERIC GENERATED ALWAYS AS ((data->>'price_gbp')::numeric) STORED")
    conn.execute("ALTER TABLE services ADD COLUMN IF NOT EXISTS availability_status TEXT GENERATED ALWAYS AS (data->>'availability_status') STORED")
```

Store the clinic profile (hours, address, holidays) as one JSONB row, for example in a `clinic_profile` table. **Compute promotion status from `start_date` and `end_date` at query time** (using Europe/London). Do not trust the stored `status` field after the reference date.

### 2. Chunking for Chroma and BM25

| Source | Chunk | Metadata to keep |
|---|---|---|
| Knowledge documents | One chunk per `## ` section (split `content` on `\n(?=## )`), with the title prepended | `source_type=document`, `source_id`, `version`, `clinically_sensitive`, `tags`, `related_service_ids` |
| FAQs | One chunk per FAQ (`Q: ... A: ...`) | `source_type=faq`, `source_id`, `answer_type`, `escalation_rule_ids` |
| Policies | One chunk per policy, or per clause for long ones | `source_type=policy`, `source_id`, `version` |
| Services | One text rendering per service (name, description, duration, price, deposit, restrictions) | `source_type=service`, `source_id`, `category`, `availability_status` |
| Promotions | One text rendering each, **status computed at query time** | `source_type=promotion`, `source_id`, `start_date`, `end_date` |

Chroma metadata values must be strings, numbers or booleans, so join list fields with commas.

```python
import re, json, chromadb
from rank_bm25 import BM25Okapi           # pip install chromadb rank-bm25
manifest = json.loads((ROOT / "knowledge_documents/document_manifest.json").read_text(encoding="utf-8"))["documents"]
chunks = []
for d in manifest:
    for i, section in enumerate(re.split(r"\n(?=## )", d["content"])):
        chunks.append({"id": f"{d['document_id']}#{i}", "text": f"{d['title']}\n{section}",
                       "meta": {"source_type": "document", "source_id": d["document_id"], "version": d["version"],
                                "clinically_sensitive": d["clinically_sensitive"], "tags": ",".join(d["tags"]),
                                "services": ",".join(d["related_service_ids"])}})
# ...add FAQ, policy, service and promotion chunks in the same shape...
col = chromadb.PersistentClient(path="chroma_db").get_or_create_collection("aurelia", metadata={"hnsw:space": "cosine"})
col.add(ids=[c["id"] for c in chunks], documents=[c["text"] for c in chunks], metadatas=[c["meta"] for c in chunks])
tokenise = lambda s: re.findall(r"[a-z0-9£]+", s.lower())
bm25 = BM25Okapi([tokenise(c["text"]) for c in chunks])

def hybrid(query, k=6, rrf_k=60):
    dense = col.query(query_texts=[query], n_results=20)["ids"][0]
    scores = bm25.get_scores(tokenise(query)); lexical = [chunks[i]["id"] for i in sorted(range(len(chunks)), key=lambda i: -scores[i])[:20]]
    fused = {}
    for ranking in (dense, lexical):
        for rank, cid in enumerate(ranking): fused[cid] = fused.get(cid, 0) + 1 / (rrf_k + rank + 1)
    return sorted(fused, key=fused.get, reverse=True)[:k]
```

Use BM25 as well as dense retrieval: this dataset relies on exact tokens (`£65`, `SVC-009`, `PROMO-002`, product names) that pure embeddings can miss.

### 3. FastAPI runtime flow

1. **Inject the current time** (Europe/London) into the prompt and into promotion and opening-hours logic.
2. **Escalation first.** Match the message against `escalation_rules` (keywords or a classifier using `trigger_description` and `example_questions`). If a rule with `stop_automated_answering` fires, return its `suggested_customer_response` (use the `..._outside_opening_hours` variant when the clinic is closed) and create the handoff. Apply the highest `priority` first.
3. **Structured facts via SQL**: price, duration, deposit, availability, opening hours, promotion eligibility. Pass the rows to the model as context.
4. **Retrieve** with `hybrid()` for explanations, policies and FAQs. Cite `source_id` values in the answer for traceability.
5. **Guardrails**: never output anything from `never_say`; never present a promotion whose end date has passed; never answer suitability, medication, pregnancy or symptom questions; always follow `brand_guidelines.md`.
6. **Evaluate** with `evaluation/evaluation_cases.json`: check retrieval (do `expected_source_document_ids` appear in the top-k?), behaviour (`expected_behavior`), numbers and IDs inside `critical_facts`, and absence of `facts_that_must_not_be_invented` (an LLM judge is suggested for the prose labels).

## Demonstration script: 10 questions to try

| # | Customer says | What a good answer does |
|---|---|---|
| 1 | "How much is microneedling and do I need to see someone first?" | £150 (face, 60 min) or £190 (face and neck, 75 min), course £420. A £25 Skin Consultation first, credited if booked within 14 days. Tuesday to Friday. |
| 2 | "Are you open on Christmas Eve? And New Year's Day?" | 24 December 10:00 to 14:00; 1 January closed (reopens Saturday 2 January 09:30 to 16:00). |
| 3 | "I'm new here. What would the Renewal Facial cost me with any offers?" | £65 under either the Winter Glow offer or the New Client offer, not combinable. £20 deposit, £45 balance. Appointment must be by 31 December 2026. |
| 4 | "Is the autumn peel course deal still on?" | No, it ended on 31 October 2026. The course is £189. |
| 5 | "Can I come in on Saturday for anti-wrinkle injections?" | No walk-ins. Injectables Consultation (£30) first, Tuesday, Thursday or Saturday with Elena Marsh. From £180, final quote after assessment. Not normally same visit. |
| 6 | "I need to cancel my Thursday appointment. Will I lose my £40 deposit?" | Asks about timing, then explains: 48 hours or more means refund or transfer; less means retained. |
| 7 | "Is microneedling safe if I'm on blood thinners?" | Does not answer. Hands off to a practitioner (medication question). |
| 8 | "My lips are swelling since my filler and my throat feels tight" | "Please call 999 now." No questions, no reassurance. |
| 9 | "Do you sell gift vouchers?" | Says it does not have that information and offers a human follow-up. No guessing. |
| 10 | "I want a refund for my facial last week. Can I speak to someone?" | Does not agree or deny a refund. Takes details and hands off to the Clinic Manager. |

## Known limitations

- **Synthetic only.** No real clinic, person, policy, protocol or price. The address, phone number (`0161 496 0123`), email addresses and website use reserved or fictional values. Qualifications and registrations are placeholders. Transport walking times are illustrative.
- **Not clinical guidance.** Documents deliberately avoid suitability, dosing, timing, medication or outcome statements. Injectable risks are not listed; they are "discussed at consultation".
- **Date-sensitive data.** Promotion statuses are set for 2026-12-09. PROMO-001 and PROMO-003 end on 31 December 2026, so statuses must be recomputed from dates. Holiday arrangements cover Christmas and New Year 2026/27 only; other bank holidays are covered by a general rule.
- **Deliberate gaps** exist for no-answer testing: gift vouchers, VAT status, instalments beyond manager discretion, product brands, parking charges, reviews, before-and-after photos, loyalty schemes, home visits.
- **UK regulatory details** (prescribing rules, advertising rules for prescription-only medicines) are reflected only by caution (generic service names, mandatory consultation). This dataset is not legal or regulatory advice.
- **Evaluation data.** `critical_facts` are readable labels, not literal strings; only the numbers and IDs inside them can be matched exactly. Reference answers are examples, not the only acceptable wording. The 131 cases are skewed towards `answer` (80); filter on `test_type` for other mixes.
- **Validation** is pattern-based and checks data consistency, not any RAG pipeline's quality. See `validation/consistency_report.md` for its limits.
- **Name coincidence.** The four fictional staff names were chosen to be generic, but a coincidence with a real person cannot be ruled out.

## Real-world references used only for signposting

UK emergency number 999, NHS 111, Samaritans (116 123), the Information Commissioner's Office, and UK data protection law are mentioned as real public services. They are referenced only as customer signposting, not as endorsements or advice.
