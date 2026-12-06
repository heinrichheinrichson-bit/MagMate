"""Local planning and history for inspection rounds."""
from datetime import date, timedelta

from storage import integer, required


DAYS = ("Mo", "Di", "Mi", "Do", "Fr", "Sa", "So")
KINDS = {
    "Vorrat": ("In Ordnung", "Nachfüllen nötig", "Aufgefüllt"),
    "Behälter": ("In Ordnung", "Leerung nötig", "Geleert"),
    "Allgemein": ("In Ordnung", "Maßnahme nötig", "Erledigt"),
}
SCHEMA = """
CREATE TABLE IF NOT EXISTS round_room (
    id INTEGER PRIMARY KEY, hall TEXT NOT NULL, name TEXT NOT NULL,
    UNIQUE(hall, name)
);
CREATE TABLE IF NOT EXISTS round_point (
    id INTEGER PRIMARY KEY, room_id INTEGER NOT NULL REFERENCES round_room(id),
    name TEXT NOT NULL, kind TEXT NOT NULL, weekdays TEXT NOT NULL,
    active INTEGER NOT NULL DEFAULT 1, planned_from TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS round_waste (
    point_id INTEGER PRIMARY KEY REFERENCES round_point(id) ON DELETE CASCADE,
    type_id INTEGER NOT NULL REFERENCES waste_type(id)
);
CREATE TABLE IF NOT EXISTS round_log (
    id INTEGER PRIMARY KEY, point_id INTEGER NOT NULL REFERENCES round_point(id),
    checked_on TEXT NOT NULL, planned_day TEXT, result TEXT NOT NULL, note TEXT NOT NULL,
    place_label TEXT NOT NULL, point_label TEXT NOT NULL,
    UNIQUE(point_id, planned_day)
);
CREATE TABLE IF NOT EXISTS round_followup (
    id INTEGER PRIMARY KEY, log_id INTEGER NOT NULL REFERENCES round_log(id),
    point_id INTEGER NOT NULL REFERENCES round_point(id), closed_on TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS round_one_open_followup ON round_followup(point_id) WHERE closed_on IS NULL;
"""


