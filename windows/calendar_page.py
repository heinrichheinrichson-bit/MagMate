"""Local month calendar and daily agenda for MagMate Windows."""
from calendar import Calendar
from collections import Counter
from datetime import date, datetime
import sqlite3
from appearance import theme
import tkinter as tk
from tkinter import messagebox

from calendar_rules import RECURRENCES, occurs_on


MONTHS = ("Jänner", "Februar", "März", "April", "Mai", "Juni", "Juli", "August",
          "September", "Oktober", "November", "Dezember")


WEEKDAYS = ("Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag")


class CalendarPage:
    def __init__(self, app):
        self.app = app
        self.store = app.store
        self.day = date.today()
        self.selected_event = None

    def choose(self, day):
        self.day = day
        self.selected_event = None
        self.app.render()

    def move_month(self, offset):
        year, month = divmod(self.day.year * 12 + self.day.month - 1 + offset, 12)
        if 1 <= year <= 9999:
            self.choose(date(year, month + 1, 1))

    def render(self):
        app = self.app
        app.heading("Kalender", "Termine anlegen und nach Tagen ansehen.",
                    [("Neuer Termin", self.edit, True)])
        toolbar = tk.Frame(app.content, bg=app.content.cget("bg"))
        toolbar.pack(fill="x", pady=(0, 10))
        app.button(toolbar, "Voriger Monat", lambda: self.move_month(-1)).pack(side="left")
        app.button(toolbar, "Heute", lambda: self.choose(date.today())).pack(side="left", padx=5)
        app.button(toolbar, "Nächster Monat", lambda: self.move_month(1)).pack(side="left")
        app.text(toolbar, f"{MONTHS[self.day.month - 1]} {self.day.year}", 15, "bold").pack(side="right")

        events = self.store.calendar_events(self.day.isoformat()[:7])
        counts = Counter(row["day"] for row in events)
        area = tk.Frame(app.content, bg=app.content.cget("bg"))
        area.pack(fill="both", expand=True)
        area.grid_columnconfigure(0, weight=1, uniform="calendar")
        area.grid_columnconfigure(1, weight=1, uniform="calendar")
        area.grid_rowconfigure(0, weight=1)
        month_panel = app.card(area)
        month_panel.grid(row=0, column=0, sticky="nsew", padx=(0, 7))
        grid = tk.Frame(month_panel, bg=theme.paper, padx=7, pady=7)
        grid.pack(fill="both", expand=True)
        for col, name in enumerate(("Mo", "Di", "Mi", "Do", "Fr", "Sa", "So")):
            grid.grid_columnconfigure(col, weight=1, uniform="day")
            app.text(grid, name, 10, "bold", theme.paper).grid(row=0, column=col, pady=(0, 5))
        weeks = Calendar().monthdayscalendar(self.day.year, self.day.month)
        today = date.today()
        for line, week in enumerate(weeks, 1):
            grid.grid_rowconfigure(line, weight=1, uniform="week")
            for col, number in enumerate(week):
                if not number:
                    continue
                day = self.day.replace(day=number)
                count = counts[day.isoformat()]
                fill = theme.accent if day == self.day else theme.hover if count or day == today else theme.stripe
                caption = f"{number} ·" if count else str(number)
                tile = app.button(grid, caption, lambda selected=day: self.choose(selected),
                                  fill, theme.on_accent if day == self.day else theme.ink)
                tile.configure(padx=0, pady=3)
                tile.grid(row=line, column=col, sticky="nsew", padx=2, pady=2)

        agenda = app.card(area)
        agenda.grid(row=0, column=1, sticky="nsew")
        self.agenda(agenda, [row for row in events if row["day"] == self.day.isoformat()])

    def agenda(self, panel, events):
        app = self.app
        day_label = self.day.strftime("%d.%m.%Y")
        title = f"Heute · {day_label}" if self.day == date.today() else day_label
        app.text(panel, title, 15, "bold", theme.paper).pack(anchor="w", padx=9, pady=(8, 4))
        if not events:
            app.text(panel, "Keine Termine für diesen Tag.", bg=theme.paper).pack(anchor="w", padx=9, pady=4)
            return
        data = {str(row["id"]): row for row in events}
        table = app.make_table(panel, [("time", "Beginn", 73), ("title", "Termin", 175)],
            [(key, (row["time"] or "Ganztägig", row["title"]), "") for key, row in data.items()],
            on_open=lambda key: self.edit(data[str(key)]))
        actions = tk.Frame(panel, bg=theme.paper)
        actions.pack(side="bottom", fill="x", padx=7, pady=7)
        details = app.text(panel, "", bg=theme.paper, wraplength=250)
        details.pack(side="bottom", fill="x", padx=9, pady=4)
        table.pack(fill="both", expand=True, padx=7)

        def current():
            keys = table.tree.selection()
            return data[keys[0]] if keys else None

        def update(_=None):
            item = current()
            self.selected_event = item["id"] if item else None
            lines = []
            if item and item["rule"]:
                lines.append("Serie · " + self.repeat_description(
                    date.fromisoformat(item["series_day"]), item["rule"]))
            if item and item["note"]:
                lines.append(item["note"])
            details.configure(text="\n".join(lines))

        def edit():
            item = current()
            if item:
                self.edit(item)

        def delete():
            item = current()
            if item:
                self.delete(item)

        app.button(actions, "Bearbeiten", edit).pack(side="left")
        app.button(actions, "Löschen", delete).pack(side="right")
        keys = table.tree.get_children()
        selected = str(self.selected_event)
        table.tree.selection_set(selected if selected in keys else keys[0])
        table.tree.bind("<<TreeviewSelect>>", update)
        update()

    def edit(self, item=None, *, pickup=False):
        app = self.app
        item = dict(item) if item else {}
        pickup = pickup or item.get("pickup_type") is not None
        types = {row["name"]: row["id"] for row in app.rounds_page.store.waste_types()} if pickup else {}
        initial = date.fromisoformat(item["series_day"]) if item else date.today() if pickup else self.day
        editing_series = bool(item.get("rule"))
        options = {label: rule for rule, label in RECURRENCES.items()}

        def save():
            try:
                selected = datetime.strptime(day.get().strip(), "%d.%m.%Y").date()
            except ValueError:
                raise ValueError("Bitte ein gültiges Datum wie 28.11.2026 eingeben.") from None
            rule = options[repeat.get()]
            type_id = types.get(title.get())
            if pickup and type_id is None:
                raise ValueError("Bitte eine Abfallart auswählen.")
            saved = self.store.save_calendar_event(title.get(), selected.isoformat(), start.get(),
                note.get("1.0", "end-1c"), item.get("id"), rule, pickup_type=type_id)
            if not editing_series or not occurs_on(selected, self.day, rule):
                self.day = selected
            self.selected_event = saved
            app.render()
            app.notice.set("Termin gespeichert.")

        caption = "Serie bearbeiten" if editing_series else "Termin bearbeiten" if item else "Neuer Termin"
        description = ("Änderungen gelten für alle Termine dieser Serie." if editing_series else
                       "Ohne Uhrzeit erscheint der Termin als ganztägig.")
        if pickup:
            caption = "Abholserie bearbeiten" if editing_series else "Abholung bearbeiten" if item else "Neue Abholung"
            description = "Zentrale Müllinsel · Im Kalender sichtbar." + (
                " Änderungen gelten für die gesamte Serie." if editing_series else "")
        window, form = app.dialog(caption, description, "Speichern", save)
        title, focus = app.field(form, "Abfallart" if pickup else "Terminname",
            item.get("waste_type" if pickup else "title") or "", options=list(types) if pickup else None, row=0)
        if pickup:
            focus.configure(state="readonly")
        day, _ = app.field(form, "Erstes Datum (TT.MM.JJJJ)" if editing_series else "Datum (TT.MM.JJJJ)",
                           initial.strftime("%d.%m.%Y"), row=1)
        start, _ = app.field(form, "Beginn (optional)", item.get("time", ""), row=2)
        repeat, control = app.field(form, "Wiederholung", RECURRENCES[item.get("rule", "")],
                                    options=tuple(options), row=3)
        control.configure(state="readonly")
        preview = app.text(form, "", wraplength=420)
        preview.grid(row=8, columnspan=2, sticky="w")

        def refresh_preview(*_):
            try:
                anchor = datetime.strptime(day.get().strip(), "%d.%m.%Y").date()
            except ValueError:
                preview.configure(text="")
                return
            preview.configure(text=self.repeat_description(anchor, options[repeat.get()]))

        day.trace_add("write", refresh_preview)
        repeat.trace_add("write", refresh_preview)
        refresh_preview()
        app.text(form, "Notiz (optional)", 10, "bold").grid(row=9, columnspan=2, sticky="w")
        note = tk.Text(form, height=4, width=35, wrap="word", font=("Segoe UI", 10), relief="flat")
        note.grid(row=10, columnspan=2, sticky="ew", pady=(3, 0))
        note.insert("1.0", item.get("note", ""))
        note.bind("<Return>", lambda _: self.insert_newline(note))
        app.open_dialog(window, focus)

    @staticmethod
    def repeat_description(day, rule):
        weekday = WEEKDAYS[day.weekday()]
        return {
            "": "",
            "weekly": f"Jeden {weekday}",
            "monthly": f"Jeden {day.day}. des Monats, sofern es den Tag gibt",
            "monthly_weekday": f"Jeden {(day.day - 1) // 7 + 1}. {weekday} im Monat, sofern vorhanden",
            "monthly_last": f"Jeden letzten {weekday} im Monat",
            "yearly": f"Jedes Jahr am {day.day}. {MONTHS[day.month - 1]}",
        }[rule]

    @staticmethod
    def insert_newline(note):
        note.insert("insert", "\n")
        return "break"

    def delete(self, item):
        app = self.app
        subject = "Ganze Serie" if item["rule"] else "Termin"
        if not messagebox.askyesno(f"{subject} löschen", f'{subject} „{item["title"]}“ löschen?', parent=app):
            return
        try:
            self.store.delete_calendar_event(item["id"])
        except sqlite3.Error as error:
            messagebox.showerror("Kalender", str(error), parent=app)
            return
        self.selected_event = None
        app.render()
        app.notice.set("Serie gelöscht." if item["rule"] else "Termin gelöscht.")
