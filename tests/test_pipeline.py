import io
from copy import deepcopy
from decimal import Decimal
import json

import pytest

from app import create_app, graph_payload
from engine.data import ROOT, generate, load, write_csvs
from engine.graph import brief, build, search, territory
from engine.resolution import company, evaluate, phone, resolve


@pytest.fixture(scope="module")
def dataset():
    return load()


@pytest.fixture(scope="module")
def graph(dataset):
    return build(dataset)[0]


def test_normalization():
    assert company("  VĀYU, Robotics Pvt. Ltd.  ") == "vayu robotics"
    assert company("Arka Printworks Limited") == "arka printworks"
    assert company("Limited Motion") == "limited motion"
    assert phone("+91 (00000) 00000") == "0000000000"
    assert phone("no phone") == ""


def test_generator_and_label_isolation(dataset, tmp_path):
    write_csvs(tmp_path, generate())
    assert load(tmp_path) == dataset
    inputs = {k:v for k,v in dataset.items() if k != "ground_truth"}
    assert resolve(inputs)[1:] == resolve(dataset)[1:]


def test_vayu_merge_and_conflict(dataset):
    _, membership, decisions = build(dataset)
    assert len({membership[k] for k in ("A00-0","A00-1","A00-2","C00","C00W","C00D","C00M")}) == 1
    pair = decisions["A00-0","A01-0"]
    assert membership["A00-0"] != membership["A01-0"]
    assert pair["status"] == "Rejected"
    assert pair["signals"]["shared_ip"] == 0
    assert "domain" in pair["signals"]
    assert "registration" in pair["reason"].lower()
    assert decisions["A02-0","A02-2"]["status"] != "Accepted"


def test_bridge_cannot_merge_contradicting_clusters(dataset):
    rows = deepcopy(dataset["accounts"][:3])
    rows[2].update(gstin="29ZZZZZ1234Z1ZZ", typed_name=rows[0]["typed_name"])
    _, membership, decisions = resolve(dict(accounts=rows, company_records=[], sessions=[]))
    assert membership[rows[0]["id"]] != membership[rows[2]["id"]]
    assert "Uncertain" in {d["status"] for d in decisions.values()}


def test_search(graph):
    for query in ("Vayu Robotics Pvt Ltd", "Vayu Robo", "29ZZZZZ0000Z1ZZ", "0000000000"):
        assert "K:A00-0" in {key for key,_ in search(graph,query)}
    assert len(search(graph,"vayu-group.example")) >= 2
    assert not search(graph,"")
    assert not search(graph,"no-company-here")
    assert territory(graph,"560000-560099")
    assert territory(graph,"Bengaluru")


def test_brief_provenance_and_staleness(graph):
    vayu = brief(graph,"K:A00-0")
    arka = brief(graph,"K:A03-0")
    assert vayu["total"] == Decimal(31300)
    assert vayu["total"] != arka["total"]
    assert vayu["recommendation"]["title"] == "Discuss LiDAR"
    assert {"O00-1","S00","X00"} == {r[1] for r in vayu["recommendation"]["evidence"]}
    assert "S-ANON" not in {r["id"] for r in vayu["sessions"]}
    assert not list(graph.in_edges("S:S-ANON"))
    assert {r["freshness"] for r in vayu["signals"]} == {"Current", "Stale"}
    assert all(c["status"] == "Conflicting" for c in vayu["claims"])
    conflicting = next(c for c in vayu["claims"] if c["value"] == "Electronics distribution")
    assert conflicting["independent"] == 1
    assert len(conflicting["sources"]) == 2
    assert any(r["origin"] and r["excerpt"] and r["verified"] for r in conflicting["sources"])


def test_duplicates_and_live_change(dataset):
    working = deepcopy(dataset)
    working["orders"].append(dict(working["orders"][0]))
    assert brief(build(working)[0], "K:A00-0")["total"] == 31300
    working["orders"][-1]["total"] = "1"
    with pytest.raises(ValueError, match="conflicting duplicate"):
        build(working)
    working["orders"][-1].update(id="O-TEST",total="5000")
    assert brief(build(working)[0], "K:A00-0")["total"] == 36300


