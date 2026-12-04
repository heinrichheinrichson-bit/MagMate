from contextlib import closing, contextmanager
from datetime import date, timedelta
from pathlib import Path
import json
import re
import sqlite3

DB = None
SCHEMA = """
CREATE TABLE IF NOT EXISTS stock(
 id INTEGER PRIMARY KEY, name TEXT, category TEXT, variant TEXT, shelf TEXT,
 article TEXT UNIQUE, quantity INTEGER CHECK(quantity >= 0), minimum INTEGER, target INTEGER
);
CREATE TABLE IF NOT EXISTS movements(
 id INTEGER PRIMARY KEY, stock_id INTEGER REFERENCES stock(id), delta INTEGER,
 booked TEXT DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS events(
 id INTEGER PRIMARY KEY, title TEXT, day TEXT, time TEXT, notes TEXT
);
CREATE TABLE IF NOT EXISTS contacts(
 id INTEGER PRIMARY KEY, name TEXT, email TEXT, phone TEXT
);
CREATE TABLE IF NOT EXISTS tasks(
 id INTEGER PRIMARY KEY, title TEXT, day TEXT, area TEXT,
 repeat TEXT, done INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS rounds(id INTEGER PRIMARY KEY, title TEXT, day TEXT);
CREATE TABLE IF NOT EXISTS checks(
 id INTEGER PRIMARY KEY, round_id INTEGER REFERENCES rounds(id) ON DELETE CASCADE,
 title TEXT, done INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS supply_requests(
 id INTEGER PRIMARY KEY, stock_id INTEGER NOT NULL REFERENCES stock(id),
 recipient TEXT NOT NULL, quantity INTEGER NOT NULL CHECK(quantity BETWEEN 1 AND 999),
 note TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY);
"""

GROUPS = [
 ("Arbeitshose", "Hosen", "A-01", ["46", "48", "50", "52", "54"], [8, 16, 3, 10, 7], 5, 15),
 ("Arbeitsjacke", "Jacken", "A-02", ["S", "M", "L", "XL"], [5, 11, 12, 2], 4, 12),
 ("Sicherheitsschuh", "Schuhe", "B-04", ["40", "41", "42", "43", "44", "45", "46"], [5, 10, 8, 6, 2, 10, 6], 4, 12),
 ("Leichthelm", "Kopfschutz", "C-01", ["Universal"], [12], 4, 15),
 ("Schmiedehelm", "Kopfschutz", "C-02", ["Universal"], [2], 3, 8),
 ("Klarsichtvisier", "Visiere", "C-03", ["Klar"], [8], 4, 12),
 ("Hitzeschutzvisier", "Visiere", "C-03", ["Getönt"], [3], 3, 10),
]

@contextmanager
def database(write=False):
    with closing(sqlite3.connect(DB, timeout=10)) as connection:
        try:
            connection.row_factory = sqlite3.Row
            connection.execute("PRAGMA foreign_keys=ON")
            if write:
                connection.execute("BEGIN IMMEDIATE")
            yield connection
            connection.commit()
        except BaseException:
            connection.rollback()
            raise
        finally:
            connection.close()

def seed():
    DB.parent.mkdir(parents=True, exist_ok=True)
    with database() as db:
        db.executescript(SCHEMA)
        db.execute("BEGIN IMMEDIATE")
        if not db.execute("INSERT OR IGNORE INTO settings VALUES ('demo-v1')").rowcount:
            return
        for number, (name, category, shelf, variants, quantities, minimum, target) in enumerate(GROUPS, 1):
            db.executemany(
                "INSERT INTO stock(name,category,variant,shelf,article,quantity,minimum,target) VALUES (?,?,?,?,?,?,?,?)",
                [(name, category, variant, "FACH-" + shelf, f"ART-{number:02}-{i:02}", count, minimum, target)
                 for i, (variant, count) in enumerate(zip(variants, quantities), 1)],
            )
        today = date.today().isoformat()
        db.execute("INSERT INTO events(title,day,time,notes) VALUES (?,?,?,?)",
                   ("Magazinübergabe", today, "09:30", "Treffpunkt am Ausgabeschalter"))
        db.execute("INSERT INTO contacts(name,email,phone) VALUES (?,?,?)",
                   ("Mara Muster · Magazin", "magazin@example.invalid", "+43 000 000001"))
        db.execute("INSERT INTO tasks(title,day,area,repeat) VALUES (?,?,?,?)",
                   ("Nachbestellliste prüfen", today, "Magazin", "Wöchentlich"))
        round_id = db.execute("INSERT INTO rounds(title,day) VALUES (?,?)", ("Frührundgang", today)).lastrowid
        db.executemany("INSERT INTO checks(round_id,title) VALUES (?,?)",
                       [(round_id, label) for label in ["Ausgabeschalter kontrollieren", "Leergut am Regal erfassen", "Offene Meldungen sichten"]])


