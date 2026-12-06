"""Windows interface for scheduled and additional inspections."""
from datetime import date, timedelta
import sqlite3
from appearance import theme
import tkinter as tk
from tkinter import messagebox, ttk

from rounds_store import DAYS, KINDS, RoundsStore


class RoundsPage:
    def __init__(self, app):
        self.app = app
        self.store = RoundsStore(app.store)
        self.view = "Heute"
        self.last_quick = None
        self.measure_id = None
        self.waste_filter = tk.StringVar(value="")
        self.waste_sort = ("place", False)
        self.room_scroll = {}
        self.monday = date.today() - timedelta(days=date.today().weekday())
        self.room_id = None
        self.point_id = None
        self.planned = None

    def go(self, view):
        self.view = view
        self.app.render()

    def open_measures(self, key=None):
        self.measure_id = key
        self.view = "Maßnahmen"
        self.app.show("Rundgänge")

    def open_today(self):
        self.view = "Heute"
        self.app.show("Rundgänge")

    def due_rooms(self, pending):
        counts = {}
        for point in self.store.points():
            if point["id"] in pending:
                room_id = point["room_id"]
                counts[room_id] = counts.get(room_id, 0) + 1
        return counts

    def render(self):
        app = self.app
        app.heading("Rundgänge", "Kontrollen planen, vor Ort erfassen und Maßnahmen nachhalten.")
        tabs = tk.Frame(app.content, bg=app.content.cget("bg"))
        tabs.pack(fill="x", pady=(0, 10))
        for title in ("Heute", "Räume", "Wochenplan", "Maßnahmen", "Verlauf"):
            app.button(tabs, title, lambda page=title: self.go(page),
                       theme.accent if title == self.view else theme.paper,
                       theme.on_accent if title == self.view else theme.ink).pack(side="left", padx=(0, 5))
        {"Heute": self.today, "Wochenplan": self.week, "Räume": self.rooms,
         "Maßnahmen": self.measures, "Verlauf": self.history}[self.view]()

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
                       lambda: self.go("Räume")).pack(anchor="w", pady=(0, 7))
        actions = tk.Frame(app.content, bg=app.content.cget("bg"))
        actions.pack(side="bottom", fill="x", pady=(8, 0))

        def open_room(index):
            point, day, log = entries[index]
            self.room_id, self.point_id = point["room_id"], point["id"]
            self.planned = None if log else (point["id"], day)
            self.go("Räume")

        table = app.make_table(app.content, [("day","Prüftag",85), ("hall","Halle",90), ("room","Raum",130),
            ("point","Kontrollpunkt",175), ("status","Status",94)], records, on_open=open_room)
        table.pack(fill="both", expand=True)
        if records:
            table.tree.selection_set("0")
            def launch():
                if table.tree.selection():
                    open_room(int(table.tree.selection()[0]))
            app.button(actions, "Raum öffnen", launch, theme.accent, theme.on_accent).pack(side="right")

    def move(self, offset):
        today = date.today()
        self.monday = self.monday + timedelta(weeks=offset) if offset else today - timedelta(days=today.weekday())
        self.app.render()

    def pending(self):
        today = date.today()
        week = self.store.schedule(today - timedelta(days=today.weekday()))
        pending = {}
        for point, day, record in week:
            if not record and point["active"] and day <= today:
                pending.setdefault(point["id"], day)
        return pending

    def today(self):
        app = self.app
        pending = self.pending()
        rooms = self.store.rooms()
        counts = self.due_rooms(pending)
        measures = self.store.measures()
        open_counts = {}
        for item in measures:
            room_id = item["room_id"]
            open_counts[room_id] = open_counts.get(room_id, 0) + 1
        summary = app.card(app.content)
        summary.pack(fill="x", pady=(0, 10))
        app.text(summary, f"{len(pending)} fällige Kontrollpunkte · {len(measures)} offene Maßnahmen",
                 15, "bold", theme.paper).pack(anchor="w", padx=12, pady=(8, 2))
        app.text(summary, "Räume mit fälligen Kontrollen dieser Woche oder offenen Maßnahmen.",
                 10, bg=theme.paper).pack(anchor="w", padx=12, pady=(0, 8))
        if not counts and not open_counts:
            app.text(app.content, "Keine fälligen Kontrollen oder offenen Maßnahmen.").pack(anchor="w", pady=6)
            app.button(app.content, "Alle Räume öffnen", lambda: self.go("Räume")).pack(anchor="w")
            return

        def open_room(key):
            self.room_id, self.point_id, self.planned = key, None, None
            self.go("Räume")

        table = app.make_table(app.content, [("hall","Halle",120), ("room","Raum / Standort",230),
                                  ("count","Fällige Punkte",100), ("open","Maßnahmen offen",120)],
            [(str(room["id"]), (room["hall"], room["name"], counts.get(room["id"], 0),
                              open_counts.get(room["id"], 0)), "")
             for room in rooms if room["id"] in counts or room["id"] in open_counts], on_open=open_room)
        actions = tk.Frame(app.content, bg=app.content.cget("bg"))
        actions.pack(side="bottom", fill="x", pady=(8, 0))
        table.pack(fill="both", expand=True)
        table.tree.selection_set(table.tree.get_children()[0])
        def click(event):
            key = table.tree.identify_row(event.y)
            if key:
                open_room(int(key))
        table.tree.bind("<ButtonRelease-1>", click)
        def launch():
            if table.tree.selection():
                open_room(int(table.tree.selection()[0]))
        app.button(actions, "Raum öffnen", launch, theme.accent, theme.on_accent).pack(side="right")

    def rooms(self):
        app = self.app
        rooms = {room["id"]: room for room in self.store.rooms()}
        bar = tk.Frame(app.content, bg=app.content.cget("bg"))
        bar.pack(fill="x", pady=(0, 8))
        app.button(bar, "Neuer Raum", self.edit_room).pack(side="left")
        if not rooms:
            app.button(bar, "Beispiele laden", self.examples).pack(side="left", padx=5)
            app.text(app.content, "Lege einen Raum an oder lade die Muster für Halle 31, 34 und 79.").pack(anchor="w")
            return
        if self.room_id not in rooms:
            self.room_id = next(iter(rooms))
        room = rooms[self.room_id]
        if self.last_quick is not None:
            app.button(bar, "Letzte Kontrolle rückgängig", self.undo).pack(side="right")

        layout = tk.Frame(app.content, bg=app.content.cget("bg"))
        layout.pack(fill="both", expand=True)
        nav = app.card(layout)
        nav.pack(side="left", fill="y", padx=(0, 9))
        nav_tree = ttk.Treeview(nav, show="tree", selectmode="browse")
        nav_tree.column("#0", width=185, stretch=False)
        nav_scroll = ttk.Scrollbar(nav, orient="vertical", command=nav_tree.yview)
        nav_tree.configure(yscrollcommand=nav_scroll.set)
        nav_scroll.pack(side="right", fill="y")
        nav_tree.pack(side="left", fill="y")
        points = self.store.points()
        pending = self.pending()
        halls = {}
        for item in rooms.values():
            hall = item["hall"]
            if hall not in halls:
                halls[hall] = nav_tree.insert("", "end", text=hall, open=hall == room["hall"])
            count = sum(p["room_id"] == item["id"] and p["id"] in pending for p in points)
            suffix = f" · {count} fällig" if count else ""
            nav_tree.insert(halls[hall], "end", iid=f'r{item["id"]}', text=item["name"] + suffix)
        nav_tree.selection_set(f"r{self.room_id}")
        nav_tree.see(f"r{self.room_id}")
        def select(_):
            selected = nav_tree.selection()
            if selected and selected[0].startswith("r"):
                key = int(selected[0][1:])
                if key != self.room_id:
                    self.room_id, self.point_id, self.planned = key, None, None
                    app.render()
        nav_tree.bind("<<TreeviewSelect>>", select)

        surface = app.card(layout)
        surface.pack(side="left", fill="both", expand=True)
        header = tk.Frame(surface, bg=theme.paper)
        header.pack(fill="x", padx=9, pady=7)
        app.text(header, f'{room["hall"]} · {room["name"]}', 14, "bold", theme.paper,
                 wraplength=230).pack(side="left")
        room_actions = tk.Menubutton(header, text="Raum verwalten ▾", bg=theme.paper, relief="flat", padx=5, pady=7)
        menu = tk.Menu(room_actions, tearoff=False)
        menu.add_command(label="Raum bearbeiten", command=lambda: self.edit_room(room))
        menu.add_command(label="Raum löschen", command=lambda: self.delete(room, room=True))
        room_actions.configure(menu=menu)
        room_actions.pack(side="right")
        footer = tk.Frame(surface, bg=theme.paper)
        footer.pack(side="bottom", fill="x", padx=7, pady=5)
        app.button(footer, "Neuer Kontrollpunkt", self.edit_point).pack(side="left")
        selected_points = [point for point in points if point["room_id"] == self.room_id]
        active = [point for point in selected_points if point["active"]]
        if active:
            app.button(footer, "Alle in Ordnung", lambda: self.room_ok(len(active), pending)).pack(side="right")
        canvas = tk.Canvas(surface, bg=theme.background, highlightthickness=0)
        scrollbar = ttk.Scrollbar(surface, orient="vertical", command=canvas.yview)
        scrollbar.pack(side="right", fill="y")
        canvas.pack(fill="both", expand=True, padx=7)
        canvas.configure(yscrollcommand=scrollbar.set)
        listing = tk.Frame(canvas, bg=theme.background)
        slot = canvas.create_window(0, 0, window=listing, anchor="nw")
        canvas.bind("<Configure>", lambda event: canvas.itemconfigure(slot, width=event.width))
        listing.bind("<Configure>", lambda _: canvas.configure(scrollregion=canvas.bbox("all")))
        logs = {}
        for log in self.store.history(self.room_id):
            logs.setdefault(log["point_id"], log)
        open_points = {row["point_id"]: row for row in self.store.measures()}
        for point in sorted(selected_points, key=lambda p: (not p["active"], p["id"] not in pending,
                                                            p["id"] not in open_points)):
            key = point["id"]
            planned = self.planned[1] if self.planned and self.planned[0] == key else pending.get(key)
            self.point_card(listing, point, planned, logs.get(key), open_points.get(key))
        if not selected_points:
            app.text(listing, "Für diesen Raum gibt es noch keine Kontrollpunkte.").pack(anchor="w", padx=8, pady=9)

        room_id = self.room_id
        fraction = self.room_scroll.get(room_id, 0)
        canvas.after_idle(lambda: canvas.yview_moveto(fraction))
        def remember(first, last):
            self.room_scroll[room_id] = float(first)
            scrollbar.set(first, last)
        canvas.configure(yscrollcommand=remember)
        def wheel(event):
            canvas.yview_scroll(-int(event.delta / 120), "units")
        def bind_scroll(widget):
            widget.bind("<MouseWheel>", wheel)
            for child in widget.winfo_children():
                bind_scroll(child)
        bind_scroll(canvas)

    def point_card(self, listing, point, planned, log, measure):
        app = self.app
        panel = app.card(listing)
        panel.pack(fill="x", padx=5, pady=4)
        head = tk.Frame(panel, bg=theme.paper)
        head.pack(fill="x", padx=7, pady=(5, 0))
        app.text(head, point["name"], 12, "bold", theme.paper, wraplength=220).pack(side="left")
        status = "Deaktiviert" if not point["active"] else "Fällig" if planned and planned <= date.today() else ""
        if measure:
            status = f"{status} · Maßnahme offen" if status else "Maßnahme offen"
        if status:
            app.text(head, status, 10, "bold", theme.amber).pack(side="right")
        plan = " ".join(DAYS[int(day)] for day in point["weekdays"]) or "Ohne Prüftag"
        last = f'Zuletzt {date.fromisoformat(log["checked_on"]):%d.%m.} · {log["result"]}' if log else "Noch ungeprüft"
        app.text(panel, f"{plan}  |  {last}", 10, bg=theme.paper, wraplength=350).pack(anchor="w", padx=7, pady=3)
        if measure:
            app.button(panel, f'{measure["result"]} · Maßnahme öffnen',
                       lambda: self.open_measures(measure["id"])).pack(anchor="w", padx=5)
        actions = tk.Frame(panel, bg=theme.paper)
        actions.pack(fill="x", padx=5, pady=(0, 5))
        if point["active"]:
            ok, issue, _ = KINDS[point["kind"]]
            app.button(actions, "✓ " + ok, lambda: self.quick(point, ok, planned),
                       theme.accent, theme.on_accent).pack(side="left")
            app.button(actions, issue, lambda: self.quick(point, issue, planned)).pack(side="left", padx=(3, 0))
        menu_button = tk.Menubutton(actions, text="Mehr …", bg=theme.paper, relief="flat", padx=5, pady=7)
        menu = tk.Menu(menu_button, tearoff=False)
        if point["active"]:
            menu.add_command(label="Mit Notiz / weiteres Ergebnis", command=lambda: self.check(point, planned))
        menu.add_command(label="Bearbeiten", command=lambda: self.edit_point(point))
        menu.add_command(label="Deaktivieren" if point["active"] else "Aktivieren",
                         command=lambda: self.change_active(point))
        menu.add_separator()
        menu.add_command(label="Kontrollpunkt löschen", command=lambda: self.delete(point, room=False))
        menu_button.configure(menu=menu)
        menu_button.pack(side="right")

    def quick(self, point, result, planned):
        def save():
            self.last_quick = self.store.check(point["id"], result, "",
                planned if planned and planned <= date.today() else None)
            self.planned = None
        self.run(save, f'{point["name"]} · {result}')

    def undo(self):
        def revert():
            self.store.undo_check(self.last_quick)
            self.last_quick = None
        self.run(revert, "Letzte Kontrolle rückgängig gemacht.")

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

    def edit_point(self, point=None, *, waste=False):
        app = self.app
        item = dict(point or {})
        rooms = {}
        for room in self.store.rooms():
            caption = f'{room["hall"]} · {room["name"]}'
            if caption in rooms:
                caption += f' (Nr. {room["id"]})'
            rooms[caption] = room["id"]
        if not rooms:
            messagebox.showinfo("Standort fehlt", "Lege zuerst unter Rundgänge → Räume den gewünschten Standort an.", parent=app)
            return
        room_name = next((name for name, key in rooms.items() if key == item.get("room_id", self.room_id)), "")
        days = [tk.BooleanVar(value=str(i) in item.get("weekdays", "")) for i in range(7)]
        types = {row["name"]: row["id"] for row in self.store.waste_types()}
        chosen_type = next((name for name, key in types.items() if key == item.get("waste_type_id")), "")
        def save():
            if place.get() not in rooms:
                raise ValueError("Bitte einen Raum oder Standort auswählen.")
            if waste and classification.get() not in types:
                raise ValueError("Bitte eine Abfallart auswählen.")
            self.room_id = rooms[place.get()]
            self.point_id = self.store.save_point(self.room_id, name.get() or classification.get(), kind.get(),
                [i for i, flag in enumerate(days) if flag.get()], item.get("id"), waste_type=types.get(classification.get()))
            self.planned = None
            app.render()
            app.notice.set("Behälter gespeichert." if waste else "Kontrollpunkt gespeichert.")
        title = ("Behälter bearbeiten" if point else "Neuer Behälter") if waste else (
                 "Kontrollpunkt bearbeiten" if point else "Neuer Kontrollpunkt")
        win, form = app.dialog(title, "Ohne Prüftag bleibt der Punkt als Zusatzkontrolle verfügbar.",
                               "Speichern", save)
        name, focus = app.field(form, "Bezeichnung (optional)" if waste else "Kontrollpunkt",
                               item.get("name", ""), options=None if waste else list(types), row=0)
        place, place_control = app.field(form, "Raum / Standort", room_name, options=list(rooms), row=1)
        if waste:
            kind = tk.StringVar(value="Behälter")
        else:
            kind, kind_control = app.field(form, "Kontrolltyp", item.get("kind", "Allgemein"),
                                           options=list(KINDS), row=2)
            kind_control.configure(state="readonly")
        classification, type_control = app.field(form, "Abfallart" if waste else "Abfallart (optional)",
            chosen_type, options=list(types) if waste else ["", *types], row=2 if waste else 3)
        type_control.configure(state="readonly")
        place_control.configure(state="readonly")
        def select_type(_):
            if classification.get():
                kind.set("Behälter")
        def pick_name(_):
            classification.set(name.get())
            kind.set("Behälter")
        type_control.bind("<<ComboboxSelected>>", select_type)
        if not waste:
            focus.bind("<<ComboboxSelected>>", pick_name)
        strip = tk.Frame(form, bg=form.cget("bg"))
        strip.grid(row=6 if waste else 8, columnspan=2, sticky="w")
        for day, flag in zip(DAYS, days):
            ttk.Checkbutton(strip, text=day, variable=flag).pack(side="left", padx=(0, 7))
        app.open_dialog(win, type_control if waste else focus)

    def waste(self):
        app = self.app
        app.heading("Standortbehälter", "Behälter aus den Rundgängen und offene Leerungen.",
                    [("Zur Müllinsel", lambda: app.waste_page.go("Übersicht"), False),
                     ("Abfallarten", self.waste_types, False),
                     ("Neuer Behälter", lambda: self.edit_point(waste=True), True)])
        rows = {str(p["id"]): p for p in self.store.points() if p["waste_type_id"] is not None}
        types = {row["id"]: row["name"] for row in self.store.waste_types()}
        measures = {row["point_id"]: row for row in self.store.measures()}
        filters = tk.Frame(app.content, bg=app.content.cget("bg"))
        filters.pack(fill="x", pady=(0, 8))
        app.text(filters, "Abfallart").pack(side="left", padx=(0, 6))
        all_label = "Alle Abfallarten"
        choices = {all_label: None}
        for type_id, name in types.items():
            label = name
            if label == all_label:
                label += " (Filter)"
                while label in types.values():
                    label += " (Filter)"
            choices[label] = type_id
        filter_id = next((name for name, key in choices.items() if str(key) == self.waste_filter.get()), all_label)
        selector = ttk.Combobox(filters, values=list(choices), state="readonly", width=25)
        selector.set(filter_id)
        selector.pack(side="left")
        footer = tk.Frame(app.content, bg=app.content.cget("bg"))
        footer.pack(side="bottom", fill="x", pady=(7, 0))
        columns = [("place","Raum / Standort",170), ("name","Behälter",145),
                   ("type","Abfallart",105), ("status","Status",104)]
        table = app.make_table(app.content, columns, (),
            on_open=lambda key: self.edit_point(rows[str(key)], waste=True))
        table.pack(fill="both", expand=True)
        def selected(_=None):
            for child in footer.winfo_children():
                child.destroy()
            keys = table.tree.selection()
            if not keys:
                message = ("Keine Behälter für diese Abfallart." if rows else
                           "Lege einen Behälter an oder wähle eine Abfallart im Rundgang.")
                app.text(footer, message).pack(side="left")
                return
            row = rows[keys[0]]
            self.point_id = row["id"]
            app.button(footer, "Bearbeiten", lambda: self.edit_point(row, waste=True)).pack(side="left")
            app.button(footer, "Löschen", lambda: self.delete(row, room=False)).pack(side="left", padx=4)
            if row["id"] in measures:
                app.button(footer, "Maßnahme öffnen",
                           lambda: self.open_measures(measures[row["id"]]["id"])).pack(side="right")
        def refill(_=None):
            type_id = choices[selector.get()]
            self.waste_filter.set(str(type_id))
            column, descending = self.waste_sort
            index = next(i for i, (key, _, _) in enumerate(columns) if key == column)
            records = []
            for key, point in rows.items():
                if type_id is not None and point["waste_type_id"] != type_id:
                    continue
                measure = measures.get(point["id"])
                status = measure["result"] if measure else "Aktiv" if point["active"] else "Deaktiviert"
                records.append((key, (f'{point["hall"]} · {point["room"]}', point["name"],
                    types[point["waste_type_id"]], status), "low" if measure else ""))
            records.sort(key=lambda record: record[1][index].casefold(), reverse=descending)
            app.fill_table(table.tree, records)
            for field, title, _ in columns:
                arrow = (" ▼" if descending else " ▲") if field == column else ""
                table.tree.heading(field, text=title + arrow)
            keys = table.tree.get_children()
            if keys:
                key = str(self.point_id)
                table.tree.selection_set(key if key in keys else keys[0])
            selected()

        def sort(field):
            previous, descending = self.waste_sort
            self.waste_sort = (field, not descending if field == previous else False)
            refill()

        for field, _, _ in columns:
            table.tree.heading(field, command=lambda key=field: sort(key))
        selector.bind("<<ComboboxSelected>>", refill)
        table.tree.bind("<<TreeviewSelect>>", selected)
        refill()

    def waste_types(self):
        app = self.app
        items = {row["name"]: row["id"] for row in self.store.waste_types()}
        def save():
            try:
                self.store.save_waste_type(name.get(), items.get(existing.get()))
            except sqlite3.IntegrityError:
                raise ValueError("Diese Abfallart gibt es bereits.") from None
            app.render()
            app.notice.set("Abfallart gespeichert.")
        win, form = app.dialog("Abfallarten", "Zum Umbenennen eine Abfallart wählen. Für eine neue Art die Auswahl leer lassen.",
                               "Speichern", save)
        existing, selector = app.field(form, "Vorhandene Abfallart", options=["", *items], row=0)
        selector.configure(state="readonly")
        name, focus = app.field(form, "Name", row=1)
        selector.bind("<<ComboboxSelected>>", lambda _: name.set(existing.get()))
        app.open_dialog(win, focus)

    def delete(self, item, *, room):
        app = self.app
        key = item["id"]
        subject = "Raum" if room else "Kontrollpunkt"
        try:
            expected = self.store.deletion_counts(key, room=room)
        except sqlite3.Error as error:
            messagebox.showerror("Rundgänge", str(error), parent=app)
            return
        points, logs, measures = expected
        caption = f'{item["hall"]} · {item["name"]}' if room else f'{item["hall"]} · {item["room"]} · {item["name"]}'
        related = ([f"Kontrollpunkte: {points}"] if room else []) + [
            f"Prüfeinträge: {logs}", f"Maßnahmen: {measures}"]
        if not messagebox.askyesno(f"{subject} endgültig löschen",
                                   f"{caption}\n\nMitgelöscht werden:\n" + "\n".join(related),
                                   icon="warning", default="no", parent=app):
            return
        def remove():
            self.store.delete(key, room=room, expected=expected)
            self.planned = self.point_id = self.last_quick = None
            if room:
                self.room_scroll.pop(key, None)
                self.room_id = None
        self.run(remove, f"{subject} gelöscht.")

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
                lambda: self.store.close_measure(row["id"]), "Maßnahme erledigt."), theme.accent, theme.on_accent).pack(side="right", padx=7, pady=6)
            if row["note"]:
                app.text(detail, row["note"], bg=theme.paper, wraplength=320).pack(side="left", padx=8)
        key = str(self.measure_id)
        selection = key if key in measures else next(iter(measures))
        table.tree.selection_set(selection)
        table.tree.see(selection)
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
