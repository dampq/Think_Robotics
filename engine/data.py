"""Synthetic inputs and strict CSV adapters."""
import csv
import io
import random
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AS_OF = date(2026, 12, 4)
SCHEMAS = {
    "accounts": "id typed_name contact email email_domain phone gstin billing_address shipping_address pin source observed",
    "orders": "id account_ref order_date sku hsn quantity unit_price total invoice_gstin billing_address shipping_address billing_pin shipping_pin",
    "sessions": "id account_ref pages category terms cart event_date seconds ip device user_agent",
    "company_records": "id registered_name aliases gstin domain phone industry registered_office pin source origin excerpt observed verified reliability",
    "external_signals": "id record kind project category source origin event_date observed verified excerpt reliability expires",
    "product_catalog": "id product_name category hsn",
    "ground_truth": "id entity split difficulty",
}
SOURCES = {
    "Checkout": ("First-party transaction", "Operational identity and order links"),
    "Field sales": ("First-party CRM", "Contact and shipping information"),
    "Simulated registry": ("External company filing", "Registered identity and office"),
    "Simulated website": ("External company website", "Business activity and locations"),
    "Simulated directory": ("External directory", "Lower-weight historical business claims"),
}
ACCOUNT_FIELDS = ["contact", "email", "phone"]


