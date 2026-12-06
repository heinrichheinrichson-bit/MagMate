"""Windows interface for scheduled and additional inspections."""
from datetime import date, timedelta
import sqlite3
import tkinter as tk
from tkinter import messagebox, ttk

from rounds_store import DAYS, KINDS, RoundsStore


class RoundsPage:
    def __init__(self, app):
        self.app = app
        self.store = RoundsStore(app.store)
        self.view = "Wochenplan"
        self.monday = date.today() - timedelta(days=date.today().weekday())
        self.room_id = None
        self.point_id = None
        self.planned = None

    def go(self, view):
        self.view = view
        self.app.render()

    def render(self):
        app = self.app
        app.heading("Rundgänge", "Kontrollen planen, vor Ort erfassen und Maßnahmen nachhalten.")
        tabs = tk.Frame(app.content, bg=app.content.cget("bg"))
        tabs.pack(fill="x", pady=(0, 10))
        for title in ("Wochenplan", "Räume & Kontrollpunkte", "Offene Maßnahmen", "Verlauf"):
            app.button(tabs, title, lambda page=title: self.go(page),
                       "#135f50" if title == self.view else "#ffffff",
                       "#ffffff" if title == self.view else "#172e32").pack(side="left", padx=(0, 5))
        {"Wochenplan": self.week, "Räume & Kontrollpunkte": self.rooms,
         "Offene Maßnahmen": self.measures, "Verlauf": self.history}[self.view]()

    def week(self):
        app = self.app
        row = tk.Frame(app.content, bg=app.content.cget("bg"))
        row.pack(fill="x", pady=(0, 8))
        for title, offset in (("Vorige Woche", -1), ("Diese Woche", 0), ("Nächste Woche", 1)):
            app.button(row, title, lambda step=offset: self.move(step)).pack(side="left", padx=(0, 4))
        end = self.monday + timedelta(days=6)
        app.text(row, f"{self.monday:%d.%m.} – {end:%d.%m.%Y}", 12, "bold").pack(side="right")
        entries = self.store.schedule(self.monday)
        entries.sort(key=lambda item: (item[1], item[0]["hall"], item[0]["room"], item[0]["name"]))
        today = date.today()
        records = []
        for i, (point, day, log) in enumerate(entries):
            status = "Geprüft" if log else "Überfällig" if day < today else "Heute fällig" if day == today else "Geplant"
            records.append((str(i), (f"{DAYS[day.weekday()]} {day:%d.%m.}", point["hall"], point["room"],
                                    point["name"], status), "low" if status == "Überfällig" else ""))
        if not records:
            app.text(app.content, "In dieser Woche sind keine Kontrollen geplant. Wochentage legst du bei den Kontrollpunkten fest.",
                     wraplength=560).pack(anchor="w", pady=6)
            app.button(app.content, "Räume & Kontrollpunkte öffnen",
                       lambda: self.go("Räume & Kontrollpunkte")).pack(anchor="w", pady=(0, 7))
        actions = tk.Frame(app.content, bg=app.content.cget("bg"))
        actions.pack(side="bottom", fill="x", pady=(8, 0))

        def open_room(index):
            point, day, log = entries[index]
            self.room_id, self.point_id = point["room_id"], point["id"]
            self.planned = None if log else (point["id"], day)
            self.go("Räume & Kontrollpunkte")

        table = app.make_table(app.content, [("day","Prüftag",85), ("hall","Halle",90), ("room","Raum",130),
            ("point","Kontrollpunkt",175), ("status","Status",94)], records, on_open=open_room)
        table.pack(fill="both", expand=True)
        if records:
            table.tree.selection_set("0")
            def launch():
                if table.tree.selection():
                    open_room(int(table.tree.selection()[0]))
            app.button(actions, "Raum öffnen", launch, "#135f50", "#ffffff").pack(side="right")

    def move(self, offset):
        today = date.today()
        self.monday = self.monday + timedelta(weeks=offset) if offset else today - timedelta(days=today.weekday())
        self.app.render()

    def rooms(self):
        app = self.app
        rooms = {f'{room["hall"]} · {room["name"]}': room for room in self.store.rooms()}
        bar = tk.Frame(app.content, bg=app.content.cget("bg"))
        bar.pack(fill="x", pady=(0, 8))
        app.button(bar, "Neuer Raum", self.edit_room).pack(side="left")
        if not rooms:
            app.button(bar, "Beispiele laden", self.examples).pack(side="left", padx=5)
            app.text(app.content, "Lege einen Raum an oder lade die Muster für Halle 31, 34 und 79.").pack(anchor="w")
            return
        selected = next((name for name, row in rooms.items() if row["id"] == self.room_id), next(iter(rooms)))
        self.room_id = rooms[selected]["id"]
        selector = ttk.Combobox(bar, state="readonly", values=list(rooms), width=30)
        selector.set(selected)
        selector.pack(side="left", fill="x", expand=True, padx=6)
        def select(_):
            self.room_id, self.point_id, self.planned = rooms[selector.get()]["id"], None, None
            app.render()
        selector.bind("<<ComboboxSelected>>", select)
        app.button(bar, "Raum bearbeiten", lambda: self.edit_room(rooms[selected])).pack(side="right")
        today = date.today()
        week = self.store.schedule(today - timedelta(days=today.weekday()))
        pending = {}
        for point, day, record in week:
            if not record and point["active"] and day <= today:
                pending.setdefault(point["id"], day)
        logs = {}
        for log in self.store.history(self.room_id):
            logs.setdefault(log["point_id"], log)
        points = {str(point["id"]): point for point in self.store.points() if point["room_id"] == self.room_id}
        records = []
        for key, point in sorted(points.items(), key=lambda item: (not item[1]["active"], item[1]["id"] not in pending)):
            plan = " ".join(DAYS[int(day)] for day in point["weekdays"]) or "Ohne Wochenplan"
            log = logs.get(point["id"])
            status = "Deaktiviert" if not point["active"] else "Fällig" if point["id"] in pending else "–"
            records.append((key, (point["name"], plan, date.fromisoformat(log["checked_on"]).strftime("%d.%m.") if log else "–", status),
                           "low" if status == "Fällig" else ""))
        active = [point for point in points.values() if point["active"]]
        summary = tk.Frame(app.content, bg=app.content.cget("bg"))
        summary.pack(fill="x", pady=(0, 7))
        app.text(summary, f"{sum(point['id'] in pending for point in active)} fällig · {len(active)} aktive Kontrollpunkte",
                 size=10).pack(side="left")
        if active:
            app.button(summary, "Alle geprüft und in Ordnung", lambda: self.room_ok(len(active), pending)).pack(side="right")
        actions = tk.Frame(app.content, bg=app.content.cget("bg"))
        actions.pack(side="bottom", fill="x", pady=(7, 0))
        table = app.make_table(app.content, [("name","Kontrollpunkt",230), ("days","Prüftage",155),
            ("checked","Zuletzt geprüft",105), ("status","Status",90)], records)
        table.pack(fill="both", expand=True)

        def refresh():
            for child in actions.winfo_children():
                child.destroy()
            app.button(actions, "Neuer Kontrollpunkt", self.edit_point).pack(side="left")
            keys = table.tree.selection()
            if not keys:
                return
            point = points[keys[0]]
            self.point_id = point["id"]
            planned = self.planned[1] if self.planned and self.planned[0] == self.point_id else pending.get(self.point_id)
            if point["active"]:
                app.button(actions, "Prüfen", lambda: self.check(point, planned), "#135f50", "#ffffff").pack(side="right")
            app.button(actions, "Deaktivieren" if point["active"] else "Aktivieren",
                       lambda: self.change_active(point)).pack(side="right", padx=4)
            app.button(actions, "Bearbeiten", lambda: self.edit_point(point)).pack(side="right")

        if points:
            key = str(self.point_id)
            table.tree.selection_set(key if key in points else records[0][0])
        table.tree.bind("<<TreeviewSelect>>", lambda _: refresh())
        refresh()

    def room_ok(self, count, pending):
        if not messagebox.askyesno("Raum geprüft",
            f"Alle {count} aktiven Punkte als geprüft und in Ordnung erfassen? "
            "Fällige Prüftermine dieser Woche werden dabei erledigt.", parent=self.app):
            return
        self.planned = None
        self.run(lambda: self.store.check_room_ok(self.room_id, pending), "Kontrollen gespeichert.")

    def examples(self):
        self.run(self.store.load_examples, "Muster geladen. Wochentage kannst du je Kontrollpunkt einstellen.")

    def edit_room(self, room=None):
        app = self.app
        values = dict(room or {})
        def save():
            self.room_id = self.store.save_room(hall.get(), name.get(), values.get("id"))
            self.point_id, self.planned = None, None
            app.render()
            app.notice.set("Raum gespeichert.")
        win, form = app.dialog("Raum bearbeiten" if room else "Neuer Raum",
                               "Halle und Raum frei benennen.", "Speichern", save)
        hall, focus = app.field(form, "Halle / Bereich", values.get("hall", ""), row=0)
        name, _ = app.field(form, "Raum / Standort", values.get("name", ""), row=1)
        app.open_dialog(win, focus)

    def edit_point(self, point=None):
        app = self.app
        item = dict(point or {})
        rooms = {f'{room["hall"]} · {room["name"]}': room["id"] for room in self.store.rooms()}
        room_name = next(name for name, key in rooms.items() if key == item.get("room_id", self.room_id))
        days = [tk.BooleanVar(value=str(i) in item.get("weekdays", "")) for i in range(7)]
        def save():
            self.room_id = rooms[place.get()]
            self.point_id = self.store.save_point(self.room_id, name.get(), kind.get(),
                [i for i, flag in enumerate(days) if flag.get()], item.get("id"))
            self.planned = None
            app.render()
            app.notice.set("Kontrollpunkt gespeichert.")
        win, form = app.dialog("Kontrollpunkt bearbeiten" if point else "Neuer Kontrollpunkt",
            "Wähle die festen Prüftage. Ohne Prüftag bleibt der Punkt als Zusatzkontrolle im Raum verfügbar.",
            "Speichern", save)
        name, focus = app.field(form, "Kontrollpunkt", item.get("name", ""), row=0)
        place, place_control = app.field(form, "Raum", room_name, options=list(rooms), row=1)
        kind, kind_control = app.field(form, "Kontrolltyp", item.get("kind", "Allgemein"), options=list(KINDS), row=2)
        place_control.configure(state="readonly")
        kind_control.configure(state="readonly")
        strip = tk.Frame(form, bg=form.cget("bg"))
        strip.grid(row=6, columnspan=2, sticky="w")
        for day, flag in zip(DAYS, days):
            ttk.Checkbutton(strip, text=day, variable=flag).pack(side="left", padx=(0, 7))
        app.open_dialog(win, focus)

    def change_active(self, point):
        def change():
            self.store.set_active(point["id"], not point["active"])
            self.planned = None
        self.run(change, "Kontrollpunkt aktualisiert.")

    def check(self, point, planned):
        app = self.app
        outcomes = KINDS[point["kind"]]
        def save():
            self.store.check(point["id"], result.get(), note.get(), planned if fulfill.get() else None)
            self.planned = None
            app.render()
            app.notice.set("Kontrolle gespeichert.")
        win, form = app.dialog(point["name"], f'{point["hall"]} · {point["room"]}', "Kontrolle speichern", save)
        result, selector = app.field(form, "Ergebnis", outcomes[0], options=outcomes, row=0)
        selector.configure(state="readonly")
        note, _ = app.field(form, "Notiz (optional)", row=1)
        fulfill = tk.BooleanVar(value=planned is not None and planned <= date.today())
        if planned:
            ttk.Checkbutton(form, text=f"Prüftermin am {planned:%d.%m.%Y} erledigen",
                            variable=fulfill).grid(row=4, columnspan=2, sticky="w")
        else:
            app.text(form, "Zusatzkontrolle · Die Wochenplanung bleibt unverändert.", size=10).grid(row=4, columnspan=2, sticky="w")
        app.open_dialog(win, selector)

    def measures(self):
        app = self.app
        measures = {str(row["id"]): row for row in self.store.measures()}
        detail = app.card(app.content)
        detail.pack(side="bottom", fill="x", pady=(7, 0))
        if not measures:
            app.text(app.content, "Keine offenen Maßnahmen.").pack(anchor="w")
            return
        table = app.make_table(app.content, [("place","Ort",170), ("point","Kontrollpunkt",155),
            ("action","Nötige Maßnahme",125), ("day","Seit",85)], [(key, (
            row["place_label"], row["point_label"], row["result"], date.fromisoformat(row["checked_on"]).strftime("%d.%m.")), "")
            for key, row in measures.items()])
        table.pack(fill="both", expand=True)

        def refresh(_=None):
            for child in detail.winfo_children():
                child.destroy()
            keys = table.tree.selection()
            if not keys:
                return
            row = measures[keys[0]]
            app.button(detail, "Als erledigt markieren", lambda: self.run(
                lambda: self.store.close_measure(row["id"]), "Maßnahme erledigt."), "#135f50", "#ffffff").pack(side="right", padx=7, pady=6)
            if row["note"]:
                app.text(detail, row["note"], bg="#ffffff", wraplength=320).pack(side="left", padx=8)
        table.tree.selection_set(next(iter(measures)))
        table.tree.bind("<<TreeviewSelect>>", refresh)
        refresh()

    def history(self):
        app = self.app
        records = [(str(row["id"]), (date.fromisoformat(row["checked_on"]).strftime("%d.%m.%Y"),
            row["place_label"], row["point_label"], row["result"],
            "Erledigt" if row["closed_on"] else "Offen" if row["measure_id"] else "–", row["note"]), "")
            for row in self.store.history()]
        if not records:
            app.text(app.content, "Noch keine Kontrollen erfasst.").pack(anchor="w")
            return
        app.make_table(app.content, [("day","Geprüft am",90), ("place","Ort",130), ("point","Kontrollpunkt",135),
            ("result","Ergebnis",110), ("measure","Maßnahme",85), ("note","Notiz",100)], records).pack(fill="both", expand=True)

    def run(self, action, message):
        try:
            action()
        except (ValueError, sqlite3.Error) as error:
            messagebox.showerror("Rundgänge", str(error), parent=self.app)
            return
        self.app.render()
        self.app.notice.set(message)
