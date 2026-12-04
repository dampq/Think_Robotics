"""Conservative identity resolution with complete-link cluster checks."""
import re
import unicodedata
from itertools import combinations
from rapidfuzz.fuzz import ratio

WEIGHTS = {"identifier": 85, "name": 32, "near_name": 16, "phone": 33,
           "domain": 16, "address": 23, "pin": 4, "shared_ip": 0}
ACCEPT, REVIEW = 76, 40
GENERIC = {"gmail.com", "outlook.com", "yahoo.com", "hotmail.com", "rediffmail.com"}


def normalize(value):
    value = unicodedata.normalize("NFKD", value.casefold())
    return " ".join(re.findall(r"[^\W_]+", "".join(c for c in value if not unicodedata.combining(c))))


def company(value):
    return re.sub(r"(?:\s+(?:private limited|pvt ltd|limited|ltd|llp))+$", "", normalize(value))


def digits(value):
    return re.sub(r"\D", "", value)


def phone(value):
    value = digits(value)
    return value[2:] if len(value) == 12 and value.startswith("91") else value if len(value) == 10 else ""


def identifier(value):
    value = re.sub(r"\s+", "", value).upper()
    return value if re.fullmatch(r"[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][A-Z0-9]{3}", value) else ""


def pin(value):
    value = digits(value)
    return value if len(value) == 6 else ""


def profile(row, ips):
    domain = row.get("domain") or row.get("email_domain") or row.get("email", "").rpartition("@")[2]
    domain = domain.strip().lower().rstrip(".")
    return {"name": company(row.get("typed_name") or row.get("registered_name", "")),
            "aliases": {company(v) for v in row.get("aliases", "").split("|") if company(v)},
            "identifier": identifier(row.get("gstin", "")), "phone": phone(row.get("phone", "")),
            "domain": domain if domain not in GENERIC else "",
            "address": normalize(row.get("billing_address") or row.get("registered_office", "")),
            "pin": pin(row.get("pin", "")), "ips": ips.get(row["id"], set())}


def compare(a, b):
    signals, conflicts = {}, []
    missing = [key for key in ("name", "identifier", "phone", "domain", "address", "pin")
               if not a[key] or not b[key]]
    for key in ("identifier", "phone", "domain", "address", "pin"):
        if a[key] and a[key] == b[key]:
            signals[key] = WEIGHTS[key]
    if a["ips"] & b["ips"]:
        signals["shared_ip"] = 0
    if "name" not in missing:
        if a["name"] == b["name"] or a["name"] in b["aliases"] or b["name"] in a["aliases"]:
            signals["name"] = WEIGHTS["name"]
        elif ratio(a["name"], b["name"]) >= 76:
            signals["near_name"] = WEIGHTS["near_name"]
    if "identifier" not in missing and a["identifier"] != b["identifier"]:
        conflicts.append("Different registrations require verification, including possible cross-state registrations.")
    if "pin" not in missing and a["pin"] != b["pin"]:
        conflicts.append("PIN claims differ. Verify the address before correcting either value.")
    if "address" not in missing and a["address"] != b["address"]:
        conflicts.append("Addresses differ. One business may have multiple locations.")
    score = min(100, sum(signals.values()))
    strong_conflict = bool(conflicts and "identifier" not in missing and "identifier" not in signals)
    if strong_conflict:
        status, reason = "Rejected", "Registration conflict blocks automatic merging."
    elif score >= ACCEPT and ("identifier" in signals or
                              {"phone", "address"} <= signals.keys() and
                              ({"name", "near_name", "pin"} & signals.keys())):
        status, reason = "Accepted", "The registration matches or multiple identity attributes agree."
    elif score >= REVIEW:
        status, reason = "Uncertain", "Verify independent identity evidence before merging."
    else:
        status, reason = "Rejected", "Available evidence is too weak to link these records."
    return dict(status=status, reason=reason, score=score, signals=signals, missing=missing, conflicts=conflicts)


def resolve(tables):
    records = {r["id"]: r for table in ("accounts", "company_records") for r in tables[table]}
    ips = {}
    for session in tables["sessions"]:
        if session["ip"]:
            ips.setdefault(session["account_ref"], set()).add(session["ip"])
    profiles = {key: profile(row, ips) for key, row in records.items()}
    groups = {key: {key} for key in records}
    decisions = {}
    for left, right in combinations(sorted(records), 2):
        result = compare(profiles[left], profiles[right])
        if result["signals"]:
            decisions[left, right] = result
    for (left, right), decision in sorted(decisions.items(), key=lambda pair: -pair[1]["score"]):
        if decision["status"] != "Accepted" or groups[left] is groups[right]:
            continue
        if any(decisions.get(tuple(sorted((a, b))), {}).get("status") != "Accepted"
               for a in groups[left] for b in groups[right]):
            decision.update(status="Uncertain", reason="At least one cross-cluster record pair lacks sufficient consistent evidence.")
            continue
        merged = groups[left] | groups[right]
        for key in merged:
            groups[key] = merged
    return records, {key: min(group) for key, group in groups.items()}, decisions


def evaluate(tables, membership, decisions, split="evaluation"):
    labels = {row["id"]: row["entity"] for row in tables["ground_truth"]
              if row["split"] == split and row["id"] in membership}
    cluster = dict(tp=0, fp=0, fn=0, tn=0)
    direct = dict(cluster)
    failures = []
    for a, b in combinations(sorted(labels), 2):
        actual = labels[a] == labels[b]
        decision = decisions.get((a, b), {})
        for counts, predicted in ((cluster, membership[a] == membership[b]),
                                  (direct, decision.get("status") == "Accepted")):
            counts[("t" if predicted == actual else "f") + ("p" if predicted else "n")] += 1
        if actual != (membership[a] == membership[b]) and len(failures) < 10:
            failures.append(dict(left=a, right=b, expected="same" if actual else "different",
                                 explanation=decision.get("reason", "No shared candidate evidence.")))
    for counts in (cluster, direct):
        tp, fp, fn, tn = (counts[k] for k in ("tp", "fp", "fn", "tn"))
        for name, numerator, denominator in [
            ("precision", tp, tp+fp), ("recall", tp, tp+fn), ("f1", 2*tp, 2*tp+fp+fn),
            ("false_merge_rate", fp, tp+fp), ("false_positive_rate", fp, fp+tn),
        ]:
            counts[name] = numerator / denominator if denominator else None
    return dict(split=split, labelled_records=len(labels), cluster=cluster, direct=direct, failures=failures)