def generate():
    rng = random.Random(2601)
    tables = {name: [] for name in SCHEMAS}

    def add(table, *values):
        tables[table].append(dict(zip(SCHEMAS[table].split(), map(str, values), strict=True)))

    products = [
        ("MD-24", "24 V motor driver", "Motion control", "850440"),
        ("MC-32", "Embedded controller", "Microcontrollers", "854231"),
        ("LD-360", "360° LiDAR module", "LiDAR", "901580"),
        ("SR-10", "Industrial proximity sensor", "Robotics sensors", "903180"),
        ("SV-20", "Digital servo motor", "Motion control", "850110"),
        ("PLC-8", "Compact industrial controller", "Industrial controllers", "853710"),
        ("FC-7", "Drone flight controller", "Flight controllers", "853710"),
        ("GPS-8", "Positioning module", "GPS", "852691"),
        ("DR-9", "Drone propulsion kit", "Drone components", "850110"),
        ("PR-4", "Hardened printer nozzle", "3D printing", "847790"),
        ("EL-6", "Power distribution board", "Electronics", "853710"),
    ]
    for product in products:
        add("product_catalog", *product)

    names = ["Vayu Robotics", "Vayu Robotic Systems", "Saarthi Drones", "Arka Printworks",
             "Navika Motion", "Kaveri Controls", "Aster Forge", "Reva Circuits",
             "Vyoma Sensors", "Neela Automation", "Indra Drives", "Mitra Fabrication",
             "Uday Robotics", "Tarang Labs", "Nila Makers", "Aroha Systems",
             "Bela Precision", "Sutra Industrial", "Nava Electronics", "Gati Instruments",
             "Ahan Dynamics", "Veda Prototyping", "Setu Controls", "Ojas Mobility",
             "Yukti Devices", "Dhara Automation", "Parva Robotics", "Ira Components",
             "Nirva Sensors", "Ritu Printworks", "Tara Vision", "Ambar Avionics",
             "Vistara Mechanisms", "Kosha Electronics", "Anila Motion", "Disha Aeroworks"]
    cities = [("Bengaluru", "560058"), ("Pune", "411026"), ("Hyderabad", "500055")]
    industries = ["Warehouse automation", "Industrial automation", "Drone manufacturing", "Additive manufacturing"]
    for i, name in enumerate(names):
        city, pin = cities[0 if i < 2 else i % 3]
        billing = f"Unit {10 + i}, Pioneer Industrial Estate, {city}"
        shipping = f"Dock {i + 1}, Meridian Logistics Park, {city}"
        domain = "vayu-group.example" if i < 2 else f"firm{i}.example"
        gstin = f"29ZZZZZ{i:04d}Z1ZZ"
        phone = f"000000{i:04d}"
        ip = f"192.0.2.{11 if i < 2 else i + 11}"
        split = "demo" if i < 4 else "evaluation"
        alternate = {0: "Vayu Robo", 2: "Sarathi Drones", 5: "Kavrei Controls"}.get(i, name.upper())
        variants = [name + (" Ltd" if i == 3 else " Pvt Ltd"),
                    name + (" Limited" if i == 3 else " Private Limited"), alternate]
        for j, typed in enumerate(variants if i < 34 else []):
            key = f"A{i:02}-{j}"
            mail = f"synthetic-{i}-{j}@{domain}" if j < 2 else f"synthetic-{i}-{j}@gmail.com"
            weak = j == 2 and i % 9 == 6
            shown_name = f"{name.split()[0]} Lab" if weak else typed
            add("accounts", key, shown_name, f"Demo Contact {i+1}.{j+1}", mail, mail.split("@")[1],
                "" if weak or (j == 2 and i % 5 == 4) else phone,
                gstin if j == 0 else "", "" if weak else billing,
                shipping if j == 2 and not weak else "", "" if weak else
                (pin[:-1] + "9" if j == 2 and i == 2 else pin),
                "Checkout" if j == 0 else "Field sales", "2026-11-21")
            add("ground_truth", key, i, split, ["registration", "legal suffix", "alias / missing identifiers"][j])
        ext = f"C{i:02}"
        industry = industries[i % 4]
        add("company_records", ext, name + " Private Limited", alternate, gstin,
            domain, phone, industry, billing, pin, "Simulated registry",
            f"filing-{i}", f"Synthetic filing describes {industry.lower()}.", "2026-10-14", "2026-11-20", ".86")
        add("ground_truth", ext, i, split, "external registration")
        if i < 4:
            add("company_records", ext+"W", name, alternate, gstin, domain, phone, industry, billing,
                pin, "Simulated website", f"site-{i}", f"Synthetic website lists {industry.lower()}.",
                "2026-11-24", "2026-11-24", ".62")
            add("ground_truth", ext+"W", i, split, "independent external claim")
        if i == 0:
            for suffix, label, origin, weight, day in [
                ("D", "Simulated directory", "old-directory-0", ".42", "2024-01-10"),
                ("M", "Simulated website", "old-directory-0", ".62", "2024-01-10"),
            ]:
                add("company_records", ext+suffix, name, alternate, gstin, domain, phone, "Electronics distribution",
                    billing, pin, label, origin, "Synthetic directory reprint.",
                    day, day, weight)
                add("ground_truth", ext+suffix, i, split, "copied conflicting claim")
        if i < 34:
            for j, product in enumerate(products[:2] if not i else rng.sample(products, 2)):
                quantity, price = (4 + j, 3200 + j * 500) if not i else (rng.randint(2, 20), rng.randrange(900, 7000, 100))
                add("orders", f"O{i:02}-{j}", f"A{i:02}-{j}", f"2026-{9+j:02}-18",
                    product[0], product[3], quantity, price, quantity*price, gstin if j == 0 else "", billing, shipping, pin, pin)
            browse = products[2] if not i else products[(i+2) % len(products)]
            add("sessions", f"S{i:02}", f"A{i:02}-0", f"/products/{browse[0]}", browse[2],
                browse[1], "added" if not i else "", "2026-11-28", 90+i, ip, "mobile", "Synthetic Mobile")
        if i % 3 == 0 or i >= 34:
            kind = ["Tender", "Hiring", "Import", "Product launch", "Expansion"][i % 5]
            category = "LiDAR" if not i else products[i % len(products)][2]
            project = "Warehouse navigation pilot" if not i else f"{category} integration program"
            add("external_signals", f"X{i:02}", ext, kind, project, category,
                f"Simulated {kind.lower()} feed", f"notice-{i}", "2026-11-10", "2026-11-18",
                "2026-11-20", f"Synthetic notice mentions {category} for the {project.lower()}.",
                ".76", "2027-02-01")
    add("sessions", "S-ANON", "", "/products/FC-7", "Flight controllers", "", "", "2026-11-29",
        73, "192.0.2.11", "desktop", "Synthetic Desktop")
    add("external_signals", "X-OLD", "C00", "Tender", "Legacy aerial mapping project", "GPS",
        "Simulated tender archive", "archive-0", "2023-03-04", "2023-03-08", "2023-03-08",
        "Synthetic archived award mentions GPS modules.", ".7", "2024-01-01")
    return tables


def parse_csv(name, value):
    reader = csv.DictReader(io.StringIO(value))
    fields = SCHEMAS[name].split()
    if reader.fieldnames != fields:
        raise ValueError("Expected columns: " + ", ".join(fields))
    rows = []
    for line, row in enumerate(reader, 2):
        if None in row or any(value is None for value in row.values()):
            raise ValueError(f"Line {line} has an incorrect column count.")
        row = {key: value.strip() for key, value in row.items()}
        if not row["id"]:
            raise ValueError(f"Line {line} needs a record ID.")
        rows.append(row)
    return rows


def load(directory=ROOT / "data"):
    return {key: parse_csv(key, (directory / f"{key}.csv").read_text(encoding="utf-8-sig"))
            for key in SCHEMAS}


def write_csvs(directory, tables):
    directory.mkdir(parents=True, exist_ok=True)
    for name, fields in SCHEMAS.items():
        with (directory / f"{name}.csv").open("w", encoding="utf-8", newline="") as output:
            writer = csv.DictWriter(output, fields.split(), lineterminator="\n")
            writer.writeheader()
            writer.writerows(tables[name])


if __name__ == "__main__":
    write_csvs(ROOT / "data", generate())
