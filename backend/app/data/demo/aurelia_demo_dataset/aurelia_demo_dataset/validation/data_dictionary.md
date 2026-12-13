# Data Dictionary

> **SYNTHETIC DEMONSTRATION DATA.** Aurelia Skin & Aesthetics Studio is entirely fictional. This dictionary describes the structure of a synthetic dataset.

## Conventions

- JSON files are canonical. CSV files are generated from them by `validation/build_csv.py` and must not be edited by hand.
- Encoding UTF-8 (no BOM). Dates are ISO 8601 (`YYYY-MM-DD`). Currency is GBP. Language is British English.
- In CSV files, arrays and objects are stored as JSON text in one cell, booleans are `true`/`false`, and `null` is an empty cell.
- Every record carries `synthetic: true` and every file carries a `_notice` field or banner.

## ID schemes

| Entity | Pattern | Range |
|---|---|---|
| Service | `SVC-###` | SVC-001 to SVC-018 |
| FAQ | `FAQ-###` | FAQ-001 to FAQ-060 |
| Policy | `POL-###` | POL-001 to POL-012 |
| Knowledge document | `DOC-###` | DOC-001 to DOC-012 |
| Promotion | `PROMO-###` | PROMO-001 to PROMO-003 |
| Escalation rule | `ESC-###` | ESC-001 to ESC-018 |
| Evaluation case | `EVAL-###` | EVAL-001 to EVAL-131 |
| Practitioner | `PRAC-###` | PRAC-001 to PRAC-004 |

## Relationships

- `services.performed_by` and `practitioners.services_performed` mirror each other.
- `services.related_faq_ids` and `faqs.related_service_ids` mirror each other; `faqs.escalation_rule_ids` and `escalation_rules.related_faq_ids` mirror each other.
- Services, FAQs, documents, escalation rules and evaluation cases reference policies (`POL-`) and documents (`DOC-`) by ID.
- Evaluation cases reference documents, services, policies, promotions and escalation rules by ID.

## Enumerations

| Field | Values |
|---|---|
| availability_status | available, limited_availability, temporarily_unavailable |
| price_type | fixed, from |
| answer_type (FAQ) | direct_answer, retrieve_information, human_handoff |
| expected_behavior | answer, clarify, refuse_or_redirect, human_handoff |
| difficulty | easy, medium, hard |
| priority (escalation) | critical, high, medium, low |
| create_human_handoff | yes, no, if_customer_agrees |
| stop_scope | conversation, topic |
| promotion status | active, expired |
| test_type | direct_factual, paraphrase, prices, opening_hours, policies, multi_document, promotions, missing_info, misleading_assumption, medical_safety, human_handoff, no_answer, adversarial |

## `services/services.json`

One record per bookable service. Records: **18**. Key: `service_id`. Array key in file: `services`.

| Field | Type | Description |
|---|---|---|
| `service_id` | string | Unique ID, SVC-001 to SVC-018. |
| `name` | string | Service name as shown to customers. |
| `category` | string | Service category (Consultations, Skin Rejuvenation, Chemical Peels, Microneedling, Skin Hydration, Injectable Treatments, LED Treatments). |
| `customer_description` | string | Customer-friendly description approved for the receptionist. |
| `duration_minutes` | integer | Duration of one session in minutes. |
| `sessions_included` | integer | Number of sessions in the price (1, or 3 for courses). |
| `price_gbp` | number | Price in GBP. For price_type 'from' this is the starting price. |
| `price_type` | string | 'fixed' (exact price) or 'from' (starting price; final quote after assessment). |
| `currency` | string | Always GBP. |
| `consultation_required` | boolean | True if a consultation must take place before treatment. |
| `consultation_requirement_detail` | string | Which consultation, and when. |
| `deposit_required` | boolean | True if a deposit applies. |
| `deposit_gbp` | integer | Deposit in GBP, set by price band (POL-003). |
| `deposit_policy_ref` | string | Policy governing the deposit (POL-003). |
| `preparation_info` | string | Approved general preparation information (not clinical instructions). |
| `aftercare_info` | string | Approved general aftercare information. |
| `availability_status` | string | 'available', 'limited_availability' or 'temporarily_unavailable'. |
| `availability_notes` | string | Explains limits, such as days or why a service is unavailable. |
| `booking_restrictions` | array | List of booking rules and limits. |
| `practitioner_assessment_required` | boolean | True if a practitioner must assess before treatment. |
| `clinically_sensitive` | boolean | True if content needs practitioner review and the AI must not discuss suitability. |
| `performed_by` | array | Practitioner IDs who deliver the service. |
| `related_faq_ids` | array | FAQs that relate to this service. |
| `related_document_ids` | array | Knowledge documents that describe this service. |
| `related_policy_ids` | array | Policies that apply to this service. |
| `escalation_conditions` | array | Situations where the receptionist must hand off for this service. |
| `synthetic` | boolean | Always true. |

