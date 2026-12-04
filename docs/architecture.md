# Architecture and graph schema

```mermaid
flowchart LR
    CSV[Synthetic and uploaded CSVs] --> V[Validation]
    V --> R[Normalization and pair resolution]
    R --> C[Complete-link cluster checks]
    C --> G[NetworkX directed multigraph]
    G --> B[Account brief and recommendations]
    G --> T[Territory and graph explorer]
    R --> A[Decision audit]
    L[Separate ground-truth labels] --> E[Evaluation]
    C --> E
```

| Node | Representative outgoing relationships |
| --- | --- |
| Account | HAS_CONTACT, PLACED_ORDER, HAS_SESSION, HAS_EXTERNAL_SIGNAL |
| Raw or external record | RESOLVED_TO, HAS_LOCATION, SHIPPED_TO, POSSIBLE_MATCH, CONTRADICTED_BY |
| Contact | SUPPORTED_BY |
| Order | CONTAINS_PRODUCT, BILLED_TO, SHIPPED_TO, SUPPORTED_BY |
| Session | VIEWED_PRODUCT, SEARCHED_CATEGORY, USED_DEVICE |
| Product | IN_CATEGORY |
| Signal | SUPPORTED_BY |

Source record keys remain stable within the working dataset. Cluster IDs use the lowest source key and may change after refreshed resolution. The explorer shows a two-hop neighbourhood and provides relationship labels in tooltips and in the selected entity inspector.

## Identity and fact confidence

RapidFuzz near-name similarity uses a threshold of 76. The heuristic accepts at 76/100 with a registration match or agreement on phone and detailed address plus corroborating name or PIN evidence. Scores from 40 through 75 normally warrant review. Differing normalized GSTINs block automatic merging and may represent a cross-state registration requiring verification. GSTINs are checked for shape. Shared IP contributes zero evidence weight. The prototype compares all identity pairs and retains candidates with recorded evidence. Complete-link joining checks every cross-cluster pair.

Industry evidence groups by claim value and publication origin. The strongest source contributes its configured weight, stale evidence is discounted to 35% of that weight, and each additional origin adds 0.08 up to 0.95. Competing claims remain visible. Project freshness uses expiry and verification age relative to 4 December 2026. Recommendations combine linked browsing within 90 days and current projects, with purchase context where available.

## Updates and production

CSV uploads upsert by source ID. Identical duplicates count once and conflicting duplicates in a batch are rejected. The local process validates and builds a replacement graph before atomically saving its JSON snapshot. Orders require a known raw account and SKU. External signals require a known external record. Unsupported session references remain unlinked.

Integrate authorized CRM, ERP and event feeds through source adapters. Move transactional storage and lineage to PostgreSQL and use a private Neo4j or equivalent graph store behind FastAPI or a private web service. Introduce stable entity IDs, indexed candidate generation, and affected-cluster reconciliation. Evaluate identity and recommendation outcomes on independently labelled data before adding a learned model. An optional local summarizer can phrase retrieved facts with their uncertainty.
