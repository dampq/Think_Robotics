# Round 1 requirement traceability

The supplied challenge brief sets Round 1 scope. The PPT describes the longer-term stack and workflows. The prototype uses local Flask and NetworkX, conservative identity matching, and heuristic weights.

| Requirement or criterion | Status | Module or test | Demonstration and limitation |
| --- | --- | --- | --- |
| Shared extensible graph | Implemented and tested | engine.graph, test_graph_payload_has_evidence_and_relations | Inspect Vayu’s two-hop graph. In-memory graph in a single process. |
| Mobile brief and non-technical query | Implemented and tested | brief, search, test_search, Chromium | Vayu and Arka briefs, ambiguous aliases, Chromium at 390×844. |
| Territory and segment queries | Partially implemented | territory, test_search | PIN, range, city, industry and category with value or recency ranking. District references and routing planned. |
| Lead discovery | Planned | Shared graph has external-only accounts | No lead scoring or lead UI. |
| Next needs and sales usefulness | Partially implemented | recommend, test_brief_provenance_and_staleness | LiDAR conversation with browsing, tender and order evidence. Peer reasoning, buying stage and validated compatibility remain planned. |
| Resolution confidence and quality | Implemented and tested | engine.resolution, test_bridge_cannot_merge_contradicting_clusters, test_report_reproduces | Shared-IP rejection, missed pairs and measured match/false-merge rates. One synthetic generator. |
| Corroboration and provenance | Partially implemented | industry_claims, test_brief_provenance_and_staleness | Distinct origins, duplicates, source dates, conflict visibility for industry, and dated project evidence. No generalized corroboration for every fact type. |
| Fresh and resilient updates | Partially implemented | validate, test_csv_rejects_bad_input_and_persists_updates | Upsert a new order. Stale records keep their dates. Updates rebuild the full working graph. |
| Synthetic source constraints | Implemented and tested | engine.data, test_generator_and_label_isolation | Fixed seed, fictional records and no scraping. |
| Personal data and deletion | Implemented and tested for synthetic demo | test_web_and_privacy | Clear a contact and linked personal fields. Fixtures remain reproducible. |
| Offline and private operation | Implemented and tested locally | app.py and local frontend, Chromium | All tested app traffic stayed on loopback. Production authentication and HTTPS need deployment work. |
| Path to production | Planned | Architecture and source documents | ERP/CRM/event adapters, private graph service and durable state. |
| Wrong-digit PIN reasoning | Partially implemented | engine.resolution, test_vayu_merge_and_conflict | PIN discrepancies surface for verification. No reference-backed correction. |
| PPT and video | Implemented | Existing deck, demo script and captioned walkthrough | Existing deck reviewed. A team-voiced recording can use the supplied script. |
| Complete four-workflow product | Not applicable to the current Round 1 scope | Roadmap | On-campus work remains. |