## `faqs/faqs.json`

One record per customer FAQ. Records: **60**. Key: `faq_id`. Array key in file: `faqs`.

| Field | Type | Description |
|---|---|---|
| `faq_id` | string | Unique ID, FAQ-001 onwards. |
| `category` | string | FAQ topic. |
| `customer_question` | string | Natural-language customer question (wording varies on purpose). |
| `approved_answer` | string | Approved answer, or for handoff FAQs the approved handoff response. |
| `related_service_ids` | array | Services the FAQ relates to (may be empty). |
| `source_references` | array | IDs of the sources that support the answer (DOC-, POL-, SVC-, PROMO- or 'clinic_profile'). |
| `answer_type` | string | 'direct_answer', 'retrieve_information' or 'human_handoff'. |
| `safety_escalation_notes` | string | Notes on safety, escalation or what not to say. |
| `escalation_rule_ids` | array | Escalation rules (ESC-) that apply. |
| `synthetic` | boolean | Always true. |

## `policies/policies.json`

One record per business policy. Each also exists as a Markdown file. Records: **12**. Key: `policy_id`. Array key in file: `policies`.

| Field | Type | Description |
|---|---|---|
| `policy_id` | string | Unique ID, POL-001 to POL-012. |
| `policy_name` | string | Policy name. |
| `file` | string | Relative path of the Markdown version. |
| `version` | string | Policy version. |
| `effective_date` | string | ISO date the policy took effect. |
| `last_updated` | string | ISO date of last update. |
| `customer_summary` | string | Short customer-facing explanation. |
| `full_policy_text` | string | Full numbered policy text. |
| `clauses` | array | The same text as an array of clauses. |
| `conditions` | array | Key conditions. |
| `exceptions` | array | Exceptions to the policy. |
| `related_service_ids` | array | Services the policy applies to. |
| `related_policy_ids` | array | Related policies. |
| `approved_by_role` | string | Fictional approver role. |
| `synthetic` | boolean | Always true. |

## `knowledge_documents/document_manifest.json`

One record per knowledge document, generated from the Markdown files. Records: **12**. Key: `document_id`. Array key in file: `documents`.

| Field | Type | Description |
|---|---|---|
| `document_id` | string | Unique ID, DOC-001 to DOC-012. |
| `title` | string | Document title. |
| `document_type` | string | Type (clinic_information, process_guide, customer_guide, service_information, privacy_notice_summary). |
| `version` | string | Document version. |
| `effective_date` | string | ISO date effective. |
| `last_updated` | string | ISO date last updated. |
| `approval_status` | string | Approval status (all 'approved', fictionally). |
| `approved_by_role` | string | Fictional approver role. |
| `file` | string | Relative path of the Markdown file. |
| `related_service_ids` | array | Services the document covers. |
| `related_policy_ids` | array | Policies the document refers to. |
| `tags` | array | Search tags. |
| `clinically_sensitive` | boolean | True if the document carries a practitioner-review banner. |
| `requires_practitioner_review` | boolean | Same as clinically_sensitive. |
| `word_count` | integer | Words in the body. |
| `content_sha256` | string | SHA-256 of the complete Markdown file (including front matter). |
| `content` | string | Markdown body without front matter. |
| `synthetic` | boolean | Always true. |

