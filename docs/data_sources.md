# Synthetic data dictionary and source rationale

The fixed-seed dataset models 36 fictional businesses and 262 operational or external records, plus product and evaluation tables. Domains use reserved example names or fictional Gmail strings, and IPs are from documentation ranges. All government-style sources are simulated. Production access would require approved first-party exports, authorized APIs, or collection within the applicable source terms.

| File | Fields and contribution | Limitations and production path |
| --- | --- | --- |
| accounts.csv | Record ID, typed company, contact, email/domain, phone, GSTIN, addresses, PIN, source and observation date. Demonstrates first-party checkout and field-sales inconsistencies. | Validate against authorized CRM data. Generic domains have zero merge weight. |
| orders.csv | Order ID, account ref, date, SKU, HSN, quantity, unit price, total, invoice GSTIN, billing and shipping addresses/PINs. Supports purchase context and historical value. | One SKU per order in the fixture. Reconcile multi-line orders, refunds and tax with the ERP in production. |
| sessions.csv | Session ID, account reference or empty for anonymous traffic, page, category, search, cart, timestamp, duration, IP, device and user agent. Provides first-party signals of likely interests. | Browsing is a weak buying signal. Attach by explicit account reference. |
| company_records.csv | External ID, registered name, aliases, office, GSTIN, industry, origin, excerpt, timestamp and weight. Tests registry, website and directory corroboration. | Source labels alone cannot verify a claim. Preserve publication lineage when using permitted exports or websites. |
| external_signals.csv | Signal ID, company record ref, type, project, category, source, origin, event/observation/verification/expiry dates, excerpt and weight. Simulates tenders, hiring, imports, launches and expansion. | Expired evidence remains visible. Use approved feeds and review interpretations with users. |
| product_catalog.csv | SKU, name, category and HSN. Unifies products used by purchases and browsing. | Production product and HSN values should come from the seller’s approved classification. |
| ground_truth.csv | Raw record ID, fictional identity, demo or evaluation split, difficulty. | Resolver never reads labels. Both splits come from one generator. |

Simulated registry, website and directory weights are 0.86, 0.62 and 0.42 in the fixture. A copy can appear under a different label while retaining the same origin identifier. Confidence values are heuristic source judgments. No registry or live public feed was queried.