class RoundsStore:
    def __init__(self, store):
        self.store = store
        with store.connect() as db:
            db.executescript(SCHEMA)
            db.execute("BEGIN IMMEDIATE")
            if db.execute("INSERT OR IGNORE INTO settings VALUES ('abfallarten-1')").rowcount:
                db.executemany("INSERT INTO waste_type(name) VALUES (?)", ((name,) for name in (
                    "Papier", "Kunststoff", "Restmüll", "Ölkontaminierter Abfall",
                    "Sandstrahlstaub", "Schleifstaub", "Schleifmittel")))


    def rooms(self):
        with self.store.connect() as db:
            return list(db.execute("SELECT * FROM round_room ORDER BY hall,name,id"))

    def points(self):
        with self.store.connect() as db:
            return list(db.execute("""SELECT p.*,r.hall,r.name AS room,
                COALESCE(w.type_id,t.id) AS waste_type_id
                FROM round_point p JOIN round_room r ON r.id=p.room_id
                LEFT JOIN round_waste w ON w.point_id=p.id
                LEFT JOIN waste_type t ON p.kind='Behälter' AND p.name=t.name COLLATE NOCASE
                ORDER BY r.hall,r.name,p.name,p.id"""))

    def waste_types(self):
        with self.store.connect() as db:
            return list(db.execute("SELECT id,name FROM waste_type ORDER BY name COLLATE NOCASE"))

    def save_waste_type(self, name, key=None):
        name = required(name, "Abfallart")
        with self.store.connect(write=True) as db:
            if key is None:
                db.execute("INSERT INTO waste_type(name) VALUES (?)", (name,))
            else:
                db.execute("""INSERT OR IGNORE INTO round_waste(point_id,type_id)
                    SELECT p.id,t.id FROM round_point p JOIN waste_type t ON p.name=t.name COLLATE NOCASE
                    WHERE t.id=? AND p.kind='Behälter'""", (key,))
                db.execute("UPDATE waste_type SET name=? WHERE id=?", (name, key))

    def replacements(self):
        with self.store.connect() as db:
            return list(db.execute("""SELECT * FROM waste_replacement ORDER BY
                CASE status WHEN 'Offen' THEN 0 WHEN 'Bestellt' THEN 1 ELSE 2 END,id DESC"""))

    def save_replacement(self, name, amount, note, key=None):
        name = required(name, "Behältertyp")
        count = integer(amount, "Menge", 1)
        note = note.strip()
        if len(note) > 500:
            raise ValueError("Die Notiz darf höchstens 500 Zeichen lang sein.")
        with self.store.connect(write=True) as db:
            if key is None:
                return db.execute("INSERT INTO waste_replacement(name,quantity,note) VALUES (?,?,?)",
                                  (name,count,note)).lastrowid
            if not db.execute("UPDATE waste_replacement SET name=?,quantity=?,note=? WHERE id=?",
                              (name,count,note,key)).rowcount:
                raise ValueError("Dieser Eintrag ist nicht mehr vorhanden.")
            return key

    def replacement_status(self, key, status):
        with self.store.connect(write=True) as db:
            db.execute("UPDATE waste_replacement SET status=? WHERE id=?", (status,key))

    def delete_replacement(self, key):
        with self.store.connect(write=True) as db:
            db.execute("DELETE FROM waste_replacement WHERE id=?", (key,))

    def save_room(self, hall, name, key=None):
        hall, name = required(hall, "Halle / Bereich"), required(name, "Raum / Standort")
        with self.store.connect(write=True) as db:
            if key is None:
                return db.execute("INSERT INTO round_room(hall,name) VALUES (?,?)", (hall, name)).lastrowid
            db.execute("UPDATE round_room SET hall=?,name=? WHERE id=?", (hall, name, key))
            return key

    def save_point(self, room_id, name, kind, days, key=None, *, waste_type=None):
        name = required(name, "Kontrollpunkt")
        if kind not in KINDS or any(day not in range(7) for day in days):
            raise ValueError("Bitte einen gültigen Kontrolltyp und Wochentage wählen.")
        schedule = "".join(str(day) for day in sorted(set(days)))
        with self.store.connect(write=True) as db:
            if key is None:
                key = db.execute("""INSERT INTO round_point(room_id,name,kind,weekdays,planned_from)
                    VALUES (?,?,?,?,?)""", (room_id, name, kind, schedule, date.today().isoformat())).lastrowid
            else:
                db.execute("""UPDATE round_point SET room_id=?,name=?,kind=?,
                    planned_from=CASE WHEN weekdays<>? THEN ? ELSE planned_from END,
                    weekdays=? WHERE id=?""", (room_id, name, kind, schedule, date.today().isoformat(), schedule, key))
            if kind == "Behälter" and waste_type is not None:
                db.execute("""INSERT INTO round_waste(point_id,type_id) VALUES (?,?)
                    ON CONFLICT(point_id) DO UPDATE SET type_id=excluded.type_id""", (key, waste_type))
            else:
                db.execute("DELETE FROM round_waste WHERE point_id=?", (key,))
            return key

    def _delete_scope(self, db, key, room):
        where = "room_id=?" if room else "id=?"
        points = tuple(row["id"] for row in db.execute(f"SELECT id FROM round_point WHERE {where}", (key,)))
        if not points:
            return points, (0, 0, 0)
        markers = ",".join("?" for _ in points)
        logs = db.execute(f"SELECT COUNT(*) FROM round_log WHERE point_id IN ({markers})", points).fetchone()[0]
        measures = db.execute(f"SELECT COUNT(*) FROM round_followup WHERE point_id IN ({markers})", points).fetchone()[0]
        return points, (len(points), logs, measures)

    def deletion_counts(self, key, *, room):
        with self.store.connect() as db:
            return self._delete_scope(db, key, room)[1]

    def delete(self, key, *, room, expected):
        with self.store.connect(write=True) as db:
            points, counts = self._delete_scope(db, key, room)
            if counts != expected:
                raise ValueError("Die Daten haben sich geändert. Bitte öffne die Löschbestätigung erneut.")
            if points:
                markers = ",".join("?" for _ in points)
                db.execute(f"DELETE FROM round_followup WHERE point_id IN ({markers})", points)
                db.execute(f"DELETE FROM round_log WHERE point_id IN ({markers})", points)
                db.execute(f"DELETE FROM round_point WHERE id IN ({markers})", points)
            if room:
                db.execute("DELETE FROM round_room WHERE id=?", (key,))

    def set_active(self, key, active):
        with self.store.connect(write=True) as db:
            if active:
                db.execute("UPDATE round_point SET active=1,planned_from=? WHERE id=?", (date.today().isoformat(), key))
            else:
                db.execute("UPDATE round_point SET active=0 WHERE id=?", (key,))

    def schedule(self, monday):
        last = monday + timedelta(days=6)
        with self.store.connect() as db:
            done = {(row["point_id"], row["planned_day"]): row for row in db.execute(
                "SELECT * FROM round_log WHERE planned_day BETWEEN ? AND ?", (monday.isoformat(), last.isoformat()))}
        result = []
        for point in self.points():
            for offset in range(7):
                day = monday + timedelta(days=offset)
                record = done.get((point["id"], day.isoformat()))
                if record or (point["active"] and str(day.weekday()) in point["weekdays"]
                              and day.isoformat() >= point["planned_from"]):
                    result.append((point, day, record))
        return result

    def check(self, key, result, note, planned=None):
        with self.store.connect(write=True) as db:
            return self._check(db, key, result, note, planned)

    def check_room_ok(self, room_id, planned):
        with self.store.connect(write=True) as db:
            for point in db.execute("SELECT id FROM round_point WHERE room_id=? AND active=1", (room_id,)).fetchall():
                self._check(db, point["id"], "In Ordnung", "", planned.get(point["id"]))

    def _check(self, db, key, result, note, planned):
        today = date.today()
        note = note.strip()
        if len(note) > 500:
            raise ValueError("Die Notiz darf höchstens 500 Zeichen lang sein.")
        point = db.execute("""SELECT p.*,r.hall,r.name AS room FROM round_point p
            JOIN round_room r ON r.id=p.room_id WHERE p.id=? AND p.active=1""", (key,)).fetchone()
        if point is None or result not in KINDS[point["kind"]]:
            raise ValueError("Der Kontrollpunkt oder das Ergebnis ist nicht mehr verfügbar.")
        if planned and (str(planned.weekday()) not in point["weekdays"] or
                        planned.isoformat() < point["planned_from"]):
            raise ValueError("Dieser Prüftermin ist nicht mehr geplant.")
        row = db.execute("""INSERT OR IGNORE INTO round_log(point_id,checked_on,planned_day,result,note,place_label,point_label)
            VALUES (?,?,?,?,?,?,?)""", (key, today.isoformat(), planned.isoformat() if planned else None,
                result, note, f'{point["hall"]} · {point["room"]}', point["name"]))
        if not row.rowcount:
            raise ValueError("Dieser Prüftermin ist bereits erledigt.")
        if result == KINDS[point["kind"]][1]:
            db.execute("INSERT OR IGNORE INTO round_followup(log_id,point_id) VALUES (?,?)", (row.lastrowid, key))
        if result == KINDS[point["kind"]][2]:
            db.execute("UPDATE round_followup SET closed_on=? WHERE point_id=? AND closed_on IS NULL",
                       (today.isoformat(), key))

        return row.lastrowid

    def undo_check(self, log_id):
        with self.store.connect(write=True) as db:
            row = db.execute("""SELECT l.id,f.closed_on FROM round_log l
                LEFT JOIN round_followup f ON f.log_id=l.id
                WHERE l.id=? AND l.id=(SELECT MAX(id) FROM round_log WHERE point_id=l.point_id)""",
                (log_id,)).fetchone()
            if row is None or row["closed_on"]:
                raise ValueError("Diese Kontrolle wurde inzwischen weiterbearbeitet.")
            db.execute("DELETE FROM round_followup WHERE log_id=?", (log_id,))
            db.execute("DELETE FROM round_log WHERE id=?", (log_id,))

    def history(self, room_id=None):
        with self.store.connect() as db:
            return list(db.execute("""SELECT l.*,f.id AS measure_id,f.closed_on FROM round_log l JOIN round_point p ON p.id=l.point_id
                LEFT JOIN round_followup f ON f.log_id=l.id
                WHERE ? IS NULL OR p.room_id=? ORDER BY l.id DESC""", (room_id, room_id)))

    def measures(self):
        with self.store.connect() as db:
            return list(db.execute("""SELECT f.id,f.point_id,p.room_id,l.checked_on,
                r.hall || ' · ' || r.name AS place_label,p.name AS point_label,l.result,l.note
                FROM round_followup f JOIN round_log l ON l.id=f.log_id
                JOIN round_point p ON p.id=f.point_id JOIN round_room r ON r.id=p.room_id
                WHERE f.closed_on IS NULL ORDER BY l.checked_on,f.id"""))

    def close_measure(self, key):
        with self.store.connect(write=True) as db:
            db.execute("UPDATE round_followup SET closed_on=? WHERE id=? AND closed_on IS NULL",
                       (date.today().isoformat(), key))

    def load_examples(self):
        with self.store.connect(write=True) as db:
            if not db.execute("INSERT OR IGNORE INTO settings VALUES ('rundgaenge-muster-1')").rowcount:
                raise ValueError("Die Beispiele sind bereits geladen.")
            examples = []
            for hall in ("Halle 31", "Halle 34", "Halle 79"):
                examples.extend((hall, room, "Vorrat", ("Seife", "Waschsand"))
                                for room in ("Duschräume", "WC"))
                examples.append((hall, "Müllstandort", "Behälter",
                                 ("Restmüll", "Papier", "Plastik", "Ölkontaminierter Abfall")))
            for hall in ("Halle 34", "Halle 79"):
                examples.append((hall, "Sandstrahlen", "Behälter", ("Sandstrahlstaubfass",)))
            for hall, room in (("Halle 34", "Prüfen Adjustage"), ("Halle 34", "Adjustage"), ("Halle 31", "Schleifer")):
                examples.append((hall, room, "Behälter", ("Schleifstaubfass", "Schleifstaubbehälter", "Schleifmittelbehälter")))
            for hall, room, kind, names in examples:
                location = db.execute("INSERT INTO round_room(hall,name) VALUES (?,?)", (hall, "Muster · " + room)).lastrowid
                db.executemany("""INSERT INTO round_point(room_id,name,kind,weekdays,planned_from)
                    VALUES (?,?,?,?,?)""", ((location, name, kind, "04" if name == "Seife" else "2" if name == "Papier" else "",
                                              date.today().isoformat()) for name in names))