def test_empty(dataset):
    empty = {key:[] for key in dataset}
    graph, membership, decisions = build(empty)
    assert len(graph) == 0 and not membership and not decisions
    assert not search(graph,"Vayu")


def test_report_reproduces(dataset):
    _, membership, decisions = build(dataset)
    saved = json.loads((ROOT / "reports/evaluation_results.json").read_text())
    assert evaluate(dataset, membership, decisions) == {k:v for k,v in saved.items() if k != "demo"}
    assert saved["cluster"]["tp"] + saved["cluster"]["fn"] > 0
    assert saved["failures"]


def test_graph_payload_has_evidence_and_relations(graph):
    payload = graph_payload(graph,"K:A00-0")
    assert any(n["evidence"].get("excerpt") for n in payload["nodes"])
    assert {"RESOLVED_TO","PLACED_ORDER","HAS_SESSION","CONTRADICTED_BY"} <= {e["kind"] for e in payload["edges"]}
    assert "synthetic-0-2@gmail.com" not in json.dumps(payload)


def test_web_and_privacy(tmp_path):
    store = tmp_path / "working.json"
    client = create_app(store).test_client()
    for url in ["/","/audit","/graph","/territory?q=560058","/privacy","/data"]:
        assert client.get(url).status_code == 200, url
    assert b"Discuss LiDAR" in client.get("/accounts?q=29ZZZZZ0000Z1ZZ").data
    assert b"No matching accounts" in client.get("/accounts?q=unknown-vendor").data
    assert b"Select an account" in client.get("/accounts?q=vayu-group.example").data
    assert client.post("/privacy",data={"action":"delete"}).status_code == 400
    with client.session_transaction() as session:
        token = session["csrf"]
    email = "synthetic-0-0@vayu-group.example"
    response = client.post("/privacy",data={"action":"locate","csrf":token,"person":email})
    assert b"Matching record IDs" in response.data and email.encode() not in response.data
    assert client.post("/privacy",data={"action":"delete","csrf":token}).status_code == 400
    assert client.post("/privacy",data={"action":"delete","csrf":token,"confirm":"on"}).status_code == 200
    stored = store.read_text()
    assert email not in stored and "Demo Contact 1.1" not in stored and "Synthetic Mobile" in stored
    tables = json.loads(stored)
    assert not next(r for r in tables["sessions"] if r["id"] == "S00")["ip"]
    assert next(r for r in tables["orders"] if r["id"] == "O00-0")["total"] == "12800"
    restarted = create_app(store).test_client()
    assert restarted.get("/accounts?q=29ZZZZZ0000Z1ZZ").status_code == 200


def test_csv_rejects_bad_input_and_persists_updates(tmp_path, dataset):
    store = tmp_path / "working.json"
    client = create_app(store).test_client()
    client.get("/")
    with client.session_transaction() as session:
        token = session["csrf"]
    kwargs = dict(action="upload",csrf=token,confirm="on",table="orders")
    bad = client.post("/data",data={**kwargs,"csv":(io.BytesIO(b"broken\nrow"),"bad.csv")})
    assert bad.status_code == 400 and not store.exists()
    import csv
    row = dict(dataset["orders"][0],id="O-NEW",quantity="1",unit_price="3000",total="3000")
    stream = io.StringIO()
    writer = csv.DictWriter(stream,fieldnames=list(row))
    writer.writeheader()
    writer.writerow(row)
    good = client.post("/data",data={**kwargs,"csv":(io.BytesIO(stream.getvalue().encode()),"demo.csv")})
    assert good.status_code == 200
    assert "₹34,300" in client.get("/accounts?account=K:A00-0").get_data(as_text=True)
    assert "₹34,300" in create_app(store).test_client().get("/accounts?account=K:A00-0").get_data(as_text=True)
