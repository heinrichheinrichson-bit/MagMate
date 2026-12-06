"""Local month calendar and daily agenda for MagMate Windows."""
from calendar import Calendar, monthrange
from collections import defaultdict
from datetime import date, datetime, timedelta
import sqlite3
from appearance import theme
import tkinter as tk
from tkinter import messagebox, ttk

from stock_design import Surface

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
        self.view = "Monat"

    def choose(self, day):
        self.day = day
        self.selected_event = None
        self.app.render()

    def set_view(self, view):
        self.view = view
        self.app.render()

    def move(self, offset):
        if self.view == "Monat":
            year, month = divmod(self.day.year * 12 + self.day.month - 1 + offset, 12)
            if 1 <= year <= 9999:
                self.choose(date(year, month + 1, min(self.day.day, monthrange(year, month + 1)[1])))
        else:
            ordinal = self.day.toordinal() + offset * (7 if self.view == "Woche" else 1)
            if 1 <= ordinal <= date.max.toordinal():
                self.choose(date.fromordinal(ordinal))

    def week_days(self):
        start = self.day.toordinal() - self.day.weekday()
        return [date.fromordinal(n) for n in range(start, min(start + 7, date.max.toordinal() + 1))]

    def render(self):
        app = self.app
        week = self.week_days()
        title = {"Monat": f"{MONTHS[self.day.month-1]} {self.day.year}",
                 "Woche": f"{week[0]:%d.%m.} – {week[-1]:%d.%m.%Y}",
                 "Tag": f"{WEEKDAYS[self.day.weekday()]}, {self.day:%d.%m.%Y}"}[self.view]
        header = tk.Frame(app.content, bg=theme.background)
        header.pack(fill="x", pady=(1, 13))
        titles = tk.Frame(header, bg=theme.background)
        titles.pack(side="left")
        app.text(titles, "Kalender", 24, "bold").pack(anchor="w")
        app.text(titles, title, 11, fg=theme.muted).pack(anchor="w")
        controls = tk.Frame(header, bg=theme.background)
        controls.pack(side="right", anchor="s")
        actions = tk.Frame(controls, bg=theme.background)
        actions.pack(anchor="e", pady=(0, 5))
        app.button(actions, "Neuer Termin", self.edit, theme.accent, theme.on_accent).pack(side="right")
        toolbar = tk.Frame(controls, bg=theme.background)
        toolbar.pack(anchor="e")
        for caption, action in (("‹", lambda: self.move(-1)), ("Heute", lambda: self.choose(date.today())),
                                ("›", lambda: self.move(1))):
            button = app.button(toolbar, caption, action)
            button.configure(padx=8, pady=4)
            button.pack(side="left", padx=(0, 3))
        for view in ("Monat", "Woche", "Tag"):
            active = view == self.view
            button = app.button(toolbar, view, lambda target=view: self.set_view(target),
                                theme.accent if active else theme.paper,
                                theme.on_accent if active else theme.ink)
            button.configure(padx=8, pady=4)
            button.pack(side="left", padx=(0, 3))

        layout = tk.Frame(app.content, bg=theme.background)
        layout.pack(fill="both", expand=True)
        layout.grid_rowconfigure(0, weight=1)
        if self.view != "Tag":
            layout.grid_columnconfigure(0, weight=3, uniform="calendar")
            calendar = Surface(layout, padding=8)
            calendar.grid(row=0, column=0, sticky="new", padx=(0, 9))
            if self.view == "Monat":
                calendar.configure(height=317)
                self.month_view(calendar.inner)
            else:
                calendar.configure(height=317)
                self.week_view(calendar.inner, week)
        index = 0 if self.view == "Tag" else 1
        layout.grid_columnconfigure(index, weight=2, uniform="calendar")
        panel = Surface(layout, padding=8)
        if self.view != "Tag":
            panel.configure(height=317)
        panel.grid(row=0, column=index, sticky="nsew" if self.view == "Tag" else "new")
        tk.Label(app.content, textvariable=app.notice, bg=theme.background, fg=theme.accent,
                 font=("Segoe UI", 9)).pack(anchor="e", pady=(3, 0))
        self.agenda(panel.inner, self.store.calendar_occurrences(self.day, self.day))

    def day_fill(self, day, busy=False):
        if day == self.day:
            return theme.selected
        if day.weekday() >= 5:
            return theme.hover
        return theme.stripe if busy else theme.paper

    @staticmethod
    def event_caption(item):
        if item.get("pickup_type") is not None:
            return "Abholung · " + item["waste_type"]
        return item["title"]

    def date_button(self, parent, day, title, *, count=0):
        app = self.app
        fill = self.day_fill(day)
        caption = f"{title}  ·  {count}" if count else title
        button = app.button(parent, caption, lambda: self.choose(day), fill,
                            theme.accent if count or day == self.day else theme.ink)
        button.configure(anchor="center", padx=2, pady=4,
                         highlightbackground=theme.accent if day == date.today() else theme.line)
        return button

    def month_view(self, panel):
        app = self.app
        grouped = defaultdict(int)
        for event in self.store.calendar_events(self.day.isoformat()[:7]):
            grouped[event["day"]] += 1
        for column, label in enumerate(("Mo", "Di", "Mi", "Do", "Fr", "Sa", "So")):
            panel.grid_columnconfigure(column, weight=1, uniform="month")
            app.text(panel, label, 9, bg=theme.paper, fg=theme.muted).grid(
                row=0, column=column, pady=(3, 5))
        for row, week in enumerate(Calendar().monthdayscalendar(self.day.year, self.day.month), 1):
            panel.grid_rowconfigure(row, weight=1, uniform="dates")
            for column, number in enumerate(week):
                if number:
                    day = self.day.replace(day=number)
                    self.date_button(panel, day, str(number), count=grouped[day.isoformat()]).grid(
                        row=row, column=column, sticky="nsew", padx=2, pady=2)

    def week_view(self, panel, days):
        grouped = defaultdict(int)
        for item in self.store.calendar_occurrences(days[0], days[-1]):
            grouped[item["day"]] += 1
        for day in days:
            title = f"{WEEKDAYS[day.weekday()]}  {day:%d.%m.}"
            button = self.date_button(panel, day, title, count=grouped[day.isoformat()])
            button.configure(anchor="w", padx=8)
            button.pack(fill="x", expand=True, pady=2)

    def agenda(self, panel, events):
        app = self.app
        app.text(panel, f"{WEEKDAYS[self.day.weekday()]}, {self.day.day}. {MONTHS[self.day.month-1]}",
                 14, "bold").pack(anchor="w", padx=6, pady=(5, 6))
        tk.Frame(panel, bg=theme.line, height=1).pack(fill="x", padx=5)
        if not events:
            app.text(panel, "Keine Termine an diesem Tag.", 10, fg=theme.muted).pack(anchor="w", padx=6, pady=9)
            return
        panel.pack_propagate(False)
        content = tk.Frame(panel, bg=theme.paper)
        content.pack(fill="both", expand=True)
        canvas = tk.Canvas(content, bg=theme.paper, highlightthickness=0, height=1)
        bar = ttk.Scrollbar(content, orient="vertical", command=canvas.yview)
        content.grid_columnconfigure(0, weight=1)
        content.grid_rowconfigure(0, weight=1)
        canvas.grid(row=0, column=0, sticky="nsew")
        bar.grid(row=0, column=1, sticky="ns")
        def update_scroll(first, last):
            bar.set(first, last)
            if float(first) <= 0 and float(last) >= 1:
                bar.grid_remove()
            else:
                bar.grid()
        canvas.configure(yscrollcommand=update_scroll)
        rows = tk.Frame(canvas, bg=theme.paper)
        slot = canvas.create_window(0, 0, window=rows, anchor="nw")
        canvas.bind("<Configure>", lambda event: canvas.itemconfigure(slot, width=event.width))
        rows.bind("<Configure>", lambda _: canvas.configure(scrollregion=canvas.bbox("all")))

        def scroll(widget):
            widget.bind("<MouseWheel>", lambda e: canvas.yview_scroll(-int(e.delta/120), "units"))
            for child in widget.winfo_children():
                scroll(child)

        for item in events:
            row = tk.Frame(rows, bg=theme.paper)
            row.pack(fill="x", padx=5)
            when = app.text(row, item["time"] or "Ganztägig", 9, fg=theme.accent, width=9)
            when.pack(side="left", anchor="n", pady=9)
            info = tk.Frame(row, bg=theme.paper)
            info.pack(side="left", fill="x", expand=True, padx=(2, 0), pady=4)
            button = app.button(info, self.event_caption(item), lambda value=item: self.edit(value),
                                theme.paper, theme.ink)
            button.configure(anchor="w", justify="left", padx=3, pady=2)
            button.pack(fill="x")
            labels = []
            if item["rule"]:
                labels.append("Serie · " + self.repeat_description(date.fromisoformat(item["series_day"]), item["rule"]))
            if item["note"]:
                labels.append(item["note"])
            note = app.text(info, "\n".join(labels), 9, fg=theme.muted)
            if labels:
                note.pack(fill="x", padx=3, pady=(0, 4))
            def wrap(event, title=button, details=note):
                title.configure(wraplength=max(25,event.width-12))
                details.configure(wraplength=max(25,event.width-12))
            info.bind("<Configure>", wrap)
            tk.Frame(rows, bg=theme.line, height=1).pack(fill="x", padx=5)
        scroll(canvas)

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
        if item:
            def delete_from_dialog():
                if self.delete(item):
                    window.destroy()
            app.button(form, "Löschen", delete_from_dialog).grid(row=11, columnspan=2, sticky="w", pady=(5, 0))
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
        return True
