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
        app.heading("Kalender", "Termine anlegen und nach Tagen ansehen.",
                    [("Neuer Termin", self.edit, True)])
        week = self.week_days()
        title = {"Monat": f"{MONTHS[self.day.month-1]} {self.day.year}",
                 "Woche": f"{week[0]:%d.%m.} – {week[-1]:%d.%m.%Y}",
                 "Tag": f"{self.day:%d.%m.%Y}"}[self.view]
        toolbar = tk.Frame(app.content, bg=theme.background)
        toolbar.pack(fill="x", pady=(0, 10))
        for caption, action in (("‹", lambda: self.move(-1)), ("Heute", lambda: self.choose(date.today())),
                                ("›", lambda: self.move(1))):
            app.button(toolbar, caption, action).pack(side="left", padx=(0, 4))
        app.text(toolbar, title, 13, "bold").pack(side="right")
        modes = tk.Frame(toolbar, bg=theme.background)
        modes.pack(expand=True)
        for view in ("Monat", "Woche", "Tag"):
            active = view == self.view
            app.button(modes, view, lambda target=view: self.set_view(target),
                       theme.accent if active else theme.paper,
                       theme.on_accent if active else theme.ink).pack(side="left", padx=2)

        layout = tk.Frame(app.content, bg=theme.background)
        layout.pack(fill="both", expand=True)
        layout.grid_rowconfigure(0, weight=1)
        layout.grid_columnconfigure((0, 1), weight=1, uniform="calendar")
        dates = app.card(layout)
        dates.grid(row=0, column=0, sticky="nsew", padx=(0, 4))
        panel = app.card(layout)
        panel.grid(row=0, column=1, sticky="nsew", padx=(4, 0))

        events = self.store.calendar_occurrences(self.day, self.day)
        if self.view == "Monat":
            self.month_view(dates)
        elif self.view == "Woche":
            self.week_view(dates, week)
        else:
            self.day_view(dates, events)
        self.agenda(panel, events)

    def day_fill(self, day, busy=False):
        if day == self.day:
            return theme.accent
        if busy:
            return theme.selected
        if day.weekday() >= 5:
            return theme.hover
        return theme.stripe

    @staticmethod
    def event_caption(item):
        if item.get("pickup_type") is not None:
            return "Abholung · " + item["waste_type"]
        return item["title"]

    def date_button(self, parent, day, title, *, count=0):
        app = self.app
        fill = self.day_fill(day, bool(count))
        button = app.button(parent, title, lambda: self.choose(day), fill,
                            theme.on_accent if day == self.day else theme.ink)
        button.configure(anchor="center", padx=2, pady=4,
                         highlightbackground=theme.accent if day == date.today() else fill)
        return button

    def month_view(self, panel):
        app = self.app
        grid = tk.Frame(panel, bg=theme.paper, padx=7, pady=7)
        grid.pack(fill="both", expand=True)
        counts = defaultdict(int)
        for event in self.store.calendar_events(self.day.isoformat()[:7]):
            counts[event["day"]] += 1
        for column, label in enumerate(("Mo", "Di", "Mi", "Do", "Fr", "Sa", "So")):
            grid.grid_columnconfigure(column, weight=1, uniform="month")
            app.text(grid, label, 10, "bold", theme.paper).grid(row=0, column=column, pady=(0, 5))
        for row, week in enumerate(Calendar().monthdayscalendar(self.day.year, self.day.month), 1):
            grid.grid_rowconfigure(row, weight=1, uniform="dates")
            for column, number in enumerate(week):
                if not number:
                    continue
                day = self.day.replace(day=number)
                count = counts[day.isoformat()]
                caption = f"{number} ·" if count else str(number)
                self.date_button(grid, day, caption, count=count).grid(
                    row=row, column=column, sticky="nsew", padx=2, pady=2)

    def week_view(self, panel, days):
        app = self.app
        counts = defaultdict(int)
        for item in self.store.calendar_occurrences(days[0], days[-1]):
            counts[item["day"]] += 1
        grid = tk.Frame(panel, bg=theme.paper, padx=7, pady=7)
        grid.pack(fill="both", expand=True)
        grid.grid_columnconfigure(0, weight=1)
        for index, day in enumerate(days):
            grid.grid_rowconfigure(index, weight=1, uniform="week")
            count = counts[day.isoformat()]
            name = f"{WEEKDAYS[day.weekday()]}  ·  {day:%d.%m.}"
            if count:
                name += f"  ·  {count} Termin" + ("e" if count != 1 else "")
            button = self.date_button(grid, day, name, count=count)
            button.configure(anchor="w", padx=10)
            button.grid(row=index, column=0, sticky="nsew", pady=2)

    def day_view(self, panel, events):
        app = self.app
        app.text(panel, "Tagesablauf", 14, "bold").pack(anchor="w", padx=9, pady=(7, 5))
        all_day = [item for item in events if not item["time"]]
        for item in all_day[:2]:
            button = app.button(panel, "Ganztägig  ·  " + self.event_caption(item),
                                lambda value=item: self.edit(value), theme.hover, theme.ink)
            button.configure(anchor="w", wraplength=230, pady=3)
            button.pack(fill="x", padx=8, pady=(0, 3))
        if len(all_day) > 2:
            app.text(panel, f"+ {len(all_day)-2} weitere in der Agenda", 9, fg=theme.muted).pack(
                anchor="w", padx=8, pady=(0, 3))

        canvas = tk.Canvas(panel, bg=theme.paper, highlightthickness=0, height=1)
        scrollbar = ttk.Scrollbar(panel, orient="vertical", command=canvas.yview)
        scrollbar.pack(side="right", fill="y")
        canvas.pack(fill="both", expand=True, padx=(7, 0))
        canvas.configure(yscrollcommand=scrollbar.set, yscrollincrement=12)
        hour_height, label_width = 48, 62
        timed = [(int(item["time"][:2])*60 + int(item["time"][3:]), item) for item in events if item["time"]]

        def draw(event):
            canvas.delete("all")
            width = event.width
            canvas.configure(scrollregion=(0,0,width,24*hour_height))
            for hour in range(24):
                y = hour*hour_height
                canvas.create_text(4, y+5, text=f"{hour:02d}:00", anchor="nw", fill=theme.muted)
                canvas.create_line(label_width, y+1, width, y+1, fill=theme.line)
            last_bottom = 0
            for index,(minute,item) in enumerate(timed):
                y = max(minute*hour_height/60, last_bottom)
                tag = f"termin{index}"
                canvas.create_rectangle(label_width, y, width-6, y+24, fill=theme.selected,
                                        outline=theme.line, tags=tag)
                canvas.create_text(label_width+5, y+12, text=f'{item["time"]}  {self.event_caption(item)}',
                                   width=max(25,width-label_width-16), anchor="w", fill=theme.ink, tags=tag)
                canvas.tag_bind(tag, "<Button-1>", lambda _, value=item: self.edit(value))
                last_bottom = y+26
            canvas.configure(scrollregion=(0,0,width,max(24*hour_height,last_bottom)))
        canvas.bind("<Configure>", draw)
        canvas.bind("<MouseWheel>", lambda e: canvas.yview_scroll(-int(e.delta/120)*3, "units"))
        first = min((minute for minute,_ in timed), default=8*60)
        def scroll_initial():
            if canvas.winfo_exists():
                canvas.yview_moveto(max(0,min(first//60,8)-1)/24)
        canvas.after_idle(scroll_initial)

    def agenda(self, panel, events):
        app = self.app
        title = f"Heute · {self.day:%d.%m.%Y}" if self.day == date.today() else f"{WEEKDAYS[self.day.weekday()]} · {self.day:%d.%m.%Y}"
        app.text(panel, title, 15, "bold").pack(anchor="w", padx=10, pady=(9, 6))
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
