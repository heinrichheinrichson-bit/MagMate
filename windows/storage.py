"""Local inventory and booking storage for MagMate Windows."""
from calendar import monthrange
from contextlib import closing, contextmanager
from datetime import date, datetime, time
from pathlib import Path
import json
import re
import sqlite3
from uuid import uuid4

from calendar_rules import RECURRENCES, occurs_on

PURCHASE_TABLE = """CREATE TABLE IF NOT EXISTS purchase (
    id INTEGER PRIMARY KEY,
    variant_id INTEGER REFERENCES variant(id),
    item_text TEXT,
    supplier TEXT NOT NULL,
    reference TEXT NOT NULL,
    ordered_at TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK(quantity > 0),
    received INTEGER NOT NULL DEFAULT 0 CHECK(received BETWEEN 0 AND quantity),
    cancelled INTEGER NOT NULL DEFAULT 0 CHECK(cancelled IN (0,1)),
    CHECK ((variant_id IS NULL AND item_text IS NOT NULL) OR
           (variant_id IS NOT NULL AND item_text IS NULL))
)"""
PURCHASE_INDEX = "CREATE INDEX IF NOT EXISTS purchase_open_by_variant ON purchase(variant_id) WHERE cancelled=0;"

SCHEMA = """
CREATE TABLE IF NOT EXISTS product (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL COLLATE NOCASE,
    category TEXT NOT NULL COLLATE NOCASE,
    UNIQUE(name, category)
);
CREATE TABLE IF NOT EXISTS variant (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id INTEGER NOT NULL REFERENCES product(id),
    label TEXT NOT NULL COLLATE NOCASE,
    shelf TEXT NOT NULL,
    code TEXT NOT NULL UNIQUE,
    quantity INTEGER NOT NULL CHECK(quantity >= 0),
    threshold INTEGER NOT NULL CHECK(threshold >= 0),
    target INTEGER NOT NULL CHECK(target > threshold),
    archived INTEGER NOT NULL DEFAULT 0,
    UNIQUE(product_id, label)
);
CREATE TABLE IF NOT EXISTS movement (
    id INTEGER PRIMARY KEY,
    variant_id INTEGER NOT NULL REFERENCES variant(id),
    at TEXT NOT NULL, kind TEXT NOT NULL, amount INTEGER NOT NULL,
    balance INTEGER NOT NULL, note TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS place (
    id INTEGER PRIMARY KEY,
    code TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    hall TEXT NOT NULL,
    role TEXT NOT NULL CHECK(role IN ('Hauptlager', 'Ausgabeplatz'))
);
CREATE TABLE IF NOT EXISTS placement (
    variant_id INTEGER NOT NULL REFERENCES variant(id),
    place_id INTEGER NOT NULL REFERENCES place(id),
    quantity INTEGER NOT NULL CHECK(quantity >= 0),
    threshold INTEGER CHECK(threshold >= 0),
    target INTEGER,
    CHECK ((threshold IS NULL AND target IS NULL) OR (threshold IS NOT NULL AND target IS NOT NULL AND target > threshold)),
    PRIMARY KEY (variant_id, place_id)
);
CREATE TABLE IF NOT EXISTS movement_place (
    movement_id INTEGER PRIMARY KEY REFERENCES movement(id),
    route TEXT NOT NULL
);
""" + PURCHASE_TABLE + ";" + PURCHASE_INDEX + """
CREATE TABLE IF NOT EXISTS workplace (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL COLLATE NOCASE,
    area TEXT NOT NULL COLLATE NOCASE,
    demo INTEGER NOT NULL DEFAULT 0 CHECK (demo IN (0,1))
);
CREATE TABLE IF NOT EXISTS workplace_product (
    workplace_id INTEGER NOT NULL REFERENCES workplace(id) ON DELETE CASCADE,
    product_id INTEGER NOT NULL REFERENCES product(id),
    issue INTEGER NOT NULL CHECK(issue IN (0,1)),
    wear INTEGER NOT NULL CHECK(wear IN (0,1)),
    CHECK(issue OR wear),
    PRIMARY KEY (workplace_id, product_id)
);
CREATE TABLE IF NOT EXISTS supply_request (
    id INTEGER PRIMARY KEY,
    variant_id INTEGER NOT NULL REFERENCES variant(id),
    recipient TEXT NOT NULL,
    note TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK(quantity > 0),
    ready INTEGER NOT NULL DEFAULT 0 CHECK(ready >= 0),
    issued INTEGER NOT NULL DEFAULT 0 CHECK(issued >= 0),
    cancelled INTEGER NOT NULL DEFAULT 0 CHECK(cancelled >= 0),
    CHECK(ready + issued + cancelled <= quantity)
);
CREATE TABLE IF NOT EXISTS supply_plan (
    request_id INTEGER NOT NULL REFERENCES supply_request(id),
    place_id INTEGER NOT NULL REFERENCES place(id),
    quantity INTEGER NOT NULL CHECK(quantity > 0),
    PRIMARY KEY(request_id,place_id)
);
CREATE TABLE IF NOT EXISTS supply_ready (
    request_id INTEGER NOT NULL REFERENCES supply_request(id),
    place_id INTEGER NOT NULL REFERENCES place(id),
    quantity INTEGER NOT NULL CHECK(quantity > 0),
    PRIMARY KEY(request_id,place_id)
);
CREATE TABLE IF NOT EXISTS memo (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS contact (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    company TEXT NOT NULL DEFAULT '',
    email TEXT NOT NULL DEFAULT '',
    phone TEXT NOT NULL DEFAULT '',
    note TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS calendar_event (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    day TEXT NOT NULL,
    time TEXT NOT NULL,
    note TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS calendar_event_day ON calendar_event(day,time);
CREATE TABLE IF NOT EXISTS waste_type (
    id INTEGER PRIMARY KEY, name TEXT NOT NULL COLLATE NOCASE UNIQUE
);
CREATE TABLE IF NOT EXISTS waste_pickup (
    event_id INTEGER PRIMARY KEY REFERENCES calendar_event(id) ON DELETE CASCADE,
    type_id INTEGER NOT NULL REFERENCES waste_type(id)
);
CREATE TABLE IF NOT EXISTS waste_replacement (
    id INTEGER PRIMARY KEY, name TEXT NOT NULL, quantity INTEGER NOT NULL CHECK(quantity > 0),
    note TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'Offen' CHECK(status IN ('Offen','Bestellt','Erledigt'))
);
CREATE TABLE IF NOT EXISTS calendar_recurrence (
    event_id INTEGER PRIMARY KEY REFERENCES calendar_event(id) ON DELETE CASCADE,
    rule TEXT NOT NULL
);
"""
SELECT = """SELECT variant.id, variant.product_id, variant.label, variant.code, variant.quantity,
            variant.threshold, variant.target, variant.archived, product.name, product.category,
            COALESCE((SELECT SUM(quantity-received) FROM purchase
                      WHERE variant_id=variant.id AND cancelled=0), 0) AS on_order,
            COALESCE((SELECT group_concat(place.code, ' · ') FROM placement
                      JOIN place ON place.id=placement.place_id
                      WHERE placement.variant_id=variant.id AND placement.quantity > 0),
                     (SELECT place.code FROM placement JOIN place ON place.id=placement.place_id
                      WHERE placement.variant_id=variant.id ORDER BY place.id LIMIT 1), '') AS shelf
            FROM variant JOIN product ON product.id=variant.product_id"""
