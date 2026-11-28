"""Local month calendar and daily agenda for MagMate Windows."""
from calendar import Calendar
from collections import Counter
from datetime import date, datetime
import sqlite3
import tkinter as tk
from tkinter import messagebox


MONTHS = ("Jänner", "Februar", "März", "April", "Mai", "Juni", "Juli", "August",
          "September", "Oktober", "November", "Dezember")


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
        grid = tk.Frame(month_panel, bg="#ffffff", padx=7, pady=7)
        grid.pack(fill="both", expand=True)
        for col, name in enumerate(("Mo", "Di", "Mi", "Do", "Fr", "Sa", "So")):
            grid.grid_columnconfigure(col, weight=1, uniform="day")
            app.text(grid, name, 10, "bold", "#ffffff").grid(row=0, column=col, pady=(0, 5))
        weeks = Calendar().monthdayscalendar(self.day.year, self.day.month)
        today = date.today()
        for line, week in enumerate(weeks, 1):
            grid.grid_rowconfigure(line, weight=1, uniform="week")
            for col, number in enumerate(week):
                if not number:
                    continue
                day = self.day.replace(day=number)
                count = counts[day.isoformat()]
                fill = "#135f50" if day == self.day else "#dcefe7" if count or day == today else "#f4f8f6"
                caption = f"{number} ·" if count else str(number)
                tile = app.button(grid, caption, lambda selected=day: self.choose(selected),
                                  fill, "#ffffff" if day == self.day else "#172e32")
                tile.configure(padx=0, pady=3)
                tile.grid(row=line, column=col, sticky="nsew", padx=2, pady=2)

        agenda = app.card(area)
        agenda.grid(row=0, column=1, sticky="nsew")
        self.agenda(agenda, [row for row in events if row["day"] == self.day.isoformat()])

    def agenda(self, panel, events):
        app = self.app
        day_label = self.day.strftime("%d.%m.%Y")
        title = f"Heute · {day_label}" if self.day == date.today() else day_label
        app.text(panel, title, 15, "bold", "#ffffff").pack(anchor="w", padx=9, pady=(8, 4))
        if not events:
            app.text(panel, "Keine Termine für diesen Tag.", bg="#ffffff").pack(anchor="w", padx=9, pady=4)
            return
        data = {str(row["id"]): row for row in events}
        table = app.make_table(panel, [("time", "Beginn", 73), ("title", "Termin", 175)],
            [(key, (row["time"] or "Ganztägig", row["title"]), "") for key, row in data.items()],
            on_open=lambda key: self.edit(data[str(key)]))
        actions = tk.Frame(panel, bg="#ffffff")
        actions.pack(side="bottom", fill="x", padx=7, pady=7)
        note = app.text(panel, "", bg="#ffffff", wraplength=250)
        note.pack(side="bottom", fill="x", padx=9, pady=4)
        table.pack(fill="both", expand=True, padx=7)

        def current():
            keys = table.tree.selection()
            return data[keys[0]] if keys else None

        def update(_=None):
            item = current()
            self.selected_event = item["id"] if item else None
            note.configure(text=item["note"] if item else "")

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

    def edit(self, item=None):
        app = self.app
        item = dict(item) if item else {}
        initial = date.fromisoformat(item["day"]) if item else self.day

        def save():
            try:
                selected = datetime.strptime(day.get().strip(), "%d.%m.%Y").date()
            except ValueError:
                raise ValueError("Bitte ein gültiges Datum wie 28.11.2026 eingeben.") from None
            saved = self.store.save_calendar_event(title.get(), selected.isoformat(), start.get(),
                                                  note.get("1.0", "end-1c"), item.get("id"))
            self.day = selected
            self.selected_event = saved
            app.render()
            app.notice.set("Termin gespeichert.")

        window, form = app.dialog("Termin bearbeiten" if item else "Neuer Termin",
                                  "Ohne Uhrzeit erscheint der Termin als ganztägig.", "Speichern", save)
        title, focus = app.field(form, "Terminname", item.get("title", ""), row=0)
        day, _ = app.field(form, "Datum (TT.MM.JJJJ)", initial.strftime("%d.%m.%Y"), row=1)
        start, _ = app.field(form, "Beginn (optional)", item.get("time", ""), row=2)
        app.text(form, "Notiz (optional)", 10, "bold").grid(row=6, columnspan=2, sticky="w")
        note = tk.Text(form, height=4, width=35, wrap="word", font=("Segoe UI", 10), relief="flat")
        note.grid(row=7, columnspan=2, sticky="ew", pady=(3, 0))
        note.insert("1.0", item.get("note", ""))
        note.bind("<Return>", lambda _: self.insert_newline(note))
        app.open_dialog(window, focus)

    @staticmethod
    def insert_newline(note):
        note.insert("insert", "\n")
        return "break"

    def delete(self, item):
        app = self.app
        if not messagebox.askyesno("Termin löschen", f'Termin „{item["title"]}“ löschen?', parent=app):
            return
        try:
            self.store.delete_calendar_event(item["id"])
        except sqlite3.Error as error:
            messagebox.showerror("Kalender", str(error), parent=app)
            return
        self.selected_event = None
        app.render()
        app.notice.set("Termin gelöscht.")
