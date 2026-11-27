"""Local inventory and booking storage for MagMate Windows."""
from contextlib import closing, contextmanager
from datetime import datetime
from pathlib import Path
import json
import re
import sqlite3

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
"""
SELECT = """SELECT variant.*, product.name, product.category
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


class Store:
    def __init__(self, path, demo_path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.executescript(SCHEMA)
            db.execute("BEGIN IMMEDIATE")
            if db.execute("INSERT OR IGNORE INTO settings VALUES ('initialisiert')").rowcount:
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
                                         "Anfangsbestand", quantity, quantity, "Demodaten")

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

    def _product(self, db, name, category):
        db.execute("INSERT OR IGNORE INTO product(name,category) VALUES (?,?)", (name, category))
        return db.execute("SELECT id FROM product WHERE name=? AND category=?", (name, category)).fetchone()[0]

    def _record(self, db, row_id, kind, amount, balance, note):
        db.execute("INSERT INTO movement(variant_id,at,kind,amount,balance,note) VALUES (?,?,?,?,?,?)",
                   (row_id, datetime.now().astimezone().isoformat(timespec="seconds"), kind, amount, balance, note))

    def add(self, name, category, labels, shelf, initial, threshold, target, product_id=None):
        if product_id is None:
            name, category = required(name, "Artikelname"), required(category, "Kategorie")
        labels = [required(label, "Variante") for label in labels.split(",") if label.strip()]
        if not labels or len(labels) > 50:
            raise ValueError("Bitte 1 bis 50 Varianten oder Größen eingeben.")
        if len(set(label.casefold() for label in labels)) != len(labels):
            raise ValueError("Eine Variante wurde mehrfach eingegeben.")
        shelf = shelf_code(shelf)
        initial = integer(initial, "Anfangsbestand")
        threshold, target = self._limits(threshold, target)
        ids = []
        try:
            with self.connect(write=True) as db:
                if product_id is None:
                    product_id = self._product(db, name, category)
                elif not db.execute("SELECT 1 FROM product WHERE id=?", (product_id,)).fetchone():
                    raise ValueError("Der Artikel ist nicht mehr vorhanden.")
                for label in labels:
                    row_id = db.execute(
                        """INSERT INTO variant(product_id,label,shelf,code,quantity,threshold,target)
                           VALUES (?,?,?,?,?,?,?)""",
                        (product_id, label, shelf, "", initial, threshold, target)).lastrowid
                    db.execute("UPDATE variant SET code=? WHERE id=?", (f"ART-W{row_id:06}", row_id))
                    if initial:
                        self._record(db, row_id, "Anfangsbestand", initial, initial, "")
                    ids.append(row_id)
        except sqlite3.IntegrityError:
            raise ValueError("Diese Variante gibt es in dem Artikel bereits. Du kannst sie im Lager oder Archiv öffnen.") from None
        return ids

    def _limits(self, threshold, target):
        threshold, target = integer(threshold, "Meldebestand"), integer(target, "Auffüllziel")
        if target <= threshold:
            raise ValueError("Das Auffüllziel muss über dem Meldebestand liegen.")
        return threshold, target

    def edit(self, row_id, name, category, label, shelf, threshold, target):
        name, category = required(name, "Artikelname"), required(category, "Kategorie")
        label, shelf = required(label, "Variante"), shelf_code(shelf)
        threshold, target = self._limits(threshold, target)
        try:
            with self.connect(write=True) as db:
                item = db.execute("SELECT product_id FROM variant WHERE id=?", (row_id,)).fetchone()
                if item is None:
                    raise ValueError("Variante fehlt.")
                db.execute("UPDATE product SET name=?, category=? WHERE id=?", (name, category, item["product_id"]))
                db.execute("UPDATE variant SET label=?, shelf=?, threshold=?, target=? WHERE id=?",
                           (label, shelf, threshold, target, row_id))
        except sqlite3.IntegrityError:
            raise ValueError("Artikel und Kategorie oder die Variante sind bereits vergeben.") from None

    def archive(self, row_id, archived):
        with self.connect(write=True) as db:
            db.execute("UPDATE variant SET archived=? WHERE id=?", (int(archived), row_id))

    def book(self, row_id, kind, amount, note=""):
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
            row = db.execute("SELECT quantity,archived FROM variant WHERE id=?", (row_id,)).fetchone()
            if row is None or row["archived"]:
                raise ValueError("Wähle eine aktive Variante.")
            old = row["quantity"]
            new = amount if kind == "Inventurkorrektur" else old + (amount if kind == "Zugang" else -amount)
            if not 0 <= new <= MAX:
                raise ValueError("Die Menge übersteigt den verfügbaren Bestand." if new < 0 else "Der Bestand wäre zu groß.")
            if new == old:
                raise ValueError("Der gezählte Bestand entspricht bereits dem gebuchten Bestand.")
            db.execute("UPDATE variant SET quantity=? WHERE id=?", (new, row_id))
            self._record(db, row_id, kind, new - old, new, note)
            return new

    def movements(self):
        with self.connect() as db:
            return list(db.execute("""SELECT movement.*, product.name, variant.label, variant.code
                                      FROM movement JOIN variant ON variant.id=movement.variant_id
                                      JOIN product ON product.id=variant.product_id ORDER BY movement.id DESC"""))

    def backup(self, destination):
        destination = Path(destination)
        if destination.resolve() == self.path.resolve():
            raise ValueError("Wähle einen anderen Dateinamen als die laufende Datenbank.")
        with self.connect() as source, closing(sqlite3.connect(destination)) as target:
            source.backup(target)