def setup(path):
    global DB
    DB = Path(path)
    seed()


def rows(db, sql, values=()):
    return [dict(row) for row in db.execute(sql, values)]


def state(db):
    return {
        "stock": rows(db, "SELECT * FROM stock ORDER BY id"),
        "movements": rows(db, """SELECT m.*, s.name, s.variant FROM movements m
                                  JOIN stock s ON s.id=m.stock_id ORDER BY m.id DESC LIMIT 30"""),
        "supply_requests": rows(db, """SELECT r.*, s.name, s.variant FROM supply_requests r
             JOIN stock s ON s.id=r.stock_id ORDER BY r.id DESC"""),
        "events": rows(db, "SELECT * FROM events ORDER BY day,time,id"),
        "contacts": rows(db, "SELECT * FROM contacts ORDER BY name"),
        "tasks": rows(db, "SELECT * FROM tasks ORDER BY done,day,id"),
        "rounds": rows(db, "SELECT * FROM rounds ORDER BY day DESC,id DESC"),
        "checks": rows(db, "SELECT * FROM checks ORDER BY id"),
    }


def required(value, maximum=160):
    value = value.strip()
    if not value or len(value) > maximum:
        raise ValueError(f"Bitte einen Text mit 1 bis {maximum} Zeichen eingeben.")
    return value


def day_value(value):
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError:
        raise ValueError("Bitte ein gültiges Datum wählen.") from None


def booking(db, data):
    count = data["count"]
    if not isinstance(count, int) or not 1 <= count <= 9999:
        raise ValueError("Bitte eine ganze Menge von 1 bis 9999 eingeben.")
    delta = count if data["mode"] == "in" else -count
    item = db.execute("SELECT quantity FROM stock WHERE id=?", (data["stock_id"],)).fetchone()
    if item is None:
        raise ValueError("Artikel fehlt.")
    if item["quantity"] + delta < 0:
        raise ValueError("Die Menge übersteigt den verfügbaren Bestand.")
    db.execute("UPDATE stock SET quantity=quantity+? WHERE id=?", (delta, data["stock_id"]))
    db.execute("INSERT INTO movements(stock_id,delta) VALUES (?,?)", (data["stock_id"], delta))


def save_record(db, table, data):
    if table == "contacts":
        name = required(data["name"])
        mail = data["email"].strip()
        phone = data["phone"].strip()
        if len(mail) > 160 or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", mail):
            raise ValueError("Bitte eine gültige E-Mail-Adresse eingeben.")
        if not re.fullmatch(r"[+0-9(). /-]{3,40}", phone) or not any(c.isdigit() for c in phone):
            raise ValueError("Bitte eine gültige Telefonnummer eingeben.")
        values = dict(name=name, email=mail, phone=phone)
    else:
        title = required(data["title"])
        day = day_value(data["day"])
        values = dict(title=title, day=day)
        if table == "events":
            time = data["time"]
            if not re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]", time):
                raise ValueError("Bitte eine gültige Uhrzeit wählen.")
            values.update(time=time, notes=data["notes"].strip()[:1000])
        elif table == "tasks":
            repeat = data["repeat"]
            if repeat not in ("Einmalig", "Täglich", "Wöchentlich"):
                raise ValueError("Bitte eine Wiederholung wählen.")
            values.update(area=required(data["area"]), repeat=repeat)
    record_id = data.get("id", 0)
    if record_id:
        assignments = ",".join(f"{column}=?" for column in values)
        if not db.execute(f"UPDATE {table} SET {assignments} WHERE id=?",
                          (*values.values(), record_id)).rowcount:
            raise ValueError("Eintrag fehlt.")
    else:
        params = ",".join("?" for _ in values)
        db.execute(f"INSERT INTO {table} ({','.join(values)}) VALUES ({params})", tuple(values.values()))


