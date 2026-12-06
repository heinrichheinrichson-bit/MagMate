"""Pickup dates and replacement needs for the central waste collection point."""
from datetime import date, timedelta
from appearance import theme
import tkinter as tk
from tkinter import messagebox

from calendar_rules import RECURRENCES


class WastePage:
    def __init__(self, app):
        self.app = app
        self.rounds = app.rounds_page.store
        self.view = "Übersicht"
        self.selected = None

    def go(self, view):
        self.view = view
        self.app.render()

    def render(self):
        app = self.app
        if self.view == "Standortbehälter":
            app.rounds_page.waste()
            return
        app.heading("Abfallmanagement", "Zentrale Müllinsel · Abholtermine und Ersatzbedarf")
        tabs = tk.Frame(app.content, bg=app.content.cget("bg"))
        tabs.pack(fill="x", pady=(0, 10))
        for title in ("Übersicht", "Abholtermine", "Ersatzbedarf", "Standortbehälter"):
            app.button(tabs, title, lambda page=title: self.go(page),
                       theme.accent if title == self.view else theme.paper,
                       theme.on_accent if title == self.view else theme.ink).pack(side="left", padx=(0, 4))
        {"Übersicht": self.overview, "Abholtermine": self.pickups, "Ersatzbedarf": self.replacements}[self.view]()

    def overview(self):
        app = self.app
        today = date.today()
        pickups = app.store.calendar_occurrences(today, today + timedelta(days=90), pickups_only=True)
        needs = [row for row in self.rounds.replacements() if row["status"] == "Offen"]
        group = tk.Frame(app.content, bg=app.content.cget("bg"))
        group.pack(fill="both", expand=True)
        group.grid_columnconfigure((0, 1), weight=1, uniform="waste")
        for index, (title, items, page, empty) in enumerate((
            ("Nächste Abholungen", pickups, "Abholtermine", "Keine Abholtermine in den nächsten 90 Tagen."),
            ("Noch zu bestellen", needs, "Ersatzbedarf", "Kein offener Ersatzbedarf."),
        )):
            panel = app.card(group)
            panel.grid(row=0, column=index, sticky="new", padx=(0, 7) if index == 0 else (0, 0))
            app.text(panel, title, 14, "bold", theme.paper).pack(anchor="w", padx=8, pady=(7, 3))
            if not items:
                app.text(panel, empty, 10, bg=theme.paper, wraplength=225).pack(anchor="w", padx=8, pady=4)
            for item in items[:5]:
                if index == 0:
                    caption = f'{date.fromisoformat(item["day"]):%d.%m.%Y} {item["time"]}\n{item["waste_type"]}'
                    action = lambda row=item: app.calendar_page.edit(row)
                else:
                    caption = f'{item["quantity"]} × {item["name"]}'
                    action = lambda row=item: self.edit_replacement(row)
                button = app.button(panel, caption, action)
                button.configure(anchor="w", justify="left", wraplength=225)
                button.pack(fill="x", padx=6, pady=(0, 3))
            app.button(panel, "Alle " + page, lambda view=page: self.go(view)).pack(anchor="w", padx=6, pady=7)

    def pickups(self):
        app = self.app
        toolbar = tk.Frame(app.content, bg=app.content.cget("bg"))
        toolbar.pack(fill="x", pady=(0, 7))
        app.text(toolbar, "Termine und Serien", 14, "bold").pack(side="left")
        app.button(toolbar, "Neue Abholung", lambda: app.calendar_page.edit(pickup=True),
                   theme.accent, theme.on_accent).pack(side="right")
        rows = {str(row["id"]): row for row in app.store.waste_pickups()}
        detail = app.card(app.content)
        detail.pack(side="bottom", fill="x", pady=(5, 0))
        table = app.make_table(app.content, [("type","Abfallart",130), ("date","Erstes Datum",100),
            ("time","Uhrzeit",70), ("rule","Wiederholung",210)], [(key, (row["waste_type"],
            date.fromisoformat(row["day"]).strftime("%d.%m.%Y"), row["time"] or "–", RECURRENCES[row["rule"]]), "")
            for key, row in rows.items()], on_open=lambda key: app.calendar_page.edit(rows[str(key)]))
        table.pack(fill="both", expand=True)
        def select(_=None):
            for child in detail.winfo_children():
                child.destroy()
            keys = table.tree.selection()
            if not keys:
                app.text(detail, "Hier angelegte Abholungen erscheinen im Kalender.", bg=theme.paper).pack(anchor="w", padx=8, pady=6)
                return
            row = rows[keys[0]]
            app.button(detail, "Bearbeiten", lambda: app.calendar_page.edit(row)).pack(side="left", padx=4)
            app.button(detail, "Löschen", lambda: app.calendar_page.delete(row)).pack(side="right", padx=4)
        if rows:
            table.tree.selection_set(next(iter(rows)))
        table.tree.bind("<<TreeviewSelect>>", select)
        select()

    def replacements(self):
        app = self.app
        toolbar = tk.Frame(app.content, bg=app.content.cget("bg"))
        toolbar.pack(fill="x", pady=(0, 7))
        app.text(toolbar, "Defekte Behälter", 14, "bold").pack(side="left")
        app.button(toolbar, "Defekten Behälter vormerken", self.edit_replacement,
                   theme.accent, theme.on_accent).pack(side="right")
        rows = {str(row["id"]): row for row in self.rounds.replacements()}
        detail = app.card(app.content)
        detail.pack(side="bottom", fill="x", pady=(5, 0))
        table = app.make_table(app.content, [("name","Behältertyp",155), ("qty","Menge",65),
            ("status","Status",85), ("note","Notiz",180)], [(key, (
            row["name"], row["quantity"], row["status"], row["note"]), "low" if row["status"] == "Offen" else "")
            for key, row in rows.items()], on_open=lambda key: self.edit_replacement(rows[str(key)]))
        table.pack(fill="both", expand=True)
        def select(_=None):
            for child in detail.winfo_children():
                child.destroy()
            keys = table.tree.selection()
            if not keys:
                app.text(detail, "Noch kein Ersatzbedarf erfasst.", bg=theme.paper).pack(anchor="w", padx=8, pady=6)
                return
            self.selected = keys[0]
            row = rows[self.selected]
            app.button(detail, "Bearbeiten", lambda: self.edit_replacement(row)).pack(side="left", padx=4)
            app.button(detail, "Löschen", lambda: self.delete_replacement(row)).pack(side="right", padx=4)
            next_status = {"Offen":"Bestellt", "Bestellt":"Erledigt", "Erledigt":"Offen"}[row["status"]]
            label = {"Bestellt":"Als bestellt markieren", "Erledigt":"Als erledigt markieren", "Offen":"Wieder öffnen"}[next_status]
            def change():
                self.rounds.replacement_status(row["id"], next_status)
            app.button(detail, label, lambda: app.rounds_page.run(change, f"Status: {next_status}."),
                       theme.accent, theme.on_accent).pack(side="left")
            if row["status"] == "Bestellt":
                app.button(detail, "Wieder öffnen", lambda: app.rounds_page.run(
                    lambda: self.rounds.replacement_status(row["id"], "Offen"), "Status: Offen.")).pack(side="left")
        if rows:
            table.tree.selection_set(self.selected if self.selected in rows else next(iter(rows)))
        table.tree.bind("<<TreeviewSelect>>", select)
        select()

    def edit_replacement(self, item=None):
        app = self.app
        row = dict(item) if item else {}
        def save():
            self.selected = str(self.rounds.save_replacement(name.get(), amount.get(), note.get(), row.get("id")))
            app.render()
            app.notice.set("Ersatzbedarf gespeichert.")
        win, form = app.dialog("Ersatzbedarf bearbeiten" if row else "Defekten Behälter vormerken",
            "Typ, benötigte Stückzahl und bei Bedarf eine Notiz eintragen.", "Speichern", save)
        name, focus = app.field(form, "Behältertyp", row.get("name",""), row=0)
        amount, _ = app.field(form, "Benötigte Stückzahl", str(row.get("quantity",1)), row=1)
        note, _ = app.field(form, "Notiz (optional)", row.get("note",""), row=2)
        app.open_dialog(win, focus)

    def delete_replacement(self, row):
        if messagebox.askyesno("Ersatzbedarf löschen", f'„{row["name"]}“ endgültig löschen?',
                               default="no", parent=self.app):
            self.app.rounds_page.run(lambda: self.rounds.delete_replacement(row["id"]), "Ersatzbedarf gelöscht.")
