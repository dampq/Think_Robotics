"""Shared account graph, provenance queries, and sales rules."""
from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal, InvalidOperation
import re
import networkx as nx
from .resolution import company, identifier, phone, profile, resolve

AS_OF = date(2026, 12, 4)
UNKNOWN = "Unknown"


def validate(tables):
    unique = {}
    for table, rows in tables.items():
        by_id = {}
        for row in rows:
            key = row["id"]
            if key in by_id and by_id[key] != row:
                raise ValueError(f"{table}: conflicting duplicate ID {key}.")
            for field, value in row.items():
                try:
                    if field in {"observed", "verified", "event_date", "expires", "order_date"} and value:
                        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
                            raise ValueError()
                        date.fromisoformat(value)
                    if field in {"total", "quantity", "unit_price", "reliability"}:
                        number = Decimal(value)
                        limit = 1 if field == "reliability" else 10**12
                        if not number.is_finite() or not 0 <= number <= limit:
                            raise ValueError()
                except (InvalidOperation, ValueError):
                    raise ValueError(f"{table}: invalid {field} on {key}.") from None
            by_id[key] = row
        unique[table] = list(by_id.values())
    identity = {r["id"] for r in unique["accounts"]}
    external = {r["id"] for r in unique["company_records"]}
    if identity & external:
        raise ValueError("Account and external record IDs must be distinct.")
    if any(r["account_ref"] not in identity for r in unique["orders"]):
        raise ValueError("Every order needs a known account record.")
    if any(r["record"] not in external for r in unique["external_signals"]):
        raise ValueError("Every external signal needs a known company record.")
    products = {r["id"] for r in unique["product_catalog"]}
    if any(r["sku"] not in products for r in unique["orders"]):
        raise ValueError("Every order needs a known SKU.")
    return unique


def build(tables):
    tables = validate(tables)
    records, membership, decisions = resolve(tables)
    g = nx.MultiDiGraph()

    def node(key, kind, label, **attributes):
        g.add_node(key, kind=kind, label=label, **attributes)
        return key

    def link(a, b, kind, **attributes):
        g.add_edge(a, b, kind=kind, **attributes)

    def location(parent, address, pin, relation):
        if address:
            key = node(f"L:{address}:{pin}", "Location", address, pin=pin)
            link(parent, key, relation)

    for key, row in records.items():
        label = row.get("registered_name") or row.get("typed_name") or UNKNOWN
        account = "K:" + membership[key]
        if account not in g:
            node(account, "Account", label)
        raw = node("R:" + key, "External record" if "registered_name" in row else "Raw record", label, row=row)
        link(raw, account, "RESOLVED_TO")
        location(raw, row.get("registered_office") or row.get("billing_address"), row.get("pin"), "HAS_LOCATION")
        location(raw, row.get("shipping_address"), row.get("pin"), "SHIPPED_TO")
        if any(row.get(field) for field in ("contact", "email", "phone")) and "typed_name" in row:
            person = node("P:" + key, "Contact", f"Contact on {key}")
            link(account, person, "HAS_CONTACT", source=raw)
            link(person, raw, "SUPPORTED_BY")

    for (left, right), decision in decisions.items():
        if decision["status"] == "Uncertain" or decision["conflicts"] and decision["score"] >= 30:
            link("R:"+left, "R:"+right, "POSSIBLE_MATCH" if decision["status"] == "Uncertain" else "CONTRADICTED_BY",
                 status=decision["status"], confidence=decision["score"])

    for row in tables["product_catalog"]:
        sku = node("I:" + row["id"], "Product", row["product_name"], row=row)
        category = node("T:" + row["category"], "Category", row["category"])
        link(sku, category, "IN_CATEGORY")
    for row in tables["orders"]:
        order = node("O:" + row["id"], "Order", row["id"], row=row)
        link("K:" + membership[row["account_ref"]], order, "PLACED_ORDER")
        link(order, "R:" + row["account_ref"], "SUPPORTED_BY")
        link(order, "I:" + row["sku"], "CONTAINS_PRODUCT")
        location(order, row["billing_address"], row["billing_pin"], "BILLED_TO")
        location(order, row["shipping_address"], row["shipping_pin"], "SHIPPED_TO")

    for row in tables["sessions"]:
        session = node("S:" + row["id"], "Session", row["id"], row=row)
        if row["device"]:
            device = node("D:" + row["id"], "Device", row["device"])
            link(session, device, "USED_DEVICE")
        owner = membership.get(row["account_ref"])
        if owner:
            link("K:" + owner, session, "HAS_SESSION")
        category = node("T:"+row["category"], "Category", row["category"]) if row["category"] else None
        if category:
            link(session, category, "SEARCHED_CATEGORY")
        for page in row["pages"].split("|"):
            sku = "I:" + page.removeprefix("/products/")
            if page.startswith("/products/") and sku in g:
                link(session, sku, "VIEWED_PRODUCT")
    for row in tables["external_signals"]:
        signal = node("X:" + row["id"], "Signal", row["project"], row=row)
        link("K:" + membership[row["record"]], signal, "HAS_EXTERNAL_SIGNAL")
        link(signal, "R:" + row["record"], "SUPPORTED_BY")

    g.graph.update(decisions=decisions)
    return g, membership, decisions