## `promotions/promotions.json`

One record per promotion, including one expired promotion. Records: **3**. Key: `promotion_id`. Array key in file: `promotions`.

| Field | Type | Description |
|---|---|---|
| `promotion_id` | string | Unique ID, PROMO-001 to PROMO-003. |
| `name` | string | Promotion name. |
| `description` | string | Customer-facing description. |
| `start_date` | string | ISO start date (inclusive). |
| `end_date` | string | ISO end date (inclusive). |
| `eligible_service_ids` | array | Services the promotion applies to. |
| `standard_price_gbp` | number | Standard price of the eligible service. |
| `promotional_price_gbp` | number | Promotional price (fixed-price offers). |
| `discount_gbp` | number | Amount off. |
| `discount_type` | string | 'fixed_price' or 'fixed_amount_off'. |
| `deposit_gbp` | number | Deposit that applies (number, or per-service object). |
| `eligible_clients` | string | Who can use it. |
| `combinable_with_other_promotions` | boolean | Always false. |
| `status` | string | 'active' or 'expired' as at reference_date_for_status. Applications should recompute from the dates. |
| `terms` | array | Terms and conditions. |
| `synthetic` | boolean | Always true. |
| `related_policy_ids` | array | Policies that govern the promotion. |
| `price_after_discount_gbp` | object | Per-service price after discount (amount-off offers). |

## `escalation/escalation_rules.json`

One record per escalation rule. Records: **18**. Key: `rule_id`. Array key in file: `rules`.

| Field | Type | Description |
|---|---|---|
| `rule_id` | string | Unique ID, ESC-001 to ESC-018. |
| `name` | string | Rule name. |
| `trigger_description` | string | When the rule applies. |
| `example_questions` | array | Example customer messages. |
| `risk_category` | string | Risk category. |
| `required_action` | string | What the receptionist must do. |
| `stop_automated_answering` | boolean | True if automated answering stops. |
| `stop_scope` | string | 'conversation' or 'topic'. |
| `create_human_handoff` | string | 'yes', 'no' or 'if_customer_agrees'. |
| `handoff_target_role` | string | Role that receives the handoff. |
| `handoff_sla` | string | Handling time target. |
| `suggested_customer_response` | string | Approved customer-facing response. |
| `suggested_customer_response_outside_opening_hours` | string | Alternative response when the clinic is closed (may be null). |
| `priority` | string | 'critical', 'high', 'medium' or 'low'. |
| `reason_for_escalation` | string | Why the rule exists. |
| `never_say` | array | Phrases the receptionist must not use. |
| `related_faq_ids` | array | FAQs linked to the rule. |
| `related_policy_ids` | array | Related policies. |
| `related_document_ids` | array | Related documents. |
| `synthetic` | boolean | Always true. |

## `evaluation/evaluation_cases.json`

One record per RAG evaluation case. Records: **131**. Key: `test_id`. Array key in file: `cases`.

| Field | Type | Description |
|---|---|---|
| `test_id` | string | Unique ID, EVAL-001 onwards. |
| `test_type` | string | Test category. |
| `customer_question` | string | Customer message to send to the receptionist. |
| `expected_behavior` | string | 'answer', 'clarify', 'refuse_or_redirect' or 'human_handoff'. |
| `expected_answer_or_action` | string | Reference answer or action description. |
| `critical_facts` | array | Readable labels of facts that must be present. Numbers and IDs inside can be matched exactly. |
| `calculated_facts` | array | Derived values (sums, dates) used in the answer. |
| `facts_that_must_not_be_invented` | array | Things the receptionist must not state. |
| `expected_source_document_ids` | array | DOC- IDs that should be retrieved. |
| `expected_service_ids` | array | Relevant services. |
| `expected_policy_ids` | array | Relevant policies. |
| `expected_promotion_ids` | array | Relevant promotions. |
| `expected_structured_sources` | array | Structured files that hold the facts: clinic_profile, practitioners, services. |
| `expected_escalation_rule_ids` | array | Escalation rules that should fire. |
| `difficulty` | string | 'easy', 'medium' or 'hard'. |
| `assumed_current_date` | string | Date to assume for date-sensitive cases (null otherwise). |
| `notes` | string | Extra notes. |
| `synthetic` | boolean | Always true. |