def finish_task(db, record_id):
    task = db.execute("SELECT * FROM tasks WHERE id=?", (record_id,)).fetchone()
    if task is None or task["done"]:
        return
    db.execute("UPDATE tasks SET done=1 WHERE id=?", (record_id,))
    if task["repeat"] != "Einmalig":
        offset = 1 if task["repeat"] == "Täglich" else 7
        next_day = date.fromisoformat(task["day"]) + timedelta(days=offset)
        db.execute("INSERT INTO tasks(title,day,area,repeat) VALUES (?,?,?,?)",
                   (task["title"], next_day.isoformat(), task["area"], task["repeat"]))


def save_round(db, data):
    items = [required(line) for line in data["checks"].splitlines() if line.strip()]
    if not 1 <= len(items) <= 30:
        raise ValueError("Bitte 1 bis 30 Prüfpunkte eingeben.")
    round_id = db.execute("INSERT INTO rounds(title,day) VALUES (?,?)",
                          (required(data["title"]), day_value(data["day"]))).lastrowid
    db.executemany("INSERT INTO checks(round_id,title) VALUES (?,?)",
                   [(round_id, item) for item in items])


def add_supply_request(db, data):
    recipient = required(data["recipient"], 80)
    note = data["note"].strip()
    if len(note) > 400:
        raise ValueError("Die Notiz darf höchstens 400 Zeichen lang sein.")
    quantity = data["quantity"]
    if type(quantity) is not int or not 1 <= quantity <= 999:
        raise ValueError("Bitte eine Menge zwischen 1 und 999 eingeben.")
    if not db.execute("SELECT id FROM stock WHERE id=?", (data["stock_id"],)).fetchone():
        raise ValueError("Diese Artikelvariante ist nicht verfügbar.")
    db.execute("INSERT INTO supply_requests(stock_id,recipient,quantity,note) VALUES (?,?,?,?)",
               (data["stock_id"], recipient, quantity, note))


def run(action, payload):
    data = json.loads(payload)
    try:
        with database(write=action != "state") as db:
            if action == "book":
                booking(db, data)
            elif action == "request_add":
                add_supply_request(db, data)
            elif action == "request_kit":
                recipient = required(data["recipient"], 80)
                items = data["items"]
                if not 1 <= len(items) <= 30:
                    raise ValueError("Bitte mindestens einen Artikel auswählen.")
                for item in items:
                    add_supply_request(db, {**item, "recipient": recipient, "note": ""})
            elif action == "request_remove":
                db.execute("DELETE FROM supply_requests WHERE id=?", (data["id"],))
            elif action == "save" and data["table"] in ("events", "contacts", "tasks"):
                save_record(db, data["table"], data)
            elif action == "round":
                save_round(db, data)
            elif action == "check":
                db.execute("UPDATE checks SET done=? WHERE id=?", (bool(data["done"]), data["id"]))
            elif action == "finish":
                finish_task(db, data["id"])
            elif action == "delete" and data["table"] in ("events", "contacts", "tasks", "rounds"):
                db.execute(f"DELETE FROM {data['table']} WHERE id=?", (data["id"],))
            elif action != "state":
                raise ValueError("Unbekannte Aktion.")
            return json.dumps(state(db), ensure_ascii=False)
    except ValueError as error:
        return json.dumps({"error": str(error)}, ensure_ascii=False)