def related(g, key, relation, incoming=False):
    edges = g.in_edges(key, data=True) if incoming else g.out_edges(key, data=True)
    return list(dict.fromkeys((left if incoming else right)
                              for left, right, edge in edges if edge["kind"] == relation))


def records_for(g, key):
    return [g.nodes[n]["row"] for n in related(g, key, "RESOLVED_TO", incoming=True)]


def account_name(records):
    ranked = sorted(records, key=lambda r: (r.get("source") != "Simulated registry", not r.get("gstin"), r["id"]))
    return next((r.get("registered_name") or r.get("typed_name") for r in ranked
                 if r.get("registered_name") or r.get("typed_name")), UNKNOWN)


def search(g, query):
    query = query.strip()
    if not query:
        return []
    term, number, gstin = company(query), phone(query), identifier(query)
    results = []
    for key, data in g.nodes(data=True):
        if data["kind"] != "Account":
            continue
        records = records_for(g, key)
        for row in records:
            p = profile(row, {})
            if ((number and p["phone"] == number) or (gstin and p["identifier"] == gstin) or
                ("@" in query or "." in query) and p["domain"] == query.lower().rsplit("@", 1)[-1] or
                not (number or gstin) and term and any(term in name for name in {p["name"], *p["aliases"]})):
                results.append((key, account_name(records)))
                break
    return sorted(results, key=lambda item: (item[1], item[0]))


def freshness(value, expires=""):
    if expires and date.fromisoformat(expires) < AS_OF:
        return "Stale"
    if not value:
        return UNKNOWN
    return "Stale" if (AS_OF - date.fromisoformat(value)).days > 365 else "Current"


def industry_claims(records):
    values = defaultdict(list)
    for row in records:
        if row.get("industry"):
            values[row["industry"]].append(row)
    claims = []
    for value, sources in values.items():
        distinct = {}
        for row in sources:
            origin = row["origin"] or row["id"]
            weight = float(row["reliability"]) * (.35 if freshness(row["verified"]) == "Stale" else 1)
            # Keep one weight per underlying publication group.
            distinct[origin] = max(weight, distinct.get(origin, 0))
        weight = min(.95, max(distinct.values()) + .08 * (len(distinct) - 1))
        status = ("Conflicting" if len(values) > 1 else "Strongly supported"
                  if weight >= .75 else "Weakly supported")
        claims.append(dict(value=value, sources=sources, weight=weight, independent=len(distinct), status=status))
    return sorted(claims, key=lambda c: -c["weight"])


