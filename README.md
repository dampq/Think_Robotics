# RIZEN Customer Intelligence Engine

Team RIZEN · CODERED’26 Startup Track · Think Robotics PS-01

RIZEN connects fragmented customer records for Indian hybrid B2B commerce. The Round 1 mobile account brief helps field salespeople find a customer, understand recent purchases and activity, and prepare a conversation supported by evidence.

## Run on Windows

From the project directory in PowerShell with Python 3.12:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

Open http://127.0.0.1:5050. The workflow runs offline once Python dependencies are installed. It requires no credentials, external API, hosted LLM or remote UI assets.

## Run on Linux or macOS

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python app.py
```

The default host is loopback. Set RIZEN_PORT if port 5050 is occupied. See [privacy design](docs/privacy_design.md) for private deployment requirements.

## Try the demo

1. In **Data ingestion**, inspect the CSVs and select **Run resolution**.
2. In **Account briefs**, search **Vayu Robo**. Choose **Vayu Robotics Private Limited**. Direct lookup by **29ZZZZZ0000Z1ZZ** also works. The brief shows ₹31,300 in historical purchases and recommends discussing LiDAR based on browsing event S00, simulated tender X00, and order context O00-1.
3. Expand **Industry and corroboration**. Two sources support warehouse automation independently. Two copies of the conflicting old electronics-distribution claim count as one underlying origin. Expand **Externally evidenced projects** for the stale tender.
4. Click **View graph** and select an external signal to see its excerpt and verification date. Pan, zoom, and filter by entity type.
5. Open **Resolution audit → Shared IP example** and inspect the rejected candidate. The unlinked browsing section shows an anonymous session with insufficient identity evidence.
6. Search **Arka Printworks** for a second brief. To update Vayu, copy one of its orders from the bundled CSV into a new CSV with the header, give it a new order ID, and upload it under **orders**. Return to the brief to see the updated purchase total. **Load sample** restores the synthetic working copy after confirmation.

## Reproduce data, evaluation and tests

```powershell
.\.venv\Scripts\python.exe -m engine.data
.\.venv\Scripts\python.exe -m engine.evaluation
.\.venv\Scripts\python.exe -m pytest -q
```

On Linux or macOS use .venv/bin/python. Generation uses seed 2601. Ground truth is used exclusively to evaluate final cluster membership and candidate decisions.

| Split | Labelled records | TP | FP | FN | TN | Match recall | Precision | F1 | False-merge rate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Evaluation | 122 | 153 | 0 | 27 | 7,201 | 85.0% | 100.0% | 91.9% | 0.0% |
| Curated demo | 22 | 47 | 0 | 4 | 180 | 92.2% | 100.0% | 95.9% | 0.0% |

Direct candidate decisions and final clusters produced the same results on these splits. Recall is TP ÷ (TP + FN), precision is TP ÷ (TP + FP), F1 is 2TP ÷ (2TP + FP + FN), and false-merge rate is FP ÷ (TP + FP). The JSON report distinguishes the false-positive rate, FP ÷ (FP + TN). Undefined denominators produce null metrics. A04-2 lacks corroborating phone/domain evidence, and A06-2 lacks enough shared attributes to become a candidate. Results describe a benchmark from one synthetic generator.

## Scope and architecture

Flask serves the application, RapidFuzz compares company names, and a NetworkX directed multigraph connects source records, accounts, orders, sessions, and evidence. Scores are heuristic. An identifier conflict blocks automatic joining, shared IP has zero weight, and a proposed cluster needs supporting evidence for every cross-cluster pair. Industry claims retain copies, conflicting values and source dates. The sales brief recommends a conversation based on observed activity.

- **Implemented:** mobile brief, evidence-backed search, graph exploration, decision audit, CSV upserts, synthetic benchmark, basic territory filters and synthetic contact deletion.
- **Partial:** deterministic next-need reasoning, industry-focused corroboration, basic city/PIN/industry/category segmentation, and updates via full graph rebuild after upserts.
- **Planned:** lead discovery, peer-based next-need inference, verified district and PIN repair, live connectors, and truly incremental graph updates.

[Architecture and graph schema](docs/architecture.md) · [Source rationale and data dictionary](docs/data_sources.md) · [Privacy design](docs/privacy_design.md) · [Evaluation](reports/evaluation_results.json) · [Traceability](docs/requirement_traceability.md) · [Recording script](docs/demo_script.md) · [Captioned walkthrough](reports/rizen-round1.mp4)

Direct dependencies are Flask (BSD-3-Clause), NetworkX (BSD-3-Clause), RapidFuzz (MIT), and pytest (MIT). The UI uses local HTML, CSS and JavaScript.
