"""Local RIZEN web application."""
import json
import os
from pathlib import Path
from threading import RLock
from time import perf_counter
from secrets import token_hex
from flask import Flask, abort, render_template, request, session
from collections import Counter
import networkx as nx

from engine.data import ACCOUNT_FIELDS, ROOT, SOURCES, load, parse_csv
from engine.graph import AS_OF, brief, build, search, territory, validate
from engine.resolution import phone, WEIGHTS

UPLOADS = {"accounts", "orders", "sessions", "company_records", "external_signals", "product_catalog"}


def create_app(store=None):
    app = Flask(__name__)
    app.config.update(SECRET_KEY=token_hex(32), MAX_CONTENT_LENGTH=2 * 1024 * 1024)
    store = Path(store or ROOT / "instance" / "working.json")
    lock = RLock()
    baseline = load()
    sample = {k: v for k,v in baseline.items() if k != "ground_truth"}
    tables = json.loads(store.read_text(encoding="utf-8")) if store.exists() else sample
    graph, _, _ = build(tables)
    baseline_report = json.loads((ROOT / "reports" / "evaluation_results.json").read_text(encoding="utf-8"))
    labels = {r["id"]: r["source"] for table in ("accounts", "company_records", "external_signals") for r in tables[table]}

    def commit(replacement):
        nonlocal tables, graph, labels
        replacement = validate(replacement)
        candidate, _, _ = build(replacement)
        store.parent.mkdir(parents=True, exist_ok=True)
        tmp = store.with_suffix(".tmp")
        tmp.write_text(json.dumps(replacement, ensure_ascii=False), encoding="utf-8")
        tmp.replace(store)
        tables, graph = replacement, candidate
        labels = {r["id"]: r["source"] for table in ("accounts", "company_records", "external_signals") for r in tables[table]}

    def locate(value):
        value = value.strip().casefold()
        number = phone(value)
        if not value:
            return []
        return [r for r in tables["accounts"]
                if value in {r["contact"].casefold(), r["email"].casefold()} or
                (number and number == phone(r["phone"]))]

    @app.template_filter()
    def money(value):
        return f"₹{value:,.2f}".removesuffix(".00")

    @app.before_request
    def csrf():
        session.setdefault("csrf", token_hex(24))
        if request.method == "POST" and request.form.get("csrf") != session["csrf"]:
            abort(400, "Invalid or expired form token.")

    @app.route("/")
    @app.route("/<any(overview,accounts,graph,audit,data,territory,privacy):page>", methods=["GET", "POST"])
    def index(page="overview"):
        with lock:
            return show(page)

    def show(page):
        error = ""
        notice = ""
        form = request.form
        if request.method == "POST":
            try:
                action = form.get("action")
                if page == "data" and action == "sample":
                    if not form.get("confirm"):
                        raise ValueError("Confirm the reset of the working copy.")
                    commit(sample)
                    notice = "Synthetic sample loaded and resolved."
                elif page == "data" and action == "upload":
                    table = form.get("table")
                    file = request.files.get("csv")
                    if table not in UPLOADS or not file:
                        raise ValueError("Choose a supported table and a CSV file.")
                    if not form.get("confirm"):
                        raise ValueError("Confirm that your upload contains synthetic data only.")
                    incoming = parse_csv(table, file.read().decode("utf-8-sig"))
                    if not incoming:
                        raise ValueError("CSV needs at least one data row.")
                    merged = {row["id"]:row for row in tables[table]}
                    merged.update({row["id"]:row for row in validate({**tables, table:incoming})[table]})
                    commit({**tables, table:list(merged.values())})
                    notice = f"Processed {len(incoming)} uploaded rows and rebuilt the graph."
                elif page == "data" and action == "resolve":
                    commit(tables)
                    notice = "Identity resolution reran on the working copy."
                elif page == "privacy" and action == "locate":
                    session["deletion_ids"] = [r["id"] for r in locate(form.get("person", ""))]
                elif page == "privacy" and action == "delete":
                    account_ids = set(session.get("deletion_ids", []))
                    matched = [r for r in tables["accounts"] if r["id"] in account_ids and
                               any(r[field] for field in ACCOUNT_FIELDS)]
                    if not matched or not form.get("confirm"):
                        raise ValueError("Locate a contact and confirm deletion first.")
                    account_ids = {r["id"] for r in matched}
                    numbers = {phone(r["phone"]) for r in matched if phone(r["phone"])}
                    replacement = dict(tables)
                    replacement["accounts"] = [
                        dict(r, **dict.fromkeys([*ACCOUNT_FIELDS, "email_domain"], "")) if r["id"] in account_ids else r
                        for r in tables["accounts"]]
                    replacement["sessions"] = [
                        dict(r, ip="", user_agent="", device="") if r["account_ref"] in account_ids else r
                        for r in tables["sessions"]]
                    replacement["company_records"] = [
                        dict(r, phone="") if phone(r["phone"]) in numbers else r
                        for r in tables["company_records"]]
                    # Rebuild the derived views before publishing the new working snapshot.
                    commit(replacement)
                    session.pop("deletion_ids", None)
                    notice = f"Removed personal fields for {len(account_ids)} record(s). Working views were rebuilt."
                else:
                    abort(405)
            except (ValueError, UnicodeError) as exc:
                error = str(exc)

        args = request.args
        account_ids = [key for key, d in graph.nodes(data=True) if d["kind"] == "Account"]
        counts = {state:sum(d["status"] == state for d in graph.graph["decisions"].values())
                  for state in ("Accepted", "Uncertain", "Rejected")}
        context = dict(page=page, counts=counts, account_count=len(account_ids),
                       node_count=len(graph), edge_count=graph.number_of_edges(),
                       inputs={k:len(v) for k,v in tables.items()}, sources=SOURCES,
                       latest=max((r.get("observed","") for k in UPLOADS for r in tables[k]), default="") or "Unknown",
                       as_of=AS_OF, report=baseline_report, error=error, notice=notice)
        if page in {"graph","accounts"}:
            query = args.get("q","").strip()[:160]
            start = perf_counter()
            results = search(graph,query) if query else []
            context.update(query=query, results=results, latency=(perf_counter()-start)*1000)
            key = args.get("account") or (results[0][0] if len(results) == 1 else "")
            if page == "graph" and not key and account_ids:
                key = account_ids[0]
            if key and key not in account_ids:
                abort(404)
            context.update(key=key, item=brief(graph,key) if key else None)
            if page == "graph":
                context["choices"] = [(k, brief(graph,k)["name"]) for k in account_ids]
                context["graph_data"] = graph_payload(graph, key)
        elif page == "audit":
            state = args.get("state","")
            try:
                offset = max(0, int(args.get("offset", 0)))
            except ValueError:
                offset = 0
            entries = [(a,b,d) for (a,b),d in graph.graph["decisions"].items() if not state or d["status"] == state]
            pair = args.get("pair","")
            selected = next(((a,b,d) for a,b,d in entries if pair == f"{a}|{b}"), None)
            context.update(state=state, offset=offset, has_next=offset+40<len(entries), entries=entries[offset:offset+40],
                           selected=selected, weights=WEIGHTS,
                           raw=[public_row(graph.nodes["R:"+k]["row"]) for k in selected[:2]] if selected else [],
                           unresolved=[d["row"]["id"] for k,d in graph.nodes(data=True)
                                       if d["kind"] == "Session" and not any(e["kind"] == "HAS_SESSION" for _,_,e in graph.in_edges(k,data=True))])
        elif page == "data":
            table = args.get("table","accounts")
            table = table if table in UPLOADS else "accounts"
            context.update(table=table, choices=sorted(UPLOADS),
                           rows=[public_row(r) for r in tables[table][:12]],
                           missing={k:sum(not r[k] for r in tables[table]) for k in tables[table][0]} if tables[table] else {},
                           source_counts=dict(sorted(Counter(labels.values()).items())))
        elif page == "territory":
            query = args.get("q","").strip()[:160]
            rank = args.get("rank", "value")
            results = territory(graph, query)
            if rank == "recency":
                results.sort(key=lambda pair: pair[1]["orders"][0]["order_date"]
                             if pair[1]["orders"] else "", reverse=True)
            context.update(query=query, results=results, rank=rank)
        elif page == "privacy":
            context["matches"] = session.get("deletion_ids", []) if form.get("action") == "locate" else []
        return render_template("index.html", **context), 400 if error else 200

    return app


def public_row(row):
    sensitive = {"contact", "email", "phone", "ip", "user_agent", "device"}
    return {key: ("Masked" if value and key in sensitive else value) for key, value in row.items()}


def graph_payload(graph, key):
    if not key:
        return {"nodes": [], "edges": []}
    distances = nx.single_source_shortest_path_length(graph.to_undirected(as_view=True), key, cutoff=2)
    nodes = [dict(id=n, kind=graph.nodes[n]["kind"], label=graph.nodes[n]["label"],
                  evidence=public_row(graph.nodes[n].get("row", {})), depth=distances[n])
             for n in sorted(distances, key=lambda n: (distances[n], n))]
    edges = [dict(d, **{"from": a, "to": b}) for a, b, d in graph.subgraph(distances).edges(data=True)]
    return dict(nodes=nodes, edges=edges)


if __name__ == "__main__":
    create_app().run(host=os.environ.get("RIZEN_HOST","127.0.0.1"), port=int(os.environ.get("RIZEN_PORT","5050")))