def brief(g, key):
    rows = records_for(g, key)
    orders = sorted((g.nodes[n]["row"] for n in related(g,key,"PLACED_ORDER")),
                    key=lambda r: r["order_date"], reverse=True)
    sessions = sorted((g.nodes[n]["row"] for n in related(g,key,"HAS_SESSION")),
                      key=lambda r: r["event_date"], reverse=True)
    signals = [dict(g.nodes[n]["row"], freshness=freshness(g.nodes[n]["row"]["verified"],
                                                          g.nodes[n]["row"]["expires"]))
               for n in related(g,key,"HAS_EXTERNAL_SIGNAL")]
    claims = industry_claims(rows)
    pairs = [decision for (a,b), decision in g.graph["decisions"].items()
             if a in {r["id"] for r in rows} and b in {r["id"] for r in rows}]
    names = {r.get("typed_name") or r.get("registered_name") for r in rows}
    names.update(alias for r in rows for alias in r.get("aliases","").split("|"))
    contacts = []
    for r in rows:
        if r.get("contact") or r.get("email") or r.get("phone"):
            first = (r.get("contact") or UNKNOWN).split()[0]
            email = r.get("email","")
            number = phone(r.get("phone",""))
            contacts.append((first + " •••", "•••@" + email.split("@")[-1] if "@" in email else UNKNOWN,
                             "••••••" + number[-4:] if number else UNKNOWN))
    order_products = Counter()
    for order in orders:
        order_products[g.nodes["I:"+order["sku"]]["label"]] += int(Decimal(order["quantity"]))
    locations = sorted({(edge["kind"].replace("_", " ").title(), g.nodes[to]["label"], g.nodes[to]["pin"])
                        for source in [*["R:"+row["id"] for row in rows], *["O:"+r["id"] for r in orders]]
                        for _, to, edge in g.out_edges(source, data=True) if g.nodes[to]["kind"] == "Location"})
    return dict(name=account_name(rows), aliases=sorted(names-{None,"",account_name(rows)}),
                rows=rows, orders=orders, sessions=sessions, signals=signals, claims=claims,
                contacts=contacts, products=order_products.most_common(), locations=locations,
                total=sum((Decimal(r["total"]) for r in orders), Decimal(0)),
                confidence=min((d["score"] for d in pairs if d["status"] == "Accepted"), default=None),
                updated=max([r.get("observed","") for r in rows] +
                            [r["observed"] for r in signals] + [r["event_date"] for r in sessions], default="") or UNKNOWN,
                conflicts=sorted({c for d in pairs for c in d["conflicts"]}),
                missing=[label for label, present in [("Industry", claims), ("Contacts", contacts), ("Orders", orders),
                     ("Browsing", sessions), ("Projects", signals), ("Locations", locations),
                     ("GSTIN", any(identifier(r.get("gstin","")) for r in rows))] if not present],
                recommendation=recommend(g, orders, sessions, signals))


def recommend(g, orders, sessions, signals):
    recent = [r for r in sessions if r["event_date"] and
              0 <= (AS_OF-date.fromisoformat(r["event_date"])).days <= 90 and r["category"]]
    if not recent:
        return dict(title="Confirm their next project", strength="Insufficient evidence",
                    action="Ask what they are building and which components are still open for selection.", evidence=[])
    categories = sorted({r["category"] for r in recent})
    category = max(categories, key=lambda c: sum(r["category"] == c for r in recent) +
                   2 * any(x["category"] == c and x["freshness"] == "Current" for x in signals))
    browse = [r for r in recent if r["category"] == category]
    projects = [r for r in signals if r["category"] == category and r["freshness"] == "Current"]
    evidence = [("Browsing", r["id"], r["event_date"], r["terms"] or r["category"]) for r in browse]
    evidence += [(r["source"], r["id"], r["verified"], r["excerpt"]) for r in projects]
    if orders:
        latest = orders[0]
        evidence.append(("Order context", latest["id"], latest["order_date"],
                         g.nodes["I:"+latest["sku"]]["label"]))
    return dict(title="Discuss " + category, strength="Corroborated interest" if projects else "Browsing signal",
                action=f"Ask about {category.lower()} requirements, integration constraints and timing before quoting.",
                uncertainty="Buying intent, budget, and product compatibility require confirmation.",
                evidence=evidence)


def territory(g, query):
    needle = query.strip().lower()
    if not needle:
        return []
    result = []
    for key, data in g.nodes(data=True):
        if data["kind"] != "Account":
            continue
        item = brief(g, key)
        categories = {g.nodes["I:"+r["sku"]]["row"]["category"] for r in item["orders"]}
        values = [value for _, address, pin in item["locations"] for value in (address, pin)]
        values += [fact["value"] for fact in item["claims"]] + list(categories)
        match = re.fullmatch(r"(\d{6})\s*-\s*(\d{6})", needle)
        if any(needle in val.lower() or (match and val.isdecimal() and match[1] <= val <= match[2]) for val in values):
            result.append((key,item))
    return sorted(result, key=lambda pair: -pair[1]["total"])
