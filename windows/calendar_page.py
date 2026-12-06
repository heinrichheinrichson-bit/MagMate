"""Local month calendar and daily agenda for MagMate Windows."""
from calendar import Calendar, monthrange
from collections import defaultdict
from datetime import date, datetime, timedelta
import sqlite3
from appearance import theme
import tkinter as tk
from tkinter import messagebox, ttk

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
        app.heading("Kalender", "Termine im Monat, in der Woche oder am ausgewählten Tag.",
                    [("Neuer Termin", self.edit, True)])
        toolbar = tk.Frame(app.content, bg=theme.background)
        toolbar.pack(fill="x", pady=(0, 7))
        for view in ("Monat", "Woche", "Tag"):
            active = view == self.view
            app.button(toolbar, view, lambda target=view: self.set_view(target),
                       theme.accent if active else theme.paper,
                       theme.on_accent if active else theme.ink).pack(side="left", padx=(0, 4))
        app.button(toolbar, "Heute", lambda: self.choose(date.today())).pack(side="right")
        nav = tk.Frame(app.content, bg=theme.background)
        nav.pack(fill="x", pady=(0, 8))
        previous, following = {"Monat": ("Voriger Monat", "Nächster Monat"),
                               "Woche": ("Vorige Woche", "Nächste Woche"),
                               "Tag": ("Voriger Tag", "Nächster Tag")}[self.view]
        app.button(nav, previous, lambda: self.move(-1)).pack(side="left")
        app.button(nav, following, lambda: self.move(1)).pack(side="right")
        week = self.week_days()
        title = {"Monat": f"{MONTHS[self.day.month-1]} {self.day.year}",
                 "Woche": f"{week[0]:%d.%m.} – {week[-1]:%d.%m.%Y}",
                 "Tag": f"{WEEKDAYS[self.day.weekday()]}, {self.day:%d.%m.%Y}"}[self.view]
        app.text(nav, title, 13, "bold").pack(expand=True)
        if self.view == "Monat":
            self.month_view()
        elif self.view == "Woche":
            self.week_view(week)
        else:
            panel = app.card(app.content)
            panel.pack(fill="both", expand=True)
            self.agenda(panel, self.store.calendar_occurrences(self.day, self.day))

    def day_fill(self, day, busy=False):
        if day == self.day:
            return theme.selected
        if day.weekday() >= 5:
            return theme.hover
        return theme.stripe if busy else theme.paper

    def open_day(self, day):
        self.view = "Tag"
        self.choose(day)

    @staticmethod
    def event_caption(item):
        if item.get("pickup_type") is not None:
            return "Abholung · " + item["waste_type"]
        return item["title"]

    def event_button(self, parent, item, *, show_time=False):
        caption = self.event_caption(item)
        if show_time and item["time"]:
            caption = f'{item["time"]}  {caption}'
        button = self.app.button(parent, caption, lambda: self.edit(item),
                                 theme.success if item.get("pickup_type") is not None else theme.hover,
                                 theme.ink)
        button.configure(anchor="w", padx=4, pady=1, font=("Segoe UI", 9))
        return button

    def day_button(self, parent, day, label, command, fill):
        button = self.app.button(parent, label, command, fill, theme.ink)
        today = day == date.today()
        button.configure(padx=3, pady=1, highlightthickness=1,
                         highlightbackground=theme.accent if today else fill)
        return button

    def month_view(self):
        app = self.app
        grouped = defaultdict(list)
        for event in self.store.calendar_events(self.day.isoformat()[:7]):
            grouped[event["day"]].append(event)
        panel = app.card(app.content)
        panel.pack(fill="both", expand=True)
        for column, label in enumerate(("Mo", "Di", "Mi", "Do", "Fr", "Sa", "So")):
            panel.grid_columnconfigure(column, weight=1, uniform="month")
            app.text(panel, label, 10, "bold", theme.hover if column >= 5 else theme.paper).grid(
                row=0, column=column, sticky="ew", padx=1, pady=(0, 3))
        for row, week in enumerate(Calendar().monthdayscalendar(self.day.year, self.day.month), 1):
            panel.grid_rowconfigure(row, weight=1, uniform="month_week")
            for column, number in enumerate(week):
                if not number:
                    continue
                day = self.day.replace(day=number)
                items = grouped[day.isoformat()]
                fill = self.day_fill(day, bool(items))
                cell = tk.Frame(panel, bg=fill, width=1, height=1, highlightthickness=1,
                                highlightbackground=theme.line)
                cell.grid_propagate(False)
                cell.pack_propagate(False)
                cell.grid(row=row, column=column, sticky="nsew", padx=1, pady=1)
                cell.bind("<Button-1>", lambda _, selected=day: self.choose(selected))
                self.day_button(cell, day, str(number), lambda selected=day: self.choose(selected), fill).pack(
                    anchor="w", padx=2, pady=(1, 0))
                if items:
                    self.event_button(cell, items[0], show_time=True).pack(fill="x", padx=2)
                if len(items) > 1:
                    more = app.button(cell, f"+ {len(items)-1} weitere",
                                      lambda selected=day: self.open_day(selected), fill, theme.ink)
                    more.configure(anchor="w", padx=3, pady=0, font=("Segoe UI", 8))
                    more.pack(fill="x", padx=2)

    def week_view(self, days):
        app = self.app
        events = defaultdict(lambda: defaultdict(list))
        for event in self.store.calendar_occurrences(days[0], days[-1]):
            hour = int(event["time"][:2]) if event["time"] else None
            events[event["day"]][hour].append(event)
        panel = app.card(app.content)
        panel.pack(fill="both", expand=True)
        top = tk.Frame(panel, bg=theme.paper)
        top.pack(fill="x", padx=(0, 10))
        self.week_columns(top, days)
        app.text(top, "Ganztägig", 8, fg=theme.muted).grid(row=1, column=0, sticky="nw", padx=2)
        for column, day in enumerate(days, 1):
            fill = self.day_fill(day, bool(events[day.isoformat()]))
            self.day_button(top, day, f"{WEEKDAYS[day.weekday()][:2]} {day:%d.%m.}",
                            lambda selected=day: self.open_day(selected), fill).grid(
                                row=0, column=column, sticky="ew", padx=1, pady=(2, 4))
            all_day = tk.Frame(top, bg=fill, width=1, height=42)
            all_day.pack_propagate(False)
            all_day.grid(row=1, column=column, sticky="nsew", padx=1)
            items = events[day.isoformat()][None]
            if items:
                self.event_button(all_day, items[0]).pack(fill="x")
            if len(items) > 1:
                extra = app.button(all_day, f"+ {len(items)-1} weitere",
                                   lambda selected=day: self.open_day(selected), fill, theme.ink)
                extra.configure(padx=2, pady=0, font=("Segoe UI", 8))
                extra.pack(fill="x")

        canvas = tk.Canvas(panel, bg=theme.paper, highlightthickness=0, height=1)
        scroll = ttk.Scrollbar(panel, orient="vertical", command=canvas.yview)
        scroll.pack(side="right", fill="y")
        canvas.pack(fill="both", expand=True)
        canvas.configure(yscrollcommand=scroll.set)
        grid = tk.Frame(canvas, bg=theme.paper)
        slot = canvas.create_window(0, 0, window=grid, anchor="nw")
        canvas.bind("<Configure>", lambda event: canvas.itemconfigure(slot, width=event.width))
        grid.bind("<Configure>", lambda _: canvas.configure(scrollregion=canvas.bbox("all")))
        self.week_columns(grid, days)
        for hour in range(24):
            app.text(grid, f"{hour:02d}:00", 9, fg=theme.muted).grid(
                row=hour, column=0, sticky="nw", padx=4, pady=4)
            count = max(len(events[day.isoformat()][hour]) for day in days)
            for column, day in enumerate(days, 1):
                items = events[day.isoformat()][hour]
                cell = tk.Frame(grid, bg=self.day_fill(day), width=1, height=max(27, count*25+4),
                                highlightthickness=1, highlightbackground=theme.line)
                cell.pack_propagate(False)
                cell.grid(row=hour, column=column, sticky="nsew", padx=1)
                for item in items:
                    self.event_button(cell, item, show_time=True).pack(fill="x", padx=1, pady=1)
        def wheel(widget):
            widget.bind("<MouseWheel>", lambda e: canvas.yview_scroll(-int(e.delta/120), "units"))
            for child in widget.winfo_children():
                wheel(child)
        wheel(canvas)
        def start_visible():
            if canvas.winfo_exists():
                canvas.update_idletasks()
                first = min((hour for day in days for hour in range(24) if events[day.isoformat()][hour]),
                            default=8)
                target = grid.grid_bbox(0, min(8, first))[1]
                canvas.yview_moveto(target / max(1, grid.winfo_height()))
        canvas.after_idle(start_visible)

    @staticmethod
    def week_columns(frame, days):
        frame.grid_columnconfigure(0, minsize=59)
        for column in range(1, len(days)+1):
            frame.grid_columnconfigure(column, weight=1, uniform="week", minsize=1)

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
            [(key, (row["time"] or "Ganztägig", self.event_caption(row)), "") for key, row in data.items()],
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