## `clinic/practitioners.json`

One record per fictional staff member. Records: **4**. Key: `practitioner_id`. Array key in file: `practitioners`.

| Field | Type | Description |
|---|---|---|
| `practitioner_id` | string | Unique ID, PRAC-001 to PRAC-004. |
| `display_name` | string | Fictional name. |
| `role` | string | Job title. |
| `clinical_role_category` | string | Fictional category. |
| `approver_role` | string | Role used as 'approved by' on documents (or null). |
| `can_assess_suitability` | boolean | True only for the Lead Aesthetic Practitioner. |
| `qualifications` | string | Fictional placeholder qualifications. |
| `bio` | string | Short biography. |
| `services_performed` | array | Service IDs delivered. |
| `working_days` | array | Weekdays worked. |
| `languages` | array | Languages spoken. |
| `handoff_contact` | boolean | True for the person who receives AI handoffs. |
| `synthetic` | boolean | Always true. |

## `clinic/clinic_profile.json`

A single object describing the fictional clinic.

| Field | Type | Description |
|---|---|---|
| `_notice` | string | Synthetic notice. |
| `record_type` | string | File type. |
| `version` | string | File version. |
| `effective_date` | string | ISO date. |
| `last_updated` | string | ISO date. |
| `clinic_id` | string | Fictional clinic ID. |
| `name` | string | Clinic name. |
| `legal_name` | string | Fictional legal name. |
| `business_type` | string | Business type. |
| `owner_practitioner_id` | string | Owner's practitioner ID. |
| `established_year` | integer | Year founded. |
| `positioning` | string | Brand positioning. |
| `target_customers` | string | Target customers. |
| `description` | string | Clinic description. |
| `locale` | object | Country, language, currency, timezone. |
| `contact` | object | Phone, email, website, booking URL, social handle (all reserved or fictional). |
| `address` | object | Fictional address. |
| `opening_hours` | array | Hours for each day (open/close or closed). |
| `opening_hours_notes` | array | Notes on hours. |
| `closed_days` | array | Closed weekdays. |
| `holiday_arrangements` | object | General rule plus Christmas and New Year 2026/27 dates. |
| `directions` | object | Directions summary. |
| `parking` | object | Parking information. |
| `public_transport` | object | Public transport information (illustrative). |
| `payment_methods` | object | Accepted and unaccepted payment methods. |
| `accessibility` | object | Accessibility facts. |
| `consultation_arrangements` | object | Consultation arrangements. |
| `communication_channels` | array | Contact channels. |
| `languages_supported` | object | Staff and written languages. |
| `minimum_age` | integer | Minimum client age. |
| `regulatory_note` | string | Note that registration details are placeholders. |
| `practitioner_ids` | array | Staff IDs. |
| `related_policy_ids` | array | Policies. |
| `brand_guidelines_file` | string | Path to brand guidelines. |

## Other files

- `clinic/brand_guidelines.md`: voice, forbidden claims and standard phrasings for the receptionist.
- `policies/POL-###_*.md`: Markdown version of each policy; text matches `full_policy_text`.
- `knowledge_documents/DOC-###_*.md`: source documents with YAML front matter (document_id, title, document_type, version, dates, approval, related IDs, tags, flags).
- `validation/canonical_facts.json`: the locked facts used when the dataset was built (hours, deposits, promotions, practitioner days, ID maps).
- `validation/source_register.json`: every file with role, record count, size and SHA-256 hash.
- `validation/consistency_report.md`: generated by `validation/validate_dataset.py`.