MAX = 999999


def integer(value, label, minimum=0):
    try:
        number = int(value)
    except (ValueError, TypeError):
        raise ValueError(f"{label} muss eine ganze Zahl sein.") from None
    if not minimum <= number <= MAX:
        raise ValueError(f"{label} muss zwischen {minimum} und {MAX} liegen.")
    return number


def required(value, label):
    value = " ".join(value.split())
    if not value or len(value) > 100:
        raise ValueError(f"{label} muss 1 bis 100 Zeichen lang sein.")
    return value


def shelf_code(value):
    shelf = value.strip().upper()
    shelf = shelf.removeprefix("FACH-")
    if not re.fullmatch(r"[A-Z0-9]+(?:-[A-Z0-9]+)*", shelf) or len(shelf) > 20:
        raise ValueError("Für das Fach Buchstaben, Ziffern und Bindestriche verwenden, etwa B-04.")
    return "FACH-" + shelf


def place_title(name, hall):
    return f"{hall} · {name}" if hall else name


class Store:
    def __init__(self, path, demo_path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.executescript(SCHEMA)
            db.execute("BEGIN IMMEDIATE")
            if "item_text" not in {row["name"] for row in db.execute("PRAGMA table_info(purchase)")}:
                db.execute("ALTER TABLE purchase RENAME TO purchase_previous")
                db.execute(PURCHASE_TABLE)
                db.execute("""INSERT INTO purchase(id,variant_id,supplier,reference,ordered_at,quantity,received,cancelled)
                    SELECT id,variant_id,supplier,reference,ordered_at,quantity,received,cancelled FROM purchase_previous""")
                db.execute("DROP TABLE purchase_previous")
                db.execute(PURCHASE_INDEX)
            if db.execute("INSERT OR IGNORE INTO settings VALUES ('kontaktmuster_1')").rowcount:
                db.executemany("INSERT INTO contact(name,company,email,note) VALUES (?,?,?,?)", (
                    ("Musterkontakt · Arbeitskleidung", "Mustertextil", "service@mustertextil.example", "Beispiel für Größentausch und Nachbestellungen."),
                    ("Musterkontakt · Lieferdienst", "Musterlogistik", "dispo@musterlogistik.example", "Beispiel für Liefertermine und Rückfragen."),
                    ("Musterkontakt · Wäscherei", "Musterwäsche", "abholung@musterwaesche.example", "Beispiel für die wöchentliche Abholung."),
                ))
            fresh = db.execute("INSERT OR IGNORE INTO settings VALUES ('initialisiert')").rowcount
            if fresh:
                for group in json.loads(demo_path.read_text(encoding="utf-8")):
                    name, category, shelf, labels, quantities, threshold, target = group
                    product = self._product(db, name, category)
                    for index, (label, quantity) in enumerate(zip(labels, quantities), 1):
                        code = f"ART-{product:02}-{index:02}"
                        db.execute(
                            """INSERT INTO variant(product_id,label,shelf,code,quantity,threshold,target)
                               VALUES (?,?,?,?,?,?,?)""",
                            (product, label, shelf_code(shelf), code, quantity, threshold, target))
                        if quantity:
                            self._record(db, db.execute("SELECT last_insert_rowid()").fetchone()[0],
                                         "Anfangsbestand", quantity, quantity, "Demodaten", shelf_code(shelf))
            if db.execute("INSERT OR IGNORE INTO settings VALUES ('lagerplaetze-1.1')").rowcount:
                for item in db.execute("SELECT id,shelf,quantity FROM variant").fetchall():
                    place_id = self._default_place(db, item["shelf"])
                    db.execute("INSERT INTO placement(variant_id,place_id,quantity) VALUES (?,?,?)",
                               (item["id"], place_id, item["quantity"]))
                if fresh:
                    self._seed_output_place(db)

            if db.execute("INSERT OR IGNORE INTO settings VALUES ('arbeitsplatzprofile-1.4')").rowcount:
                self._seed_workplaces(db)

            if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='request'").fetchone():
                db.execute("""INSERT INTO supply_request SELECT id,variant_id,recipient,note,quantity,ready,issued,cancelled
                              FROM request""")
                db.execute("""INSERT INTO supply_plan SELECT id, place_id, quantity-ready-issued-cancelled FROM request
                              WHERE quantity>ready+issued+cancelled""")
                db.execute("INSERT INTO supply_ready SELECT id,place_id,ready FROM request WHERE ready>0")
                db.execute("DROP TABLE request")

    def _seed_workplaces(self, db):
        examples = [
            ("Muster-Ausgabe", "Demo · Halle 1", [
                ("ART-01-01", "Arbeitshose", 1, 0), ("ART-03-01", "Sicherheitsschuh", 1, 1)]),
            ("Muster-Werkstatt", "Demo · Halle 2", [
                ("ART-02-01", "Arbeitsjacke", 1, 0), ("ART-04-01", "Leichthelm", 0, 1)]),
        ]
        for name, area, assignments in examples:
            workplace_id = db.execute("INSERT INTO workplace(name,area,demo) VALUES (?,?,1)", (name, area)).lastrowid
            for code, expected_name, issue, wear in assignments:
                product = db.execute("""SELECT product.id FROM product
                                        JOIN variant ON variant.product_id=product.id
                                        WHERE variant.code=? AND product.name=?""", (code, expected_name)).fetchone()
                if product:
                    db.execute("INSERT INTO workplace_product VALUES (?,?,?,?)",
                               (workplace_id, product["id"], issue, wear))

    def _seed_output_place(self, db):
        place_id = db.execute("INSERT INTO place(code,name,hall,role) VALUES (?,?,?,?)",
                              ("FACH-H2-A01", "Ausgabe A01", "Halle 2", "Ausgabeplatz")).lastrowid
        examples = [
            ("ART-02-02", 1, 2, 4),
            ("ART-01-04", 2, None, None),
            ("ART-03-03", 2, None, None),
        ]
        for code, count, threshold, target in examples:
            item = db.execute("SELECT id,quantity,shelf FROM variant WHERE code=?", (code,)).fetchone()
            if item is None or item["quantity"] <= count:
                continue
            source_id = db.execute("SELECT id FROM place WHERE code=?", (item["shelf"],)).fetchone()[0]
            self._set_quantity(db, item["id"], source_id, item["quantity"] - count)
            db.execute("INSERT INTO placement(variant_id,place_id,quantity,threshold,target) VALUES (?,?,?,?,?)",
                       (item["id"], place_id, count, threshold, target))
            self._record(db, item["id"], "Umbuchung", count, item["quantity"], "Demodaten",
                         item["shelf"] + " → FACH-H2-A01")

    @contextmanager
    def connect(self, write=False):
        with closing(sqlite3.connect(self.path, timeout=10)) as db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys = ON")
            with db:
                if write:
                    db.execute("BEGIN IMMEDIATE")
                yield db

    def variants(self):
        with self.connect() as db:
            return list(db.execute(SELECT + " ORDER BY product.name, product.category, variant.label"))

    def one(self, row_id):
        with self.connect() as db:
            return db.execute(SELECT + " WHERE variant.id=?", (row_id,)).fetchone()

    def products(self):
        with self.connect() as db:
            return list(db.execute("SELECT * FROM product ORDER BY name, category"))

    def requests(self):
        with self.connect() as db:
            return list(db.execute("""SELECT r.*, product.name, variant.label, variant.code,
                                             r.quantity-r.ready-r.issued-r.cancelled AS pending,
                                             COALESCE((SELECT SUM(quantity) FROM supply_plan WHERE request_id=r.id),0) AS planned
                                      FROM supply_request r JOIN variant ON variant.id=r.variant_id
                                      JOIN product ON product.id=variant.product_id ORDER BY r.id"""))

    def add_request(self, row_id, recipient, amount, note):
        recipient = required(recipient, "Für wen")
        amount = integer(amount, "Menge", 1)
        note = note.strip()
        if len(note) > 240:
            raise ValueError("Die Notiz darf höchstens 240 Zeichen enthalten.")
        with self.connect(write=True) as db:
            if not db.execute("SELECT 1 FROM variant WHERE id=? AND NOT archived", (row_id,)).fetchone():
                raise ValueError("Bitte eine aktive Artikelvariante wählen.")
            return db.execute("""INSERT INTO supply_request(variant_id,recipient,note,quantity)
                                 VALUES (?,?,?,?)""", (row_id, recipient, note, amount)).lastrowid

    def add_starter_kit(self, workplace_id, recipient, selections):
        recipient = required(recipient, "Für wen")
        with self.connect(write=True) as db:
            profile = db.execute("SELECT name,demo FROM workplace WHERE id=?", (workplace_id,)).fetchone()
            if profile is None:
                raise ValueError("Wähle ein Arbeitsplatzprofil.")
            equipment = db.execute("""SELECT wp.*, product.name FROM workplace_product wp
                                       JOIN product ON product.id=wp.product_id
                                       WHERE workplace_id=? ORDER BY product.name,product.id""", (workplace_id,)).fetchall()
            if not equipment:
                raise ValueError("Dem Arbeitsplatz sind noch keine Artikel zugeordnet.")
            if {item["product_id"] for item in equipment} != set(selections):
                raise ValueError("Die Ausrüstung im Profil hat sich geändert. Bitte öffne die Erstausstattung erneut.")
            ids = []
            for item in equipment:
                variant, amount = selections[item["product_id"]]
                amount = integer(amount, f'Menge für {item["name"]}', 1)
                if not db.execute("SELECT 1 FROM variant WHERE id=? AND product_id=? AND NOT archived",
                                  (variant, item["product_id"])).fetchone():
                    raise ValueError(f'Bitte eine aktive Größe oder Variante für „{item["name"]}“ auswählen.')
                roles = " und ".join(label for label, key in (("Ausgabe", "issue"), ("Tragepflicht", "wear")) if item[key])
                demo = " · Fiktives Profil" if profile["demo"] else ""
                note = f'Erstausstattung · {profile["name"]} · {roles}{demo}'
                ids.append(db.execute("""INSERT INTO supply_request(variant_id,recipient,note,quantity)
                                         VALUES (?,?,?,?)""", (variant, recipient, note, amount)).lastrowid)
        return ids

    def request_locations(self, row_id):
        with self.connect() as db:
            return list(db.execute("""SELECT place.*, placement.quantity AS quantity,
                                             COALESCE((SELECT SUM(p.quantity) FROM supply_plan p
                                               JOIN supply_request r ON r.id=p.request_id
                                               WHERE r.variant_id=? AND p.place_id=place.id),0) AS planned
                                      FROM placement JOIN place ON place.id=placement.place_id
                                      WHERE placement.variant_id=? ORDER BY place.hall,place.code""", (row_id,row_id)))

    def pick_groups(self):
        with self.connect() as db:
            return list(db.execute("""SELECT r.variant_id, p.place_id, product.name, variant.label,
                                             place.hall, place.name AS place_name, place.code AS place_code, SUM(p.quantity) AS pending,
                                             COALESCE(placement.quantity,0) AS available
                                      FROM supply_plan p JOIN supply_request r ON r.id=p.request_id
                                      JOIN variant ON variant.id=r.variant_id JOIN product ON product.id=variant.product_id
                                      JOIN place ON place.id=p.place_id
                                      LEFT JOIN placement ON placement.variant_id=r.variant_id AND placement.place_id=p.place_id
                                      GROUP BY r.variant_id,p.place_id ORDER BY place.hall,place.code,product.name,variant.label"""))

    def plan_request(self, row_id, place_id, amount):
        count = integer(amount, "Planmenge", 1)
        with self.connect(write=True) as db:
            rows = db.execute("""SELECT r.id, r.quantity-r.ready-r.issued-r.cancelled-
                                   COALESCE((SELECT SUM(quantity) FROM supply_plan WHERE request_id=r.id),0) AS free
                                  FROM supply_request r WHERE variant_id=? ORDER BY id""", (row_id,)).fetchall()
            if count > sum(row["free"] for row in rows):
                raise ValueError("Die Menge übersteigt den ungeplanten Bedarf.")
            if count > self._free_at(db, row_id, place_id):
                raise ValueError("An diesem Platz ist diese Menge nicht mehr frei planbar.")
            for row in rows:
                amount_here = min(count, row["free"])
                if amount_here:
                    db.execute("""INSERT INTO supply_plan VALUES (?,?,?)
                                  ON CONFLICT(request_id,place_id) DO UPDATE SET quantity=quantity+excluded.quantity""",
                               (row["id"], place_id, amount_here))
                    count -= amount_here
                if not count:
                    break

    def unplan_requests(self, row_id, place_id):
        with self.connect(write=True) as db:
            db.execute("""DELETE FROM supply_plan WHERE place_id=? AND request_id IN
                          (SELECT id FROM supply_request WHERE variant_id=?)""", (place_id,row_id))

    def _free_at(self, db, row_id, place_id, except_request=None):
        balance = db.execute("SELECT quantity FROM placement WHERE variant_id=? AND place_id=?",
                             (row_id,place_id)).fetchone()
        planned = db.execute("""SELECT COALESCE(SUM(p.quantity),0) FROM supply_plan p
                                JOIN supply_request r ON r.id=p.request_id
                                WHERE variant_id=? AND place_id=? AND request_id!=?""",
                             (row_id,place_id,except_request or 0)).fetchone()[0]
        return max(0,(balance[0] if balance else 0)-planned)

    def _consume_allocation(self, db, table, request_id, place_id, picked, before):
        if picked == before:
            db.execute(f"DELETE FROM {table} WHERE request_id=? AND place_id=?", (request_id,place_id))
        else:
            db.execute(f"UPDATE {table} SET quantity=quantity-? WHERE request_id=? AND place_id=?",
                       (picked,request_id,place_id))

    def pick_requests(self, row_id, place_id, amount):
        count = integer(amount, "Geholte Menge", 1)
        with self.connect(write=True) as db:
            allocations = db.execute("""SELECT p.request_id,p.quantity FROM supply_plan p
                                        JOIN supply_request r ON r.id=p.request_id WHERE variant_id=? AND place_id=?
                                        ORDER BY p.request_id""", (row_id,place_id)).fetchall()
            if count > sum(row["quantity"] for row in allocations):
                raise ValueError("Die Menge übersteigt die geplante Holmenge.")
            self._book(db, row_id, "Entnahme", count, "Besorgungsliste · bereitgelegt", place_id)
            for row in allocations:
                picked = min(count,row["quantity"])
                self._consume_allocation(db,"supply_plan",row["request_id"],place_id,picked,row["quantity"])
                db.execute("""INSERT INTO supply_ready VALUES (?,?,?)
                              ON CONFLICT(request_id,place_id) DO UPDATE SET quantity=quantity+excluded.quantity""",
                           (row["request_id"],place_id,picked))
                db.execute("UPDATE supply_request SET ready=ready+? WHERE id=?", (picked,row["request_id"]))
                count -= picked
                if not count:
                    break

    def issue_direct(self, request_id, place_id, amount):
        count = integer(amount, "Ausgabemenge", 1)
        with self.connect(write=True) as db:
            row = db.execute("SELECT * FROM supply_request WHERE id=?", (request_id,)).fetchone()
            pending = row["quantity"]-row["ready"]-row["issued"]-row["cancelled"] if row else 0
            if count > pending:
                raise ValueError("Die Menge übersteigt den offenen Bedarf.")
            if count > self._free_at(db,row["variant_id"],place_id,request_id):
                raise ValueError("An diesem Platz ist die Menge nicht frei verfügbar.")
            allocations = db.execute("""SELECT place_id,quantity FROM supply_plan WHERE request_id=?
                                       ORDER BY (place_id=?) DESC,place_id""", (request_id,place_id)).fetchall()
            planned_here = next((item["quantity"] for item in allocations if item["place_id"] == place_id), 0)
            release = max(min(count,planned_here),sum(item["quantity"] for item in allocations) - (pending-count))
            for item in allocations:
                if not release:
                    break
                used = min(release,item["quantity"])
                self._consume_allocation(db,"supply_plan",request_id,item["place_id"],used,item["quantity"])
                release -= used
            self._book(db,row["variant_id"],"Entnahme",count,"Besorgungsliste · direkt ausgegeben",place_id)
            db.execute("UPDATE supply_request SET issued=issued+? WHERE id=?", (count,request_id))

    def issue_request(self, request_id, amount):
        self._finish_ready(request_id, amount, False)

    def return_request(self, request_id, amount):
        self._finish_ready(request_id, amount, True)

    def _finish_ready(self, request_id, amount, returning):
        count = integer(amount, "Menge", 1)
        with self.connect(write=True) as db:
            self._finish_ready_in(db, request_id, count, returning)

    def issue_requests(self, quantities):
        if not quantities:
            raise ValueError("Bitte bereite Positionen auswählen.")
        with self.connect(write=True) as db:
            for request_id, expected in quantities.items():
                expected = integer(expected, "Bereitgelegte Menge", 1)
                row = db.execute("SELECT ready FROM supply_request WHERE id=?", (request_id,)).fetchone()
                if row is None or row["ready"] != expected:
                    raise ValueError("Eine bereite Menge hat sich geändert. Bitte Auswahl neu laden.")
                self._finish_ready_in(db, request_id, expected, False)

    def _finish_ready_in(self, db, request_id, count, returning):
        row = db.execute("SELECT variant_id,ready FROM supply_request WHERE id=?", (request_id,)).fetchone()
        if not row or count>row["ready"]:
            raise ValueError("Die Menge übersteigt die bereitgelegte Menge.")
        portions = db.execute("SELECT place_id,quantity FROM supply_ready WHERE request_id=? ORDER BY place_id",
                              (request_id,)).fetchall()
        remaining = count
        for item in portions:
            used = min(remaining,item["quantity"])
            if returning:
                self._book(db,row["variant_id"],"Zugang",used,"Besorgungsliste · zurückgelegt",item["place_id"])
            self._consume_allocation(db,"supply_ready",request_id,item["place_id"],used,item["quantity"])
            remaining -= used
            if not remaining:
                break
        field = "cancelled" if returning else "issued"
        db.execute(f"UPDATE supply_request SET ready=ready-?,{field}={field}+? WHERE id=?", (count,count,request_id))


    def cancel_request(self, request_id):
        with self.connect(write=True) as db:
            changed = db.execute("""UPDATE supply_request SET cancelled=quantity-ready-issued
                                    WHERE id=? AND quantity>ready+issued+cancelled""", (request_id,)).rowcount
            if not changed:
                raise ValueError("Diese Anfrage hat keine offene Menge.")
            db.execute("DELETE FROM supply_plan WHERE request_id=?", (request_id,))

    def notes(self):
        with self.connect() as db:
            return list(db.execute("SELECT * FROM memo ORDER BY updated_at DESC,id DESC"))

    def save_note(self, title, body, key=None):
        title = required(title, "Titel")
        body = body.strip()
        if len(body) > 20000:
            raise ValueError("Die Notiz darf höchstens 20.000 Zeichen lang sein.")
        stamp = datetime.now().astimezone().isoformat()
        with self.connect(write=True) as db:
            if key is None:
                return db.execute("INSERT INTO memo(title,body,updated_at) VALUES (?,?,?)",
                                  (title, body, stamp)).lastrowid
            if not db.execute("UPDATE memo SET title=?,body=?,updated_at=? WHERE id=?",
                              (title, body, stamp, key)).rowcount:
                raise ValueError("Dieser Eintrag ist nicht mehr vorhanden.")
            return key

    def delete_note(self, key):
        with self.connect(write=True) as db:
            db.execute("DELETE FROM memo WHERE id=?", (key,))

    def contacts(self):
        with self.connect() as db:
            return list(db.execute("SELECT * FROM contact ORDER BY name COLLATE NOCASE,id"))

    def save_contact(self, name, company, email, phone, note, contact_id=None):
        name = required(name, "Name")
        company, email, phone, note = (value.strip() for value in (company, email, phone, note))
        if email and not re.fullmatch(r"[^@\s<>]+@[^@\s<>]+\.[^@\s<>]+", email):
            raise ValueError("Bitte eine gültige E-Mail-Adresse eingeben.")
        if any(len(value) > 254 for value in (name, company, email, phone)):
            raise ValueError("Name, Firma, E-Mail und Telefon dürfen höchstens 254 Zeichen lang sein.")
        if len(note) > 2000:
            raise ValueError("Die Notiz darf höchstens 2000 Zeichen lang sein.")
        with self.connect(write=True) as db:
            fields = (name, company, email, phone, note)
            if contact_id is None:
                return db.execute("INSERT INTO contact(name,company,email,phone,note) VALUES (?,?,?,?,?)", fields).lastrowid
            if not db.execute("UPDATE contact SET name=?,company=?,email=?,phone=?,note=? WHERE id=?",
                              (*fields, contact_id)).rowcount:
                raise ValueError("Dieser Kontakt ist nicht mehr vorhanden.")
            return contact_id

    def delete_contact(self, contact_id):
        with self.connect(write=True) as db:
            db.execute("DELETE FROM contact WHERE id=?", (contact_id,))

    def calendar_events(self, month):
        first = date.fromisoformat(month + "-01")
        last = first.replace(day=monthrange(first.year, first.month)[1])
        return self.calendar_occurrences(first, last)

    def _calendar_rows(self, where, values=()):
        with self.connect() as db:
            return list(db.execute(f"""SELECT e.id,e.day,e.time,e.note,
                COALESCE('Müllabholung · ' || t.name,e.title) AS title,
                COALESCE(r.rule,'') AS rule,w.type_id AS pickup_type,t.name AS waste_type
                FROM calendar_event e LEFT JOIN calendar_recurrence r ON r.event_id=e.id
                LEFT JOIN waste_pickup w ON w.event_id=e.id LEFT JOIN waste_type t ON t.id=w.type_id
                WHERE {where} ORDER BY e.day,e.time,e.id""", values))

    def waste_pickups(self):
        return [dict(row, series_day=row["day"]) for row in self._calendar_rows("w.event_id IS NOT NULL")]

    def calendar_occurrences(self, first, last, *, pickups_only=False):
        rows = self._calendar_rows(
            "e.day <= ? AND (e.day >= ? OR r.event_id IS NOT NULL) AND (?=0 OR w.event_id IS NOT NULL)",
            (last.isoformat(), first.isoformat(), pickups_only))
        result = []
        for row in rows:
            anchor = date.fromisoformat(row["day"])
            if not row["rule"]:
                result.append(dict(row, series_day=row["day"]))
                continue
            for ordinal in range(max(first, anchor).toordinal(), last.toordinal() + 1):
                day = date.fromordinal(ordinal)
                if occurs_on(anchor, day, row["rule"]):
                    result.append(dict(row, day=day.isoformat(), series_day=row["day"]))
        return sorted(result, key=lambda row: (row["day"], row["time"], row["title"], row["id"]))

    def save_calendar_event(self, title, day, start, note, event_id=None, rule="", *, pickup_type=None):
        if rule not in RECURRENCES:
            raise ValueError("Bitte eine gültige Wiederholung auswählen.")
        title = "Müllabholung" if pickup_type is not None else required(title, "Terminname")
        try:
            day = date.fromisoformat(day).isoformat()
        except ValueError:
            raise ValueError("Bitte ein gültiges Datum eingeben.") from None
        start = start.strip()
        if start:
            if not re.fullmatch(r"[0-9]{1,2}:[0-9]{2}", start):
                raise ValueError("Bitte eine Uhrzeit wie 09:30 eingeben.")
            try:
                start = time(*map(int, start.split(":"))).strftime("%H:%M")
            except ValueError:
                raise ValueError("Bitte eine Uhrzeit zwischen 00:00 und 23:59 eingeben.") from None
        note = note.strip()
        if len(note) > 500:
            raise ValueError("Die Notiz darf höchstens 500 Zeichen enthalten.")
        with self.connect(write=True) as db:
            if event_id is None:
                event_id = db.execute("INSERT INTO calendar_event(title,day,time,note) VALUES (?,?,?,?)",
                                  (title, day, start, note)).lastrowid
            elif not db.execute("UPDATE calendar_event SET title=?,day=?,time=?,note=? WHERE id=?",
                              (title, day, start, note, event_id)).rowcount:
                raise ValueError("Dieser Termin ist nicht mehr vorhanden.")
            if rule:
                db.execute("""INSERT INTO calendar_recurrence(event_id,rule) VALUES (?,?)
                    ON CONFLICT(event_id) DO UPDATE SET rule=excluded.rule""", (event_id, rule))
            else:
                db.execute("DELETE FROM calendar_recurrence WHERE event_id=?", (event_id,))
            if pickup_type is not None:
                db.execute("""INSERT INTO waste_pickup(event_id,type_id) VALUES (?,?)
                    ON CONFLICT(event_id) DO UPDATE SET type_id=excluded.type_id""", (event_id, pickup_type))
            return event_id

    def delete_calendar_event(self, event_id):
        with self.connect(write=True) as db:
            db.execute("DELETE FROM calendar_recurrence WHERE event_id=?", (event_id,))
            db.execute("DELETE FROM calendar_event WHERE id=?", (event_id,))

    def workplaces(self):
        with self.connect() as db:
            return list(db.execute("SELECT * FROM workplace ORDER BY demo,name,area"))

    def save_workplace(self, name, area, workplace_id=None):
        name = required(name, "Arbeitsplatzname")
        area = " ".join(area.split())
        if len(area) > 100:
            raise ValueError("Der Bereich darf höchstens 100 Zeichen enthalten.")
        with self.connect(write=True) as db:
            if workplace_id is None:
                return db.execute("INSERT INTO workplace(name,area) VALUES (?,?)", (name, area)).lastrowid
            if not db.execute("UPDATE workplace SET name=?,area=? WHERE id=?",
                              (name, area, workplace_id)).rowcount:
                raise ValueError("Das Arbeitsplatzprofil ist nicht mehr vorhanden.")
            return workplace_id

    def remove_workplace(self, workplace_id):
        with self.connect(write=True) as db:
            db.execute("DELETE FROM workplace WHERE id=?", (workplace_id,))

    def workplace_products(self, workplace_id):
        with self.connect() as db:
            return list(db.execute("""SELECT product.*, workplace_product.issue, workplace_product.wear,
                                             EXISTS(SELECT 1 FROM variant WHERE product_id=product.id AND NOT archived) AS active
                                      FROM workplace_product JOIN product ON product.id=workplace_product.product_id
                                      WHERE workplace_id=? ORDER BY product.name,product.category""", (workplace_id,)))

    def assign_workplace_product(self, workplace_id, product_id, issue, wear):
        if not (issue or wear):
            raise ValueError("Bitte Ausgabe, Tragepflicht oder beides auswählen.")
        with self.connect(write=True) as db:
            if not db.execute("SELECT 1 FROM workplace WHERE id=?", (workplace_id,)).fetchone():
                raise ValueError("Das Arbeitsplatzprofil ist nicht mehr vorhanden.")
            exists = db.execute("SELECT 1 FROM workplace_product WHERE workplace_id=? AND product_id=?",
                                (workplace_id, product_id)).fetchone()
            if not exists and not db.execute("SELECT 1 FROM variant WHERE product_id=? AND NOT archived",
                                             (product_id,)).fetchone():
                raise ValueError("Wähle einen Artikel mit einer aktiven Variante.")
            db.execute("""INSERT INTO workplace_product VALUES (?,?,?,?)
                          ON CONFLICT(workplace_id,product_id) DO UPDATE SET issue=excluded.issue,wear=excluded.wear""",
                       (workplace_id, product_id, int(bool(issue)), int(bool(wear))))

    def remove_workplace_product(self, workplace_id, product_id):
        with self.connect(write=True) as db:
            db.execute("DELETE FROM workplace_product WHERE workplace_id=? AND product_id=?",
                       (workplace_id, product_id))

    def _product(self, db, name, category):
        db.execute("INSERT OR IGNORE INTO product(name,category) VALUES (?,?)", (name, category))
        return db.execute("SELECT id FROM product WHERE name=? AND category=?", (name, category)).fetchone()[0]

    def _record(self, db, row_id, kind, amount, balance, note, route=""):
        movement = db.execute("INSERT INTO movement(variant_id,at,kind,amount,balance,note) VALUES (?,?,?,?,?,?)",
                   (row_id, datetime.now().astimezone().isoformat(timespec="seconds"), kind, amount, balance, note)).lastrowid
        if route:
            db.execute("INSERT INTO movement_place VALUES (?,?)", (movement, route))

    def _default_place(self, db, code):
        db.execute("INSERT OR IGNORE INTO place(code,name,hall,role) VALUES (?,?,?,?)",
                   (code, code.removeprefix("FACH-"), "Hauptlager", "Hauptlager"))
        return db.execute("SELECT id FROM place WHERE code=?", (code,)).fetchone()[0]

    def places(self):
        with self.connect() as db:
            return list(db.execute("SELECT * FROM place ORDER BY hall,name,code"))

    def save_place(self, code, name, hall, role, place_id=None):
        name = required(name, "Bezeichnung")
        hall = " ".join(hall.split())
        if len(hall) > 100:
            raise ValueError("Halle oder Bereich darf höchstens 100 Zeichen lang sein.")
        if role not in ("Hauptlager", "Ausgabeplatz"):
            raise ValueError("Bitte Hauptlager oder Ausgabeplatz auswählen.")
        try:
            with self.connect(write=True) as db:
                if place_id is None:
                    return self._insert_place(db, name, hall, role, shelf_code(code) if code.strip() else "")
                if not db.execute("UPDATE place SET name=?,hall=?,role=? WHERE id=?",
                                  (name, hall, role, place_id)).rowcount:
                    raise ValueError("Dieser Lagerplatz ist nicht mehr vorhanden.")
                return place_id
        except sqlite3.IntegrityError:
            raise ValueError("Dieser Lagerplatzcode ist schon vergeben.") from None

    def _insert_place(self, db, name, hall, role, code=""):
        return db.execute("INSERT INTO place(code,name,hall,role) VALUES (?,?,?,?)",
                          (code or "ORT-" + uuid4().hex[:12].upper(), name, hall, role)).lastrowid

    def stock_locations(self):
        locations = {}
        with self.connect() as db:
            rows = db.execute("""SELECT placement.variant_id, placement.quantity, place.id, place.code, place.name, place.hall,
                                        (SELECT COUNT(*) FROM place sibling
                                         WHERE sibling.hall=place.hall AND sibling.name=place.name) AS same_name
                                 FROM placement JOIN place ON place.id=placement.place_id
                                 ORDER BY place.hall,place.name,place.code""")
            for row in rows:
                locations.setdefault(row["variant_id"], []).append(row)
        return locations

    def locations(self, row_id):
        with self.connect() as db:
            return list(db.execute("""SELECT place.*, placement.quantity, placement.threshold, placement.target
                                      FROM placement JOIN place ON place.id=placement.place_id
                                      WHERE placement.variant_id=? ORDER BY place.role DESC,place.hall,place.name""", (row_id,)))

    def contents(self, place_id):
        with self.connect() as db:
            return list(db.execute("""SELECT variant.id, product.name, variant.label, variant.code,
                                             placement.quantity, placement.threshold, placement.target
                                      FROM placement JOIN variant ON variant.id=placement.variant_id
                                      JOIN product ON product.id=variant.product_id
                                      WHERE placement.place_id=? AND NOT variant.archived
                                      ORDER BY product.name,variant.label""", (place_id,)))

    def count_rows(self, place_id):
        with self.connect() as db:
            return self._count_rows(db, place_id)

    def _count_rows(self, db, place_id):
        return list(db.execute("""SELECT variant.id, product.name, variant.label, variant.code, placement.quantity,
                                           COALESCE((SELECT MAX(movement.id) FROM movement
                                                     JOIN movement_place ON movement_place.movement_id=movement.id
                                                     WHERE movement.variant_id=variant.id
                                                       AND (movement_place.route=place.code
                                                         OR movement_place.route LIKE place.code || ' → %'
                                                         OR movement_place.route LIKE '% → ' || place.code)), 0) AS revision
                                    FROM placement JOIN place ON place.id=placement.place_id
                                    JOIN variant ON variant.id=placement.variant_id
                                    JOIN product ON product.id=variant.product_id
                                    WHERE placement.place_id=? AND NOT variant.archived
                                    ORDER BY product.name,variant.label""", (place_id,)))

    def apply_count(self, place_id, baseline, counts):
        if not counts:
            raise ValueError("Bitte mindestens eine Variante zählen.")
        booked = 0
        with self.connect(write=True) as db:
            current = {row["id"]: row for row in self._count_rows(db, place_id)}
            for row_id in counts:
                before, now = baseline[row_id], current.get(row_id)
                if now is None or (now["quantity"], now["revision"]) != (before["quantity"], before["revision"]):
                    raise ValueError(f'{before["name"]} · {before["label"]} wurde seit dem Laden geändert. '
                                     'Bitte die Liste aktualisieren und die markierte Variante erneut zählen.')
            for row_id, value in counts.items():
                amount = integer(value, "Gezählte Menge")
                if amount != current[row_id]["quantity"]:
                    self._book(db, row_id, "Inventurkorrektur", amount, "Geführte Platzinventur", place_id)
                    booked += 1
        return booked

    def local_limits(self, row_id, place_id, threshold, target):
        if not threshold.strip() and not target.strip():
            threshold = target = None
        else:
            threshold, target = self._limits(threshold, target, "Auffüllen ab")
        with self.connect(write=True) as db:
            place = db.execute("SELECT role FROM place WHERE id=?", (place_id,)).fetchone()
            row = db.execute("SELECT archived FROM variant WHERE id=?", (row_id,)).fetchone()
            if place is None or place["role"] != "Ausgabeplatz" or row is None or row["archived"]:
                raise ValueError("Wähle eine aktive Variante und einen Ausgabeplatz.")
            db.execute("""INSERT INTO placement(variant_id,place_id,quantity,threshold,target) VALUES (?,?,0,?,?)
                          ON CONFLICT(variant_id,place_id) DO UPDATE SET threshold=excluded.threshold,target=excluded.target""",
                       (row_id, place_id, threshold, target))

    def internal_needs(self):
        with self.connect() as db:
            return list(db.execute("""SELECT variant.id, product.name, variant.label, place.id AS place_id,
                                             place.name AS place_name, place.hall, place.code AS place_code,
                                             placement.quantity, placement.threshold, placement.target,
                                             COALESCE((SELECT SUM(p.quantity) FROM placement p
                                                       JOIN place source ON source.id=p.place_id
                                                       WHERE p.variant_id=variant.id AND source.role='Hauptlager'), 0) AS main_quantity
                                      FROM placement JOIN place ON place.id=placement.place_id
                                      JOIN variant ON variant.id=placement.variant_id
                                      JOIN product ON product.id=variant.product_id
                                      WHERE NOT variant.archived AND place.role='Ausgabeplatz'
                                        AND placement.quantity <= placement.threshold
                                      ORDER BY place.hall,place.name,product.name,variant.label"""))

    def add(self, name, category, labels, shelf, initial, threshold, target, product_id=None, *, place_id=None):
        if product_id is None:
            name, category = required(name, "Artikelname"), required(category, "Kategorie")
        labels = [required(label, "Variante") for label in labels.split(",") if label.strip()]
        if not labels or len(labels) > 50:
            raise ValueError("Bitte 1 bis 50 Varianten oder Größen eingeben.")
        if len(set(label.casefold() for label in labels)) != len(labels):
            raise ValueError("Eine Variante wurde mehrfach eingegeben.")
        initial = integer(initial, "Anfangsbestand")
        threshold, target = self._limits(threshold, target)
        ids = []
        try:
            with self.connect(write=True) as db:
                if product_id is None:
                    product_id = self._product(db, name, category)
                elif not db.execute("SELECT 1 FROM product WHERE id=?", (product_id,)).fetchone():
                    raise ValueError("Der Artikel ist nicht mehr vorhanden.")
                if place_id is None:
                    location_name = required(shelf, "Lagerplatz")
                    existing = db.execute("""SELECT id FROM place WHERE code=? COLLATE NOCASE
                                             OR (hall='Hauptlager' AND name=? COLLATE NOCASE)
                                             ORDER BY code!=? COLLATE NOCASE,id LIMIT 1""",
                                          (location_name, location_name, location_name)).fetchone()
                    place_id = existing["id"] if existing else self._insert_place(
                        db, location_name, "Hauptlager", "Hauptlager")
                place = db.execute("SELECT code FROM place WHERE id=?", (place_id,)).fetchone()
                if place is None:
                    raise ValueError("Wähle einen vorhandenen Lagerplatz.")
                shelf = place["code"]
                for label in labels:
                    row_id = db.execute(
                        """INSERT INTO variant(product_id,label,shelf,code,quantity,threshold,target)
                           VALUES (?,?,?,?,?,?,?)""",
                        (product_id, label, shelf, "", initial, threshold, target)).lastrowid
                    db.execute("UPDATE variant SET code=? WHERE id=?", (f"ART-W{row_id:06}", row_id))
                    db.execute("INSERT INTO placement(variant_id,place_id,quantity) VALUES (?,?,?)",
                               (row_id, place_id, initial))
                    if initial:
                        self._record(db, row_id, "Anfangsbestand", initial, initial, "", shelf)
                    ids.append(row_id)
        except sqlite3.IntegrityError:
            raise ValueError("Diese Variante gibt es in dem Artikel bereits. Du kannst sie im Lager oder Archiv öffnen.") from None
        return ids

    def _limits(self, threshold, target, label="Nachbestellen ab"):
        threshold, target = integer(threshold, label), integer(target, "Auffüllziel")
        if target <= threshold:
            raise ValueError(f"Das Auffüllziel muss über dem Wert für „{label}“ liegen.")
        return threshold, target

    def edit(self, row_id, name, category, label, threshold, target):
        name, category = required(name, "Artikelname"), required(category, "Kategorie")
        label = required(label, "Variante")
        threshold, target = self._limits(threshold, target)
        try:
            with self.connect(write=True) as db:
                item = db.execute("SELECT product_id FROM variant WHERE id=?", (row_id,)).fetchone()
                if item is None:
                    raise ValueError("Variante fehlt.")
                db.execute("UPDATE product SET name=?, category=? WHERE id=?", (name, category, item["product_id"]))
                db.execute("UPDATE variant SET label=?, threshold=?, target=? WHERE id=?",
                           (label, threshold, target, row_id))
        except sqlite3.IntegrityError:
            raise ValueError("Artikel und Kategorie oder die Variante sind bereits vergeben.") from None

    def archive(self, row_id, archived):
        with self.connect(write=True) as db:
            if archived and db.execute("""SELECT 1 FROM purchase
                                         WHERE variant_id=? AND cancelled=0 AND received<quantity""", (row_id,)).fetchone():
                raise ValueError("Für diese Variante gibt es offene Bestellpositionen.")
            if archived and db.execute("""SELECT 1 FROM supply_request WHERE variant_id=?
                                         AND (ready>0 OR quantity>ready+issued+cancelled)""", (row_id,)).fetchone():
                raise ValueError("Für diese Variante gibt es offene oder bereitgelegte Anfragen.")
            db.execute("UPDATE variant SET archived=? WHERE id=?", (int(archived), row_id))

    def book(self, row_id, kind, amount, note, place_id):
        if kind not in ("Entnahme", "Zugang", "Inventurkorrektur"):
            raise ValueError("Die Buchungsart ist unbekannt.")
        amount = integer(amount, "Gezählter Bestand" if kind == "Inventurkorrektur" else "Menge",
                         0 if kind == "Inventurkorrektur" else 1)
        note = note.strip()
        if len(note) > 240:
            raise ValueError("Die Notiz darf höchstens 240 Zeichen enthalten.")
        if kind == "Inventurkorrektur" and not note:
            raise ValueError("Bitte einen Grund für die Inventurkorrektur eingeben.")
        with self.connect(write=True) as db:
            return self._book(db, row_id, kind, amount, note, place_id)

    def _book(self, db, row_id, kind, amount, note, place_id):
        row = db.execute("SELECT quantity,archived FROM variant WHERE id=?", (row_id,)).fetchone()
        if row is None or row["archived"]:
            raise ValueError("Wähle eine aktive Variante.")
        place = db.execute("SELECT code FROM place WHERE id=?", (place_id,)).fetchone()
        if place is None:
            raise ValueError("Wähle einen Lagerplatz.")
        location = db.execute("SELECT quantity FROM placement WHERE variant_id=? AND place_id=?",
                              (row_id, place_id)).fetchone()
        old = location["quantity"] if location else 0
        new = amount if kind == "Inventurkorrektur" else old + (amount if kind in ("Zugang", "Wareneingang") else -amount)
        delta = new - old
        total = row["quantity"] + delta
        if new < 0:
            raise ValueError("Die Menge übersteigt den Bestand an diesem Lagerplatz.")
        if total > MAX:
            raise ValueError("Der Gesamtbestand wäre zu groß.")
        if not delta:
            raise ValueError("Der gezählte Bestand entspricht bereits dem gebuchten Bestand.")
        self._set_quantity(db, row_id, place_id, new)
        db.execute("UPDATE variant SET quantity=? WHERE id=?", (total, row_id))
        self._record(db, row_id, kind, delta, total, note, place["code"])
        return total


    def _set_quantity(self, db, row_id, place_id, quantity):
        db.execute("""INSERT INTO placement(variant_id,place_id,quantity) VALUES (?,?,?)
                      ON CONFLICT(variant_id,place_id) DO UPDATE SET quantity=excluded.quantity""",
                   (row_id, place_id, quantity))

    def transfer(self, row_id, source_id, destination_id, amount, note=""):
        count = integer(amount, "Menge", 1)
        if source_id == destination_id:
            raise ValueError("Quelle und Ziel müssen unterschiedliche Lagerplätze sein.")
        note = note.strip()
        if len(note) > 240:
            raise ValueError("Die Notiz darf höchstens 240 Zeichen enthalten.")
        with self.connect(write=True) as db:
            row = db.execute("SELECT quantity,archived FROM variant WHERE id=?", (row_id,)).fetchone()
            if row is None or row["archived"]:
                raise ValueError("Wähle eine aktive Variante.")
            source = db.execute("""SELECT place.code,placement.quantity FROM placement
                                   JOIN place ON place.id=placement.place_id
                                   WHERE variant_id=? AND place_id=?""", (row_id, source_id)).fetchone()
            destination = db.execute("SELECT code FROM place WHERE id=?", (destination_id,)).fetchone()
            if source is None or source["quantity"] < count:
                raise ValueError("An der Quelle ist die Menge nicht verfügbar.")
            if destination is None:
                raise ValueError("Wähle einen gültigen Zielplatz.")
            previous = db.execute("SELECT quantity FROM placement WHERE variant_id=? AND place_id=?",
                                  (row_id, destination_id)).fetchone()
            self._set_quantity(db, row_id, source_id, source["quantity"] - count)
            self._set_quantity(db, row_id, destination_id, (previous["quantity"] if previous else 0) + count)
            self._record(db, row_id, "Umbuchung", count, row["quantity"], note,
                         source["code"] + " → " + destination["code"])

    def purchases(self):
        with self.connect() as db:
            return list(db.execute("""SELECT purchase.*, COALESCE(product.name, purchase.item_text) AS name,
                                      COALESCE(variant.label, '') AS label, COALESCE(variant.code, '') AS code
                                      FROM purchase LEFT JOIN variant ON variant.id=purchase.variant_id
                                      LEFT JOIN product ON product.id=variant.product_id
                                      ORDER BY purchase.id DESC"""))

    def order(self, row_id, supplier, reference, amount, ordered_day=None):
        return self.order_many(supplier, reference, {row_id: amount}, ordered_day)[0]

    def order_manual(self, item_text, supplier, reference, amount, ordered_day=None):
        return self.order_many(supplier, reference, {None: amount}, ordered_day,
                               item_text=required(item_text, "Artikelbezeichnung"))[0]

    def order_many(self, supplier, reference, positions, ordered_day=None, *, item_text=None):
        supplier = required(supplier, "Lieferant")
        reference = " ".join(reference.split())
        if len(reference) > 100:
            raise ValueError("Die Bestellreferenz darf höchstens 100 Zeichen enthalten.")
        if not positions:
            raise ValueError("Bitte mindestens eine Position auswählen.")
        if not reference and len(positions) > 1:
            reference = f"SAM-{uuid4().hex[:10].upper()}"
        moment = datetime.now()
        if ordered_day is not None:
            try:
                ordered = datetime.strptime(ordered_day.strip(), "%d.%m.%Y")
                if ordered.date() > moment.date():
                    raise ValueError
            except (ValueError, OverflowError):
                raise ValueError("Bitte ein gültiges Bestelldatum bis einschließlich heute eingeben.") from None
            if ordered.date() != moment.date():
                moment = ordered
        timestamp = moment.astimezone().isoformat(timespec="seconds")
        result = []
        with self.connect(write=True) as db:
            for row_id, amount in positions.items():
                count = integer(amount, "Bestellmenge", 1)
                row = db.execute("SELECT archived FROM variant WHERE id=?", (row_id,)).fetchone()
                if row_id is None:
                    if not item_text:
                        raise ValueError("Bitte eine Artikelbezeichnung eingeben.")
                elif row is None or row["archived"]:
                    raise ValueError("Alle gewählten Varianten müssen aktiv sein.")
                order_id = db.execute("""INSERT INTO purchase(variant_id,item_text,supplier,reference,ordered_at,quantity)
                    VALUES (?,?,?,?,?,?)""", (row_id, item_text if row_id is None else None,
                                              supplier, reference, timestamp, count)).lastrowid
                result.append(order_id)
        return result

    def receive(self, purchase_id, place_id, amount):
        count = integer(amount, "Gelieferte Menge", 1)
        with self.connect(write=True) as db:
            return self._receive_in(db, purchase_id, place_id, count)

    def receive_many(self, delivery):
        if not delivery:
            raise ValueError("Bitte mindestens eine gelieferte Menge eingeben.")
        with self.connect(write=True) as db:
            for purchase_id, (place_id, amount) in delivery.items():
                count = integer(amount, "Gelieferte Menge", 1)
                self._receive_in(db, purchase_id, place_id, count)

    def _receive_in(self, db, purchase_id, place_id, count):
        order = db.execute("SELECT * FROM purchase WHERE id=?", (purchase_id,)).fetchone()
        if order is None or order["cancelled"] or order["received"] == order["quantity"]:
            raise ValueError("Diese Position ist nicht mehr offen.")
        if count > order["quantity"] - order["received"]:
            raise ValueError("Die gelieferte Menge übersteigt die offene Bestellmenge.")
        if order["variant_id"] is None:
            db.execute("UPDATE purchase SET received=received+? WHERE id=?", (count, purchase_id))
            return None
        place = db.execute("SELECT role FROM place WHERE id=?", (place_id,)).fetchone()
        if place is None or place["role"] != "Hauptlager":
            raise ValueError("Wähle einen Platz im Hauptlager.")
        note = f'Bestellposition Nr. {purchase_id} · {order["supplier"]}'
        if order["reference"]:
            note += f' · {order["reference"]}'
        total = self._book(db, order["variant_id"], "Wareneingang", count, note, place_id)
        db.execute("UPDATE purchase SET received=received+? WHERE id=?", (count, purchase_id))
        return total


    def cancel_order(self, purchase_id):
        with self.connect(write=True) as db:
            result = db.execute("""UPDATE purchase SET cancelled=1
                                   WHERE id=? AND cancelled=0 AND received<quantity""", (purchase_id,))
            if not result.rowcount:
                raise ValueError("Diese Position hat keine offene Restmenge.")

    def movements(self):
        with self.connect() as db:
            return list(db.execute("""SELECT movement.*, product.name, variant.label, variant.code, COALESCE(movement_place.route,'') AS route
                                      FROM movement JOIN variant ON variant.id=movement.variant_id
                                      JOIN product ON product.id=variant.product_id
                                      LEFT JOIN movement_place ON movement_place.movement_id=movement.id
                                      ORDER BY movement.id DESC"""))

    def light_appearance(self):
        with self.connect() as db:
            return db.execute("SELECT 1 FROM settings WHERE key='appearance-light'").fetchone() is not None

    def save_light_appearance(self, enabled):
        with self.connect(write=True) as db:
            if enabled:
                db.execute("INSERT OR IGNORE INTO settings VALUES ('appearance-light')")
            else:
                db.execute("DELETE FROM settings WHERE key='appearance-light'")

    def backup(self, destination):
        destination = Path(destination)
        if destination.resolve() == self.path.resolve():
            raise ValueError("Wähle einen anderen Dateinamen als die laufende Datenbank.")
        with self.connect() as source, closing(sqlite3.connect(destination)) as target:
            source.backup(target)
