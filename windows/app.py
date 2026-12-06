"""Native Windows frontend for MagMate."""
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path
import os
import sqlite3
import sys
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, font

from labels import export_labels
from goods_receipt import open_delivery
from bulk_order import open_bulk_order
from contacts_page import ContactsPage
from rounds_page import RoundsPage
from notes_page import NotesPage
from waste_page import WastePage
from stock_design import StockTable, Surface
from appearance import theme, RAIL, RAIL_TEXT, RAIL_ACTIVE
from calendar_page import CalendarPage, WEEKDAYS
from inventory_count import InventoryCount
from workplace_profiles import WorkplaceProfiles
from pick_list import PickList
from storage import Store, place_title

RESOURCES = Path(__file__).resolve().parent
DATA = Path(os.environ.get("MAGMATE_DATA_DIR", Path(os.environ.get("LOCALAPPDATA", Path.home())) / "MagMate"))
MODULES = {
    "Arbeitsplanung": "Aufgaben terminieren und Wiederholungen organisieren.",
    "Wäscherei": "Abgabe und Rücklauf von Arbeitskleidung verfolgen.",
    "Statistik": "Verbrauch und Bestandsbewegungen auswerten.",
}


def need(item):
    return item["target"] - item["quantity"]


def supplier_need(item):
    projected = item["quantity"] + item["on_order"]
    return item["target"] - projected if projected <= item["threshold"] else 0


def stamp(value):
    return datetime.fromisoformat(value).astimezone().strftime("%d.%m.%Y · %H:%M")


class MagMate(tk.Tk):
    def __init__(self, store):
        super().__init__()
        self.store = store
        theme.dark = not store.light_appearance()
        self.calendar_page = CalendarPage(self)
        self.contacts_page = ContactsPage(self)
        self.rounds_page = RoundsPage(self)
        self.notes_page = NotesPage(self)
        self.waste_page = WastePage(self)
        self.pick_list = PickList(self)
        self.inventory_count = InventoryCount(self)
        self.workplace_profiles = WorkplaceProfiles(self)
        self.title("MagMate · Magazinverwaltung")
        self.iconbitmap(default=str(RESOURCES / "magmate.ico"))
        self.geometry("1210x780")
        self.minsize(900, 650)
        self.configure(background=theme.background)
        self.current = ""
        self.notice = tk.StringVar(value="")
        self.stock_search = tk.StringVar()
        self.stock_category = tk.StringVar(value="Alle Kategorien")
        self.stock_archive = tk.BooleanVar()
        self.stock_model = None
        self.stock_sort = ("article", False)
        self.stock_details = False
        self.stock_selected_place = None
        self.selected_id = None
        self.selected_place = None
        self.selected_order = None
        self.order_filter = False
        self.order_sort = ("date", True)
        self.order_search = tk.StringVar()
        self.reorder_sort = ("action", True)
        self.reorder_filter = tk.StringVar(value="Alle offenen")
        self.style = ttk.Style(self)
        self.style.theme_use("clam")
        self.apply_appearance()

        self.rail = tk.Frame(self, bg=RAIL, width=154)
        self.rail.pack(side="left", fill="y")
        self.rail.pack_propagate(False)
        self.logo = tk.PhotoImage(file=RESOURCES / "logo.png").subsample(5, 5)
        identity = tk.Frame(self.rail, bg=RAIL)
        identity.pack(fill="x", padx=7, pady=(15, 11))
        tk.Label(identity, image=self.logo, bg=RAIL).pack(side="left")
        self.text(identity, "MagMate", 13, "bold", RAIL, RAIL_TEXT).pack(side="left", padx=3)
        nav = tk.Frame(self.rail, bg=RAIL)
        nav.pack(fill="both", expand=True, padx=11)
        self.nav = {}
        for key in ("Übersicht", "Lager", "Besorgungsliste", "Lagerplätze", "Inventur", "Nachschub", "Bestellungen", "Buchungsverlauf", "Arbeitsplatzprofile", "Kalender", "Kontakte", "Rundgänge", "Abfallmanagement"):
            self.nav[key] = self.nav_button(nav, key)
        self.text(nav, "IN PLANUNG", 9, "bold", RAIL, "#9bc2bc").pack(anchor="w", padx=11, pady=(12, 3))
        for key in MODULES:
            self.nav[key] = self.nav_button(nav, key, compact=True)
        footer = tk.Frame(self.rail, bg=RAIL)
        footer.pack(side="bottom", fill="x", before=nav)
        settings = self.nav_button(footer, "Einstellungen")
        self.nav["Einstellungen"] = settings
        self.button(footer, "Datenbank sichern", self.backup, bg=RAIL_ACTIVE, fg=RAIL_TEXT).pack(fill="x", padx=12, pady=(4, 6))
        self.text(footer, "● Lokal · Windows 1.37", 8, "normal", RAIL, "#a8c7c3").pack(anchor="w", padx=10, pady=(0, 9))

        workspace = self.workspace = tk.Frame(self, bg=theme.background)
        workspace.pack(fill="both", expand=True)
        top = self.workspace_top = tk.Frame(workspace, bg=theme.paper)
        top.pack(fill="x")
        self.workspace_title = self.text(top, "Magazinverwaltung", 11, "bold", theme.paper, theme.muted)
        self.workspace_title.pack(side="left", padx=23, pady=11)
        self.workspace_notice = tk.Label(top, textvariable=self.notice, bg=theme.paper, fg=theme.accent,
                 font=("Segoe UI", 10))
        self.workspace_notice.pack(side="right", padx=23)
        self.content = tk.Frame(workspace, bg=theme.background)
        self.content.pack(fill="both", expand=True, padx=22, pady=17)
        self.bind("<Control-f>", self.focus_search)
        self.bind("<Control-n>", lambda _: self.edit_form("new"))
        self.show("Übersicht")

    def apply_appearance(self):
        self.configure(background=theme.background)
        for widget_class in ("Text", "Entry", "Listbox", "Menu", "Menubutton", "Checkbutton", "Label"):
            for option, color in (("background", theme.paper), ("foreground", theme.ink),
                                  ("selectBackground", theme.selected), ("selectForeground", theme.ink)):
                self.option_add(f"*{widget_class}.{option}", color)
        for widget_class in ("Text", "Entry"):
            self.option_add(f"*{widget_class}.insertBackground", theme.ink)
        self.option_add("*Menu.activeBackground", theme.selected)
        self.option_add("*Menu.activeForeground", theme.ink)
        for widget_class in ("Menubutton", "Checkbutton"):
            self.option_add(f"*{widget_class}.activeBackground", theme.hover)
            self.option_add(f"*{widget_class}.activeForeground", theme.ink)
        self.option_add("*Checkbutton.selectColor", theme.paper)
        style = self.style
        style.configure(".", background=theme.background, foreground=theme.ink, font=("Segoe UI", 10))
        for name in ("TCombobox", "TEntry"):
            style.configure(name, padding=(7, 5), fieldbackground=theme.paper, background=theme.paper,
                            foreground=theme.ink, bordercolor=theme.line, lightcolor=theme.line,
                            darkcolor=theme.line, arrowcolor=theme.ink, insertcolor=theme.ink)
            style.map(name, fieldbackground=[("readonly", theme.paper), ("disabled", theme.hover)],
                      foreground=[("disabled", theme.muted), ("readonly", theme.ink)],
                      selectbackground=[("readonly", theme.paper)],
                      selectforeground=[("readonly", theme.ink)])
        style.configure("TCheckbutton", background=theme.background, foreground=theme.ink)
        style.map("TCheckbutton", background=[("active", theme.background)],
                  foreground=[("active", theme.ink)], indicatorcolor=[("selected", theme.accent), ("!selected", theme.paper)])
        style.configure("Treeview", background=theme.paper, fieldbackground=theme.paper,
                        foreground=theme.ink, borderwidth=0, rowheight=34)
        style.layout("Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
        style.configure("Treeview.Heading", background=theme.hover, foreground=theme.ink,
                        padding=(7, 8), font=("Segoe UI Semibold", 10), relief="flat")
        style.map("Treeview", background=[("selected", theme.selected)], foreground=[("selected", theme.ink)])
        style.map("Treeview.Heading", background=[("active", theme.selected)])
        for direction, sides in (("Vertical", "ns"), ("Horizontal", "ew")):
            name = f"{direction}.TScrollbar"
            style.layout(name, [(f"{direction}.Scrollbar.trough", {
                "sticky": sides, "children": [(f"{direction}.Scrollbar.thumb", {"sticky": "nswe", "expand": "1"})]})])
            style.configure(name, background=theme.scrollbar, troughcolor=theme.background,
                            bordercolor=theme.background, lightcolor=theme.scrollbar, darkcolor=theme.scrollbar, width=8)

    def preferences(self):
        self.heading("Einstellungen", "Darstellung von MagMate")
        panel = self.card(self.content)
        panel.pack(fill="x", pady=(0, 10))
        self.text(panel, "Farbschema", 14, "bold").pack(anchor="w", padx=12, pady=(10, 4))
        options = tk.Frame(panel, bg=theme.paper)
        options.pack(fill="x", padx=12, pady=(0, 10))
        for label, dark in (("Hell", False), ("Dunkel", True)):
            current = theme.dark == dark
            self.button(options, f"{label} · aktiv" if current else label,
                        lambda selected=dark: self.set_appearance(selected),
                        theme.accent if current else theme.paper,
                        theme.on_accent if current else theme.ink).pack(side="left", padx=(0, 6))
        language = self.card(self.content)
        language.pack(fill="x")
        self.text(language, "Sprache", 14, "bold").pack(anchor="w", padx=12, pady=(10, 3))
        self.text(language, "Deutsch · Englisch ist geplant", fg=theme.muted).pack(anchor="w", padx=12, pady=(0, 10))

    def set_appearance(self, dark):
        self.store.save_light_appearance(not dark)
        theme.dark = dark
        self.apply_appearance()
        self.workspace_top.configure(bg=theme.paper)
        self.workspace_title.configure(bg=theme.paper, fg=theme.muted)
        self.workspace_notice.configure(bg=theme.paper, fg=theme.accent)
        self.render()

    @staticmethod
    def text(parent, value, size=11, weight="normal", bg=None, fg=None, **options):
        bg = parent.cget("bg") if bg is None else bg
        fg = theme.ink if fg is None else fg
        return tk.Label(parent, text=value, font=("Segoe UI", size, weight),
                        bg=bg, fg=fg, anchor="w", justify="left", **options)

    @staticmethod
    def button(parent, title, command, bg=None, fg=None):
        bg = theme.paper if bg is None else bg
        fg = theme.ink if fg is None else fg
        return tk.Button(parent, text=title, command=command, bg=bg, fg=fg,
                         activebackground=theme.selected, activeforeground=theme.ink, font=("Segoe UI Semibold", 10),
                         relief="flat", bd=0, cursor="hand2", padx=12, pady=7,
                         highlightthickness=1, highlightcolor=theme.accent, highlightbackground=bg, takefocus=True)

    def nav_button(self, parent, key, compact=False):
        control = self.button(parent, key, lambda: self.show(key), RAIL, "#d0e4e2")
        control.configure(anchor="w", pady=3)
        control.pack(fill="x", pady=1)
        return control

    def card(self, parent, bg=None):
        bg = theme.paper if bg is None else bg
        return tk.Frame(parent, bg=bg, highlightthickness=1, highlightbackground=theme.line if bg == theme.paper else bg)

    def show(self, page):
        self.current = page
        self.notice.set("")
        self.render()

    def render(self):
        if self.current in ("Lager", "Kalender"):
            self.workspace_top.pack_forget()
            self.content.configure(bg=theme.background)
            self.workspace.configure(bg=theme.background)
        elif not self.workspace_top.winfo_manager():
            self.workspace_top.pack(fill="x", before=self.content)
        if self.current != "Lager":
            self.content.configure(bg=theme.background)
            self.workspace.configure(bg=theme.background)
        for key, button in self.nav.items():
            selected = key == self.current or (key == "Nachschub" and self.current == "Intern auffüllen")
            button.configure(bg=RAIL_ACTIVE if selected else RAIL, fg="#a2e3ca" if selected else RAIL_TEXT)
        for child in self.content.winfo_children():
            child.destroy()
        if self.current == "Übersicht":
            self.home()
        elif self.current == "Einstellungen":
            self.preferences()
        elif self.current == "Notizen & Ideen":
            self.notes_page.render()
        elif self.current in ("Lager", "Nachschub"):
            self.inventory()
        elif self.current == "Besorgungsliste":
            self.pick_list.render()
        elif self.current == "Lagerplätze":
            self.locations_page()
        elif self.current == "Intern auffüllen":
            self.internal_page()
        elif self.current == "Kalender":
            self.calendar_page.render()
        elif self.current == "Abfallmanagement":
            self.waste_page.render()
        elif self.current == "Rundgänge":
            self.rounds_page.render()
        elif self.current == "Kontakte":
            self.contacts_page.render()
        elif self.current == "Arbeitsplatzprofile":
            self.workplace_profiles.render()
        elif self.current == "Inventur":
            self.inventory_count.render()
        elif self.current == "Bestellungen":
            self.orders_page()
        elif self.current == "Buchungsverlauf":
            self.history()
        else:
            self.placeholder()

    def heading(self, title, subtitle, actions=()):
        area = tk.Frame(self.content, bg=theme.background)
        area.pack(fill="x", pady=(0, 12))
        copy = tk.Frame(area, bg=theme.background)
        copy.pack(side="left")
        self.text(copy, title, 24, "bold").pack(anchor="w")
        self.text(copy, subtitle, 10, fg=theme.muted).pack(anchor="w", pady=(2, 0))
        for name, command, primary in reversed(actions):
            self.button(area, name, command, theme.accent if primary else theme.paper,
                        theme.on_accent if primary else theme.ink).pack(side="right", padx=(7, 0))

    def home(self):
        active = [row for row in self.store.variants() if not row["archived"]]
        reorder = [row for row in active if supplier_need(row)]
        self.heading("Übersicht", datetime.now().strftime("%d.%m.%Y"),
                     [("Notizen & Ideen", lambda: self.show("Notizen & Ideen"), False),
                      ("Lager öffnen", lambda: self.show("Lager"), False),
                      ("Neuer Artikel", lambda: self.edit_form("new"), True)])
        self.due_rounds()
        self.upcoming_events()
        self.open_round_measures()

        stats = tk.Frame(self.content, bg=theme.background)
        stats.pack(fill="x", pady=(0, 12))
        for column, (count, label, page) in enumerate([
            (len(active), "Aktive Varianten", "Lager"),
            (len(reorder), "Beim Lieferanten", "Nachschub"),
            (len(self.store.internal_needs()), "Intern auffüllen", "Intern auffüllen"),
            (len(self.store.places()), "Lagerplätze", "Lagerplätze"),
        ]):
            stats.grid_columnconfigure(column, weight=1, uniform="metric")
            metric = self.card(stats)
            metric.grid(row=0, column=column, sticky="nsew", padx=(0, 8 if column < 3 else 0))
            self.text(metric, str(count), 23, "bold", theme.paper, theme.accent).pack(anchor="w", padx=13, pady=(5, 0))
            self.button(metric, label, lambda name=page: self.show(name), theme.paper, theme.ink).pack(anchor="w", padx=3, pady=(0, 4))
        panel = self.card(self.content)
        panel.pack(fill="both", expand=True)
        title = tk.Frame(panel, bg=theme.paper)
        title.pack(fill="x", padx=12, pady=(7, 4))
        self.text(title, "Nachbestellen beim Lieferanten", 15, "bold", theme.paper).pack(side="left")
        self.button(title, "Zur Nachschubliste", lambda: self.show("Nachschub")).pack(side="right")
        if reorder:
            self.make_table(panel, [("item","Artikel / Variante",270),("ordered","Unterwegs",95),("qty","Gesamtbestand",105),
                                    ("proposal","Bestellen",100)], [
                (str(row["id"]), (f'{row["name"]} · {row["label"]}', row["on_order"], row["quantity"], supplier_need(row)), "low")
                for row in reorder], on_open=self.open_stock).pack(fill="both", expand=True, padx=10, pady=(0, 10))
        else:
            self.text(panel, "Derzeit kein zusätzlicher Lieferantennachschub nötig.", bg=theme.paper, fg=theme.muted).pack(anchor="w", padx=16, pady=8)

    def due_rounds(self):
        pending = self.rounds_page.pending()
        if not pending:
            return
        rooms = self.rounds_page.due_rooms(pending)
        controls = "1 Kontrolle" if len(pending) == 1 else f"{len(pending)} Kontrollen"
        places = "1 Raum" if len(rooms) == 1 else f"{len(rooms)} Räumen"
        panel = self.card(self.content)
        panel.pack(fill="x", pady=(0, 9))
        self.text(panel, f"{controls} in {places} fällig", 13, "bold", theme.paper, theme.accent).pack(
            side="left", padx=10, pady=5)
        self.button(panel, "Rundgänge öffnen", self.rounds_page.open_today).pack(
            side="right", padx=6, pady=3)

    def open_round_measures(self):
        measures = self.rounds_page.store.measures()
        if not measures:
            return
        panel = self.card(self.content)
        panel.pack(fill="x", pady=(0, 10))
        header = tk.Frame(panel, bg=theme.paper)
        header.pack(fill="x", padx=10, pady=(4, 2))
        self.text(header, f"Offene Maßnahmen ({len(measures)})", 14, "bold", theme.paper).pack(side="left")
        self.button(header, "Alle Maßnahmen", self.rounds_page.open_measures).pack(side="right")
        for measure in measures[:3]:
            since = date.fromisoformat(measure["checked_on"]).strftime("%d.%m.")
            caption = f'{measure["place_label"]} · {measure["point_label"]}: {measure["result"]} · seit {since}'
            button = self.button(panel, caption, lambda key=measure["id"]: self.rounds_page.open_measures(key))
            button.configure(anchor="w", justify="left", wraplength=540, pady=3)
            button.pack(fill="x", padx=8, pady=(0, 2))

    def upcoming_events(self):
        today = date.today()
        tomorrow = today + timedelta(days=1)
        sunday = today + timedelta(days=6 - today.weekday())
        events = self.store.calendar_occurrences(today, max(tomorrow, sunday))
        panel = self.card(self.content)
        panel.pack(fill="x", pady=(0, 12))
        header = tk.Frame(panel, bg=theme.paper)
        header.pack(fill="x", padx=12, pady=(5, 4))
        self.text(header, "Anstehende Termine", 15, "bold", theme.paper).pack(side="left")
        self.button(header, "Kalender öffnen", lambda: self.show("Kalender")).pack(side="right")

        def open_event(index):
            event = events[index]
            self.calendar_page.view = "Tag"
            self.calendar_page.day = date.fromisoformat(event["day"])
            self.calendar_page.selected_event = event["id"]
            self.show("Kalender")

        if not events:
            self.text(panel, "Für heute, morgen und den Rest der Woche steht nichts an.",
                      bg=theme.paper, fg=theme.muted).pack(anchor="w", padx=12, pady=(0, 9))
            return
        records = []
        for index, event in enumerate(events):
            day = date.fromisoformat(event["day"])
            label = "Heute" if day == today else "Morgen" if day == tomorrow else WEEKDAYS[day.weekday()]
            when = f'{label}, {day:%d.%m.}'
            records.append((str(index), (when, event["time"] or "Ganztägig", event["title"]), ""))
        table = self.make_table(panel, [("day", "Heute, morgen und diese Woche", 205),
                                       ("time", "Beginn", 80), ("title", "Termin", 220)],
                                records, on_open=open_event)
        table.tree.configure(height=min(4, len(records)))
        table.pack(fill="x", padx=10, pady=(0, 8))

    def make_table(self, parent, columns, records, on_open=None):
        frame = tk.Frame(parent, bg=theme.paper)
        tree = ttk.Treeview(frame, columns=[col[0] for col in columns], show="headings", selectmode="browse")
        frame.grid_rowconfigure(0, weight=1)
        frame.grid_columnconfigure(0, weight=1)
        tree.grid(row=0, column=0, sticky="nsew")
        vertical = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        vertical.grid(row=0, column=1, sticky="ns")

        def scroll(first, last):
            vertical.set(first, last)
            if float(first) <= 0 and float(last) >= 1:
                vertical.grid_remove()
            else:
                vertical.grid()
        tree.configure(yscrollcommand=scroll)
        tree.tag_configure("low", foreground=theme.warning)
        tree.tag_configure("even", background=theme.stripe)
        for key, title, width in columns:
            tree.heading(key, text=title, anchor="w")
            tree.column(key, width=width, minwidth=min(width, 60), stretch=True)
        self.fill_table(tree, records)
        if on_open:
            tree.bind("<Double-1>", lambda event: on_open(int(tree.identify_row(event.y))) if tree.identify_row(event.y) else None)
            tree.bind("<Return>", lambda _: on_open(int(tree.selection()[0])) if tree.selection() else None)
        frame.tree = tree
        return frame

    @staticmethod
    def fill_table(tree, records):
        tree.delete(*tree.get_children())
        for index, (row_id, values, tag) in enumerate(records):
            tree.insert("", "end", iid=row_id, values=values,
                        tags=(tag, "even") if index % 2 else (tag,))

    def show_stock(self, row_id):
        self.selected_id = row_id
        self.update_stock_table()

    def open_stock(self, row_id, place_id=None):
        self.selected_place = place_id
        self.stock_selected_place = place_id
        self.stock_details = True
        self.stock_model = None
        self.stock_search.set("")
        self.stock_category.set("Alle Kategorien")
        self.stock_archive.set(False)
        self.selected_id = row_id
        self.show("Lager")

    def open_model(self, product):
        first = next((row for row in self.store.variants()
                      if row["product_id"] == product["id"] and not row["archived"]), None)
        if first:
            self.selected_place = None
            self.stock_selected_place = None
            self.selected_id = first["id"]
            self.stock_model = product["id"]
            self.stock_search.set("")
            self.stock_category.set(product["category"])
            self.stock_archive.set(False)
            self.show("Lager")

    def inventory(self):
        is_reorder = self.current == "Nachschub"
        background = theme.background
        if is_reorder:
            self.heading("Nachschub", "Bestellvorschläge berücksichtigen Bestand und bereits bestellte Mengen.",
                         [("Intern auffüllen", lambda: self.show("Intern auffüllen"), False),
                          ("Sammelbestellung", self.bulk_order, True)])
        else:
            titlebar = tk.Frame(self.content, bg=background)
            titlebar.pack(fill="x", pady=(1, 12))
            titles = tk.Frame(titlebar, bg=background)
            titles.pack(side="left")
            self.text(titles, "Lager", 24, "bold", theme.background, theme.ink).pack(anchor="w")
            self.text(titles, "Bestand und Lagerorte", 10, bg=theme.background, fg=theme.muted).pack(anchor="w", pady=(1, 0))
            self.button(titlebar, "Neuer Artikel", lambda: self.edit_form("new"), theme.accent, theme.on_accent).pack(side="right")
            self.button(titlebar, "QR-Etiketten", self.print_dialog, theme.paper, theme.ink).pack(side="right", padx=(0, 6))
        if is_reorder:
            manual = tk.Frame(self.content, bg=background)
            manual.pack(fill="x", pady=(0, 8))
            self.text(manual, "Manuelle Bestellung", 10, "bold").pack(side="left", padx=(0, 8))
            self.button(manual, "Lagerartikel erfassen", self.order_form).pack(side="left", padx=(0, 5))
            self.button(manual, "Freitext erfassen", lambda: self.order_form(manual=True)).pack(side="left")
        bar = tk.Frame(self.content, bg=background)
        bar.pack(fill="x", pady=(0, 9))
        options = ["Alle Kategorien"] + sorted({row["category"] for row in self.store.products()}, key=str.casefold)
        if self.stock_category.get() not in options:
            self.stock_category.set(options[0])
        if is_reorder:
            self.text(bar, "Suchen").pack(side="left", padx=(0, 6))
            search_group = category_group = bar
        else:
            bar.grid_columnconfigure(0, weight=2, uniform="stock_filters")
            bar.grid_columnconfigure(1, weight=1, uniform="stock_filters")
            search_group = tk.Frame(bar, bg=background)
            search_group.grid(row=0, column=0, sticky="ew", padx=(0, 10))
            category_group = tk.Frame(bar, bg=background)
            category_group.grid(row=0, column=1, sticky="ew")
            self.text(search_group, "Artikel suchen", 10, "bold", theme.background, theme.ink).pack(anchor="w", pady=(0, 4))
            self.text(category_group, "Kategorie", 10, "bold", theme.background, theme.ink).pack(anchor="w", pady=(0, 4))
            search_surface = Surface(search_group, padding=6, radius=8)
            search_surface.configure(height=38)
            search_surface.pack(fill="x")
            search_group = search_surface.inner
            self.style.configure("Stock.TCombobox", fieldbackground=theme.paper, background=theme.paper,
                                 bordercolor=theme.line, lightcolor=theme.line, darkcolor=theme.line,
                                 arrowcolor=theme.ink, padding=(7, 7))
            self.style.map("Stock.TCombobox", fieldbackground=[("readonly", theme.paper)],
                           foreground=[("readonly", theme.ink)], selectbackground=[("readonly", theme.paper)],
                           selectforeground=[("readonly", theme.ink)])
        self.search_box = tk.Entry(search_group, textvariable=self.stock_search, font=("Segoe UI", 11), relief="flat",
            highlightthickness=1 if is_reorder else 0, highlightbackground=theme.line, highlightcolor=theme.accent,
            bg=theme.paper, fg=theme.ink, insertbackground=theme.ink)
        if is_reorder:
            self.search_box.pack(side="left", fill="x", expand=True, ipady=5)
        else:
            self.search_box.pack(fill="both", expand=True, padx=4)
        self.categories = ttk.Combobox(category_group, state="readonly", textvariable=self.stock_category,
            values=options, width=20, style="TCombobox" if is_reorder else "Stock.TCombobox")
        self.categories.pack(side="left", padx=8) if is_reorder else self.categories.pack(fill="x")
        if is_reorder:
            scope = ttk.Combobox(bar, state="readonly", textvariable=self.reorder_filter, width=16,
                                 values=("Alle offenen", "Bestellbedarf", "Ware unterwegs"))
            scope.pack(side="left")
            scope.bind("<<ComboboxSelected>>", lambda _: self.update_stock_table())
        if not is_reorder:
            extras = tk.Frame(self.content, bg=background)
            extras.pack(side="bottom", fill="x")
            self.style.configure("Stock.TCheckbutton", background=theme.background, foreground=theme.muted)
            self.style.map("Stock.TCheckbutton", background=[("active", theme.background)],
                           foreground=[("active", theme.ink)])
            ttk.Checkbutton(extras, text="Archiv anzeigen", variable=self.stock_archive, style="Stock.TCheckbutton",
                            command=self.update_stock_table).pack(side="left", padx=(0, 5), pady=4)
            if self.stock_model is not None:
                self.button(extras, "Alle Modelle", self.clear_model, theme.background, theme.accent).pack(side="left", padx=(7, 0))
            details_button = self.button(extras, "Gesamtübersicht" if self.stock_details else "Artikeldetails",
                                         self.toggle_stock_details, theme.background, theme.accent)
            details_button.configure(pady=4, padx=5)
            details_button.pack(side="right")
        self.search_box.bind("<KeyRelease>", lambda _: self.update_stock_table())
        self.categories.bind("<<ComboboxSelected>>", lambda _: self.update_stock_table())
        if not is_reorder:
            booking_surface = Surface(self.content, padding=7)
            booking_surface.configure(height=80)
            booking_surface.pack(side="bottom", fill="x", pady=(10, 5))
            self.stock_action_bar = booking_surface.inner
            _, surface = self.stock_surface(self.content)
            content = tk.Frame(surface, bg=theme.paper)
            shell = tk.Frame(content, bg=theme.paper)
        else:
            content = tk.Frame(self.content, bg=background)
            shell = self.card(content)
        content.pack(fill="both", expand=True)
        content.grid_columnconfigure(0, weight=1)
        content.grid_rowconfigure(0, weight=1)
        shell.grid(row=0, column=0, sticky="nsew")
        if is_reorder:
            columns = [("article","Artikel / Variante",125), ("qty","Auf Lager",77),
                       ("ordered","Bestellt, noch offen",128), ("action","Bestellvorschlag",112)]
        else:
            columns = [("article","Artikel",140), ("category","Kategorie",83),
                       ("location","Lagerort",160), ("local","Menge hier",82), ("total","Gesamt",65), ("status","Status",82)]
        if is_reorder:
            table = self.make_table(shell, columns, (), on_open=self.show_stock)
            self.reorder_columns = columns
            header_font = font.Font(self, family="Segoe UI Semibold", size=10)
            horizontal = ttk.Scrollbar(table, orient="horizontal", command=table.tree.xview)
            horizontal.grid(row=1, column=0, sticky="ew")

            def scroll_reorder(first, last):
                horizontal.set(first, last)
                if float(first) <= 0 and float(last) >= 1:
                    horizontal.grid_remove()
                else:
                    horizontal.grid()
            table.tree.configure(xscrollcommand=scroll_reorder)
            for key, title, width in columns:
                minimum = max(width, header_font.measure(title + " ▼") + 16)
                table.tree.column(key, minwidth=minimum, width=minimum)
                table.tree.heading(key, command=lambda field=key: self.sort_reorder(field))
            table.pack(fill="both", expand=True, padx=1, pady=1)
            self.stock_tree = table.tree
        else:
            self.stock_columns = columns
            self.stock_tree = StockTable(shell, columns, self.sort_stock,
                lambda: self.toggle_stock_details() if not self.stock_details and self.stock_tree.selection() else None)
            self.stock_tree.pack(fill="both", expand=True)
        self.stock_tree.bind("<<TreeviewSelect>>", self.stock_selection)
        detail_panel = self.card(content)
        if is_reorder or self.stock_details:
            detail_panel.grid(row=0, column=1, sticky="ns", padx=(10, 0))
        detail_panel.configure(width=246)
        detail_panel.pack_propagate(False)
        self.detail_canvas = tk.Canvas(detail_panel, bg=theme.paper, bd=0, highlightthickness=0)
        detail_scroll = ttk.Scrollbar(detail_panel, orient="vertical", command=self.detail_canvas.yview)
        detail_scroll.pack(side="right", fill="y")
        self.detail_canvas.pack(side="left", fill="both", expand=True)
        self.detail_canvas.configure(yscrollcommand=detail_scroll.set)
        self.detail = tk.Frame(self.detail_canvas, bg=theme.paper)
        detail_window = self.detail_canvas.create_window(0, 0, anchor="nw", window=self.detail)
        self.detail_canvas.bind("<Configure>", lambda event: self.detail_canvas.itemconfigure(detail_window, width=event.width))
        self.detail.bind("<Configure>", lambda _: self.detail_canvas.configure(scrollregion=self.detail_canvas.bbox("all")))
        self.detail_canvas.bind("<MouseWheel>", self.scroll_detail)
        self.stock_count = tk.StringVar()
        statusbar = tk.Frame(self.content, bg=background)
        statusbar.pack(fill="x", pady=(5, 0))
        tk.Label(statusbar, textvariable=self.stock_count, bg=background, fg=theme.muted, font=("Segoe UI", 9)).pack(side="left")
        if not is_reorder:
            tk.Label(statusbar, textvariable=self.notice, bg=background, fg=theme.accent,
                     font=("Segoe UI", 9)).pack(side="right")
        self.update_stock_table()

    @staticmethod
    def stock_surface(parent):
        canvas = Surface(parent, padding=6)
        canvas.pack(fill="both", expand=True)
        return canvas, canvas.inner

    def clear_model(self):
        self.stock_model = None
        self.stock_search.set("")
        self.stock_category.set("Alle Kategorien")
        self.render()

    def toggle_stock_details(self):
        self.stock_details = not self.stock_details
        self.render()

    def sort_reorder(self, field):
        key, descending = self.reorder_sort
        self.reorder_sort = (field, not descending if key == field else field != "article")
        self.update_stock_table()

    def sort_stock(self, field):
        key, descending = self.stock_sort
        self.stock_sort = (field, not descending if key == field else False)
        self.update_stock_table()

    def update_stock_table(self):
        text = self.stock_search.get().strip().casefold()
        category = self.stock_category.get()
        reorder = self.current == "Nachschub"
        locations = self.store.stock_locations() if not reorder else {}
        scope = self.reorder_filter.get()
        records = []
        listed_variants = set()
        self.stock_rows = {}
        for row in self.store.variants():
            proposal = supplier_need(row)
            if reorder and (row["archived"] or not (proposal or row["on_order"])):
                continue
            if reorder and (scope == "Bestellbedarf" and not proposal or
                            scope == "Ware unterwegs" and not row["on_order"]):
                continue
            if not reorder and self.stock_model is not None and row["product_id"] != self.stock_model:
                continue
            if not reorder and row["archived"] and not self.stock_archive.get():
                continue
            if category != "Alle Kategorien" and category != row["category"]:
                continue
            status = ("Archiviert" if row["archived"] else "Bestellen" if proposal else
                      "Bestellt" if row["on_order"] else "In Ordnung")
            caption = f'{row["name"]} · {row["label"]}'
            terms = " ".join(row[key] for key in ("name", "label", "code", "category")).casefold()
            tag = "low" if proposal and not row["archived"] else ""
            if reorder:
                if text in f'{terms} {row["shelf"].casefold()}':
                    key = str(row["id"])
                    records.append((key, (caption, row["quantity"], row["on_order"], proposal), tag))
                    self.stock_rows[key] = (row["id"], None)
            else:
                if row["name"].casefold().endswith(" " + row["label"].casefold()):
                    caption = row["name"]
                for place in locations.get(row["id"], [None]):
                    location = "Kein Lagerort"
                    if place:
                        name = place["name"]
                        if place["same_name"] > 1:
                            name += f' ({place["code"]})'
                        location = place_title(name, place["hall"])
                    extra = f'{location} {place["code"] if place else ""}'.casefold()
                    if text not in f"{terms} {extra}":
                        continue
                    place_id = place["id"] if place else None
                    key = str(row["id"]) if row["id"] not in listed_variants else f'{row["id"]}:{place_id}'
                    listed_variants.add(row["id"])
                    values = (caption, row["category"], location, place["quantity"] if place else 0,
                              row["quantity"], status)
                    records.append((key, values, tag))
                    self.stock_rows[key] = (row["id"], place_id)
        if not reorder:
            field, descending = self.stock_sort
            column = [key for key, _, _ in self.stock_columns].index(field)
            def sort_key(record):
                value = record[1][column]
                return value.casefold() if isinstance(value, str) else value
            records.sort(key=sort_key, reverse=descending)
            for key, title, _ in self.stock_columns:
                arrow = (" ▼" if descending else " ▲") if key == field else ""
                self.stock_tree.heading(key, text=title + arrow)
            shown_totals = set()
            for index, (key, values, tag) in enumerate(records):
                variant_id = self.stock_rows[key][0]
                if variant_id in shown_totals:
                    records[index] = (key, (*values[:4], "", values[5]), tag)
                shown_totals.add(variant_id)
        if reorder:
            field, descending = self.reorder_sort
            column = [key for key, _, _ in self.reorder_columns].index(field)
            records.sort(key=lambda record: record[1][column].casefold() if column == 0 else record[1][column],
                         reverse=descending)
            for key, title, _ in self.reorder_columns:
                arrow = (" ▼" if descending else " ▲") if key == field else ""
                self.stock_tree.heading(key, text=title + arrow)
        if reorder:
            self.fill_table(self.stock_tree, records)
        else:
            self.stock_tree.replace(records)
        ids = self.stock_tree.get_children()
        candidate = next((key for key in ids if self.stock_rows[key] == (self.selected_id, self.stock_selected_place)),
                         next((key for key in ids if self.stock_rows[key][0] == self.selected_id), None))
        if candidate or ids:
            selected = candidate or ids[0]
            self.stock_tree.selection_set(selected)
            self.stock_tree.see(selected)
        if records:
            variants = len({variant_id for variant_id, _ in self.stock_rows.values()})
            if reorder:
                needed = sum(record[1][3] > 0 for record in records)
                pending = sum(record[1][2] > 0 for record in records)
                self.stock_count.set(f"{needed} mit Bestellbedarf · {pending} mit Ware unterwegs")
            else:
                self.stock_count.set(f"{variants} Varianten · {len(records)} Zeilen")
        else:
            self.stock_count.set("Keine passenden Varianten.")
        self.stock_selection()

    def stock_actions(self, item, place_id):
        bar = self.stock_action_bar
        for child in bar.winfo_children():
            child.destroy()
        summary = tk.Frame(bar, bg=theme.paper)
        summary.pack(side="left", padx=(10, 15), pady=9)
        if item is None:
            self.text(summary, "Kein passender Artikel ausgewählt.", bg=theme.paper, fg=theme.muted).pack(anchor="w")
            return
        self.text(summary, f'{item["name"]} · {item["label"]}', 12, "bold", theme.paper, theme.ink,
                  wraplength=310).pack(anchor="w")
        place = next((p for p in self.store.locations(item["id"]) if p["id"] == place_id), None)
        caption = f'{self.place_display(place)} · {place["quantity"]} hier' if place else "Noch kein Lagerort zugeordnet"
        self.text(summary, caption, 10, bg=theme.paper, fg=theme.muted, wraplength=310).pack(anchor="w")
        actions = tk.Frame(bar, bg=theme.paper)
        actions.pack(side="right", padx=(0, 10), pady=6)
        if item["archived"]:
            self.text(actions, "Archiviert", bg=theme.paper, fg=theme.muted).pack()
            return
        take = self.button(actions, "Entnahme", lambda: self.booking(item, "Entnahme", fixed_place=place_id),
                           theme.accent, theme.on_accent)
        take.pack(side="left", padx=(0, 5))
        if not place or not place["quantity"]:
            take.configure(state="disabled")
        self.button(actions, "Zugang", lambda: self.booking(item, "Zugang", fixed_place=place_id), theme.paper, theme.ink).pack(side="left")

    def stock_selection(self, _=None):
        selection = self.stock_tree.selection()
        variant_id, place_id = self.stock_rows.get(selection[0], (None, None)) if selection else (None, None)
        row = self.store.one(variant_id) if variant_id is not None else None
        self.selected_id = variant_id
        if self.current == "Lager":
            self.stock_selected_place = place_id
            self.selected_place = place_id
            self.stock_actions(row, place_id)
        if self.current == "Lager" and not self.stock_details:
            return
        for child in self.detail.winfo_children():
            child.destroy()
        if row is None:
            self.text(self.detail, "Keine Variante ausgewählt", bg=theme.paper, fg=theme.muted).pack(anchor="w", padx=11, pady=12)
            return
        header = self.text(self.detail, row["name"], 16, "bold", theme.paper, wraplength=199)
        header.pack(fill="x", padx=12, pady=(12, 2))
        self.text(self.detail, f'{row["label"]}  ·  {row["category"]}', 10, bg=theme.paper, fg=theme.muted, wraplength=199).pack(fill="x", padx=12)
        for title, key in (("Gesamtbestand", "quantity"), ("Nachbestellen ab", "threshold"), ("Auffüllziel", "target")):
            line = tk.Frame(self.detail, bg=theme.paper)
            line.pack(fill="x", padx=12, pady=(4, 0))
            self.text(line, title, 10, bg=theme.paper, fg=theme.muted).pack(side="left")
            self.text(line, str(row[key]), 12, "bold", theme.paper, theme.accent).pack(side="right")
        proposed = supplier_need(row)
        if row["archived"]:
            status = "Archiviert"
        elif proposed:
            status = f"{proposed} extern bestellen"
        elif row["on_order"]:
            status = f'Bestellt · {row["on_order"]} unterwegs'
        else:
            status = "Bestand in Ordnung"
        self.text(self.detail, status, 10, "bold", theme.amber if proposed else theme.success, theme.warning if proposed else theme.accent,
                  padx=7, pady=4).pack(fill="x", padx=12, pady=7)
        if proposed and row["on_order"]:
            self.text(self.detail, f'{row["on_order"]} bereits unterwegs', 9, bg=theme.paper, fg=theme.muted).pack(anchor="w", padx=12)
        self.text(self.detail, f'Artikelcode {row["code"]}', 9, bg=theme.paper, fg=theme.muted).pack(fill="x", padx=12, pady=(0, 5))
        self.text(self.detail, "Bestand je Lagerplatz", 11, "bold", theme.paper).pack(anchor="w", padx=12, pady=(10, 3))
        for place in self.store.locations(row["id"]):
            place_text = f'{self.place_display(place)}  |  {place["quantity"]}'
            if place["threshold"] is not None and place["role"] == "Ausgabeplatz":
                place_text += f'\nAuffüllen ab {place["threshold"]} · Auffüllziel {place["target"]}'
            self.text(self.detail, place_text, 9, bg=theme.paper, fg=theme.muted, wraplength=197).pack(anchor="w", padx=12, pady=3)


        def action(label, command, primary=False):
            self.button(self.detail, label, command, theme.accent if primary else theme.hover,
                        theme.on_accent if primary else theme.ink).pack(fill="x", padx=12, pady=(0, 3))
        if not row["archived"]:
            if self.current == "Nachschub" or proposed:
                action("Bestellposition erfassen", lambda: self.order_form(row), self.current == "Nachschub")
            if self.current == "Nachschub":
                if row["on_order"]:
                    action("Bestellungen öffnen", lambda: self.show("Bestellungen"))
                return
            pair = tk.Frame(self.detail, bg=theme.paper)
            pair.pack(fill="x", padx=12, pady=(0, 3))
            for i, kind in enumerate(("Entnahme", "Zugang")):
                pair.grid_columnconfigure(i, weight=1)
                self.button(pair, kind, lambda k=kind: self.booking(row, k), theme.accent if i == 0 else theme.hover,
                            theme.on_accent if i == 0 else theme.ink).grid(row=0, column=i, sticky="ew", padx=(0, 4 if i == 0 else 0))
            action("Umbuchen", lambda: self.transfer_form(row), True)
            if any(p["role"] == "Ausgabeplatz" for p in self.store.places()):
                action("Vorrat am Ausgabeplatz", lambda: self.limits_form(row))
            action("Inventurkorrektur", lambda: self.booking(row, "Inventurkorrektur"))
        action("Bearbeiten", lambda: self.edit_form("edit", row))
        if not row["archived"]:
            action("Variante hinzufügen", lambda: self.edit_form("variant", row))
        action("Etiketten als PDF", lambda: self.labels([row], self.store.locations(row["id"])))
        action("Reaktivieren" if row["archived"] else "Archivieren", lambda: self.archive(row))

        def bind_wheel(parent):
            parent.bind("<MouseWheel>", self.scroll_detail)
            for child in parent.winfo_children():
                bind_wheel(child)

        bind_wheel(self.detail)
        self.detail_canvas.yview_moveto(0)

    def scroll_detail(self, event):
        self.detail_canvas.yview_scroll(-int(event.delta / 120), "units")

    def focus_search(self, _):
        if self.current not in ("Lager", "Nachschub"):
            self.show("Lager")
        self.search_box.focus_set()
        self.search_box.selection_range(0, "end")

    def history(self):
        self.heading("Buchungsverlauf", "Bestandsbewegungen und Umbuchungen zwischen Lagerplätzen.")
        search = tk.StringVar()
        entry = tk.Entry(self.content, textvariable=search, font=("Segoe UI", 11), relief="flat",
                         highlightthickness=1, highlightbackground=theme.line, highlightcolor=theme.accent)
        self.text(self.content, "Nach Artikel, Code oder Buchungsart suchen", 10, fg=theme.muted).pack(anchor="w", pady=(0, 4))
        entry.pack(fill="x", ipady=5, pady=(0, 8))
        table = self.make_table(self.content, [("date","Zeitpunkt",135),("item","Artikel / Variante",185),
            ("type","Buchung",105),("amount","Menge",56),("balance","Gesamt",55),("route","Lagerplatz / Weg",142),("note","Notiz",100)], ())
        table.pack(fill="both", expand=True)
        entries = self.store.movements()
        place_names = {place["code"]: self.place_display(place) for place in self.store.places()}

        def route_name(route):
            return " → ".join(place_names.get(code, code) for code in route.split(" → "))
        def refill(_=None):
            text = search.get().strip().casefold()
            self.fill_table(table.tree, [
                (str(row["id"]), (stamp(row["at"]), f'{row["name"]} · {row["label"]}', row["kind"],
                                  str(row["amount"]) if row["kind"] == "Umbuchung" else f'{row["amount"]:+}', row["balance"], route_name(row["route"]), row["note"]), "")
                for row in entries if text in (" ".join(row[key] for key in ("name", "label", "code", "kind", "route", "note")) + " " + route_name(row["route"])).casefold()])
        entry.bind("<KeyRelease>", refill)
        refill()

    def locations_page(self):
        self.heading("Lagerplätze", "Räume, Regale, Kästen und andere Lagerorte.",
                     [("Neuer Lagerplatz", lambda: self.place_form(), True)])
        places = {place["id"]: place for place in self.store.places()}
        actions = tk.Frame(self.content, bg=theme.background)
        actions.pack(fill="x", pady=(0, 6))
        self.button(actions, "Alle Platzetiketten als PDF",
                    lambda: self.labels([], list(places.values()))).pack(side="right")
        table = self.make_table(self.content, [
            ("hall", "Halle / Bereich", 135), ("name", "Bezeichnung", 210),
            ("role", "Rolle", 110)], [
            (str(row["id"]), (row["hall"] or "–", row["name"], row["role"]), "")
            for row in places.values()
        ])
        table.tree.configure(height=5)
        table.pack(fill="x", pady=(0, 9))
        panel = self.card(self.content)
        panel.pack(fill="both", expand=True)

        def show_contents(_=None):
            for child in panel.winfo_children():
                child.destroy()
            selected = table.tree.selection()
            if not selected:
                self.text(panel, "Wähle einen Lagerplatz.", bg=theme.paper).pack(anchor="w", padx=12, pady=10)
                return
            place = places[int(selected[0])]
            self.selected_place = place["id"]
            header = tk.Frame(panel, bg=theme.paper)
            header.pack(fill="x", padx=9, pady=6)
            display = self.place_display(place)
            self.text(header, display, 12, "bold", theme.paper, wraplength=335).pack(side="left")
            self.button(header, "Bearbeiten", lambda: self.place_form(place)).pack(side="right")
            self.button(header, "Platzetikett", lambda: self.labels([], [place])).pack(side="right")
            self.button(header, "Inventur", lambda: self.open_inventory_count(place["id"])).pack(side="right")
            records = self.store.contents(place["id"])
            if not records:
                self.text(panel, "Dieser Platz ist leer.", bg=theme.paper, fg=theme.muted).pack(anchor="w", padx=12, pady=7)
                return
            self.make_table(panel, [("item", "Artikel / Variante", 210), ("qty", "Menge hier", 100)],
                [(str(row["id"]), (f'{row["name"]} · {row["label"]}', row["quantity"]), "") for row in records],
                on_open=lambda variant_id: self.open_stock(variant_id, place["id"])).pack(fill="both", expand=True, padx=9, pady=(0, 9))

        ids = table.tree.get_children()
        if ids:
            selected = str(self.selected_place)
            selected = selected if selected in ids else ids[0]
            table.tree.selection_set(selected)
            table.tree.see(selected)
        table.tree.bind("<<TreeviewSelect>>", show_contents)
        show_contents()

    def open_inventory_count(self, place_id):
        count = self.inventory_count
        if count.place_id != place_id and any(value.strip() for value in count.entries.values()):
            if not messagebox.askyesno("Lagerplatz wechseln",
                    "Gezählte Mengen des bisherigen Platzes verwerfen?", parent=self):
                return
        if count.place_id != place_id:
            count.place_id = place_id
            count.baseline = {row["id"]: row for row in self.store.count_rows(place_id)}
            count.entries.clear()
            count.changed.clear()
        self.show("Inventur")

    def place_form(self, item=None):
        item = dict(item) if item else {}
        def save():
            self.selected_place = self.store.save_place("", name.get(), hall.get(), role.get(), item.get("id"))
            self.show("Lagerplätze")
            self.notice.set("Lagerplatz gespeichert.")
        window, form = self.dialog("Lagerplatz bearbeiten" if item else "Neuer Lagerplatz",
            "Benenne den Ort so, wie ihr ihn nennt. Zum Beispiel Ausgaberaum oder linker Kasten.",
            "Speichern", save)
        name, first = self.field(form, "Bezeichnung", item.get("name", ""), row=0)
        halls = sorted({p["hall"] for p in self.store.places() if p["hall"]}, key=str.casefold)
        hall, _ = self.field(form, "Halle oder Bereich (optional)", item.get("hall", ""), options=halls, row=1)
        role, role_field = self.field(form, "Rolle", item.get("role", "Ausgabeplatz"),
                                      options=("Hauptlager", "Ausgabeplatz"), row=2)
        role_field.configure(state="readonly")
        self.open_dialog(window, first)

    def internal_page(self):
        self.heading("Intern auffüllen", "Ausgabeplätze mit Nachschubbedarf aus dem Hauptlager.",
                     [("Zum Lieferantennachschub", lambda: self.show("Nachschub"), False)])
        needs = self.store.internal_needs()
        if not needs:
            self.text(self.content, "Für keinen Ausgabeplatz wird derzeit Auffüllen vorgeschlagen.",
                      fg=theme.muted).pack(anchor="w")
            return

        def open_transfer(key):
            row = needs[key]
            if not row["main_quantity"]:
                messagebox.showinfo("Intern auffüllen", "Im Hauptlager ist aktuell kein Bestand verfügbar.", parent=self)
                return
            item = self.store.one(row["id"])
            self.transfer_form(item, row["place_id"], need(row))

        table = self.make_table(self.content, [
            ("item", "Artikel / Variante", 145), ("place", "Ausgabeplatz", 180),
            ("qty", "Vor Ort", 60), ("need", "Bis Ziel", 60), ("available", "Intern verfügbar", 110)
        ], [(str(index), (f'{row["name"]} · {row["label"]}', place_title(row["place_name"], row["hall"]),
             row["quantity"], need(row), min(need(row), row["main_quantity"])), "low")
            for index, row in enumerate(needs)], on_open=open_transfer)
        table.pack(fill="both", expand=True)
        table.tree.selection_set("0")

        def selected_transfer():
            selected = table.tree.selection()
            if selected:
                open_transfer(int(selected[0]))
        footer = tk.Frame(self.content, bg=theme.background)
        footer.pack(fill="x", pady=(8, 0))
        self.button(footer, "Auswahl umbuchen", selected_transfer, theme.accent, theme.on_accent).pack(side="right")


    def orders_page(self):
        self.heading("Bestellungen", "Spaltenüberschrift anklicken, um die Liste zu sortieren.",
                     [("Lagerartikel erfassen", self.order_form, False),
                      ("Freitext erfassen", lambda: self.order_form(manual=True), True)])
        filters = tk.Frame(self.content, bg=theme.background)
        filters.pack(fill="x", pady=(0, 9))
        self.text(filters, "Anzeigen").pack(side="left", padx=(0, 7))
        status = ttk.Combobox(filters, state="readonly", values=("Offen", "Alle Positionen"), width=17)
        status.current(0)
        status.pack(side="left")
        self.text(filters, "Suchen").pack(side="left", padx=(15, 6))
        search = ttk.Entry(filters, textvariable=self.order_search)
        search.pack(side="left", fill="x", expand=True)
        rows = {str(row["id"]): row for row in self.store.purchases()}
        columns = [
            ("date", "Bestellt am", 108), ("item", "Artikel / Variante", 160),
            ("supplier", "Lieferant", 100), ("reference", "Referenz", 105),
            ("qty", "Bestellt", 70), ("open", "Offen", 65), ("state", "Status", 130),
        ]
        table = self.make_table(self.content, columns, ())
        table.pack(fill="both", expand=True)
        detail = self.card(self.content)
        detail.pack(fill="x", pady=(8, 0))

        def is_open(row):
            return row["quantity"] > row["received"] and not row["cancelled"]

        def show_order(_=None):
            for child in detail.winfo_children():
                child.destroy()
            selected = table.tree.selection()
            if not selected:
                self.text(detail, "Keine passenden Bestellpositionen.", bg=theme.paper, fg=theme.muted).pack(anchor="w", padx=10, pady=9)
                return
            row = rows[selected[0]]
            self.selected_order = row["id"]
            actions = tk.Frame(detail, bg=theme.paper)
            if is_open(row):
                actions.pack(side="right", padx=8, pady=6)
                related = [item for item in rows.values() if is_open(item) and row["reference"]
                           and item["supplier"].casefold() == row["supplier"].casefold()
                           and item["reference"].casefold() == row["reference"].casefold()]
                if len(related) > 1:
                    self.button(actions, f"Lieferung buchen ({len(related)})",
                                lambda: open_delivery(self, related), theme.accent, theme.on_accent).pack(side="left", padx=4)
                else:
                    label = "Lieferung erfassen" if row["variant_id"] is None else "Wareneingang buchen"
                    self.button(actions, label, lambda: self.receive_form(row), theme.accent, theme.on_accent).pack(side="left", padx=4)
                self.button(actions, "Rest stornieren", lambda: self.cancel_order(row)).pack(side="left")
            ordered = datetime.fromisoformat(row["ordered_at"]).astimezone()
            caption = f'Position Nr. {row["id"]} · Bestellt am {ordered:%d.%m.%Y}'
            self.text(detail, caption, 10, "bold", theme.paper).pack(anchor="w", padx=10, pady=(6, 1))
            remainder = f'{row["quantity"]-row["received"]} storniert' if row["cancelled"] else f'{row["quantity"]-row["received"]} offen'
            self.text(detail, f'{row["quantity"]} bestellt · {row["received"]} geliefert · {remainder}',
                      10, bg=theme.paper, fg=theme.muted).pack(anchor="w", padx=10, pady=(0, 6))

        def refill(_=None):
            records = []
            query = self.order_search.get().strip().casefold()
            field, descending = self.order_sort
            column = [key for key, _, _ in columns].index(field)
            for key, row in rows.items():
                if status.get() == "Offen" and not is_open(row):
                    continue
                state = ("Rest storniert" if row["received"] else "Storniert") if row["cancelled"] else (
                    "Geliefert" if not is_open(row) else "Teillieferung" if row["received"] else "Offen")
                article = row["name"] if row["variant_id"] is None else f'{row["name"]} · {row["label"]}'
                terms = f'{article} {row["code"]} {row["supplier"]} {row["reference"]} {state}'
                if query not in terms.casefold():
                    continue
                ordered = datetime.fromisoformat(row["ordered_at"]).astimezone()
                records.append((key, (ordered.strftime("%d.%m.%Y"), article, row["supplier"], row["reference"] or "–",
                    row["quantity"], row["quantity"]-row["received"] if is_open(row) else 0, state), ""))
            def sort_key(record):
                if field == "date":
                    return datetime.fromisoformat(rows[record[0]]["ordered_at"]).timestamp()
                value = record[1][column]
                return value.casefold() if isinstance(value, str) else value
            records.sort(key=sort_key, reverse=descending)
            for key, title, _ in columns:
                arrow = (" ▼" if descending else " ▲") if key == field else ""
                table.tree.heading(key, text=title + arrow)
            self.fill_table(table.tree, records)
            keys = table.tree.get_children()
            if keys:
                previous = str(self.selected_order)
                table.tree.selection_set(previous if previous in keys else keys[0])
            show_order()
        status.current(1 if self.order_filter else 0)
        def filter_orders(event):
            self.order_filter = status.current() == 1
            refill(event)

        def sort_orders(field):
            key, descending = self.order_sort
            self.order_sort = (field, not descending if key == field else field == "date")
            refill()

        for key, _, _ in columns:
            table.tree.heading(key, command=lambda field=key: sort_orders(field))
        search.bind("<KeyRelease>", refill)
        status.bind("<<ComboboxSelected>>", filter_orders)
        table.tree.bind("<<TreeviewSelect>>", show_order)
        refill()

    def bulk_order(self):
        rows = []
        for key in self.stock_tree.get_children():
            caption, _, _, proposed = self.stock_tree.item(key, "values")
            if int(proposed):
                rows.append((int(key), caption, int(proposed)))
        if rows:
            open_bulk_order(self, rows)
        else:
            messagebox.showinfo("Sammelbestellung", "In der aktuellen Ansicht gibt es keine Bestellvorschläge.",
                                parent=self)

    def order_date_field(self, form, row):
        return self.field(form, "Bestellt am (TT.MM.JJJJ)", date.today().strftime("%d.%m.%Y"), row=row)

    def order_form(self, item=None, *, manual=False):
        variants = {} if manual else {f'{row["name"]} · {row["label"]} ({row["code"]})': row["id"]
                                      for row in self.store.variants() if not row["archived"]}
        chosen = next((key for key, row_id in variants.items() if item is not None and item["id"] == row_id), "")

        def save():
            if manual:
                self.selected_order = self.store.order_manual(
                    variant.get(), supplier.get(), reference.get(), amount.get(), ordered.get())
            else:
                if variant.get() not in variants:
                    raise ValueError("Bitte eine Variante auswählen.")
                self.selected_order = self.store.order(
                    variants[variant.get()], supplier.get(), reference.get(), amount.get(), ordered.get())
            self.order_filter = False
            self.order_search.set("")
            self.show("Bestellungen")
            self.notice.set("Bestellposition erfasst.")

        title = "Freitextbestellung erfassen" if manual else "Bestellposition erfassen"
        description = ("Gib ein, was du beim Lieferanten bestellt hast. Größe oder Ausführung kannst du dazuschreiben."
                       if manual else "Erfasse hier eine Bestellung, die du beim Lieferanten aufgegeben hast.")
        window, form = self.dialog(title, description, "Erfassen", save)
        variant, selector = self.field(form, "Artikelbezeichnung" if manual else "Artikel / Variante",
                                       chosen, options=None if manual else list(variants), row=0)
        if not manual:
            selector.configure(state="readonly")
        supplier, focus = self.field(form, "Lieferant", row=1)
        reference, _ = self.field(form, "Bestellreferenz (optional)", row=2)
        suggested = supplier_need(item) if item is not None else 0
        amount, _ = self.field(form, "Bestellmenge", str(suggested) if suggested else "", row=3)
        ordered, _ = self.order_date_field(form, 4)
        self.open_dialog(window, focus if chosen else selector)

    def receive_form(self, row):
        if row["variant_id"] is None:
            remaining = row["quantity"] - row["received"]

            def save():
                self.store.receive(row["id"], None, amount.get())
                self.order_filter = self.order_filter or int(amount.get()) == remaining
                self.render()
                self.notice.set("Liefermenge zur Freitextbestellung erfasst.")

            window, form = self.dialog("Lieferung erfassen",
                f'{row["name"]} · {remaining} offen. Die Lieferung wird bei der Bestellung vermerkt.',
                "Lieferung erfassen", save)
            amount, focus = self.field(form, "Jetzt geliefert", row=0)
            self.open_dialog(window, focus)
            return
        choices = self.place_choices([p for p in self.store.places() if p["role"] == "Hauptlager"])
        if not choices:
            messagebox.showinfo("Wareneingang", "Lege zuerst einen Platz im Hauptlager an.", parent=self)
            return
        assigned = [place for place in self.store.locations(row["variant_id"]) if place["role"] == "Hauptlager"]
        preferred = assigned[0]["id"] if len(assigned) == 1 else None
        selected = next((name for name, place_id in choices.items() if place_id == preferred),
                        next(iter(choices)) if len(choices) == 1 else "")

        def save():
            if place.get() not in choices:
                raise ValueError("Bitte einen Platz im Hauptlager auswählen.")
            self.store.receive(row["id"], choices[place.get()], amount.get())
            self.order_filter = self.order_filter or int(amount.get()) == remaining
            self.render()
            self.notice.set("Wareneingang gebucht.")
        remaining = row["quantity"] - row["received"]
        window, form = self.dialog("Wareneingang buchen",
            f'{row["name"]} · {row["label"]}  |  {remaining} offen',
            "Wareneingang buchen", save)
        place, selector = self.field(form, "Zielplatz im Hauptlager", selected, options=list(choices), row=0)
        selector.configure(state="readonly")
        amount, focus = self.field(form, "Jetzt geliefert", row=1)
        self.open_dialog(window, focus if selected else selector)

    def cancel_order(self, row):
        remaining = row["quantity"] - row["received"]
        confirm = messagebox.askyesno("Offene Menge stornieren",
            f'{remaining} offene Einheiten der Position Nr. {row["id"]} stornieren? Bereits gelieferte Mengen bleiben gebucht.',
            parent=self)
        if confirm:
            try:
                self.store.cancel_order(row["id"])
            except (ValueError, sqlite3.Error) as error:
                messagebox.showerror("Bestellung", str(error), parent=self)
                return
            self.order_filter = True
            self.render()
            self.notice.set("Offene Bestellmenge storniert.")


    def placeholder(self):
        self.heading(self.current, "Geplantes Modul")
        panel = self.card(self.content)
        panel.pack(fill="x")
        self.text(panel, MODULES[self.current], 16, "bold", theme.paper, wraplength=650).pack(anchor="w", padx=16, pady=18)

    def dialog(self, title, description, save_name, callback):
        window = tk.Toplevel(self)
        window.withdraw()
        window.title(title)
        window.transient(self)
        window.resizable(False, False)
        window.configure(bg=theme.background)
        form = tk.Frame(window, bg=theme.background, padx=23, pady=17)
        form.pack(fill="both", expand=True)
        self.text(form, title, 22, "bold").pack(anchor="w")
        self.text(form, description, 10, fg=theme.muted, wraplength=470).pack(anchor="w", pady=(3, 12))
        fields = tk.Frame(form, bg=theme.background)
        fields.pack(fill="x")
        error = tk.StringVar()
        tk.Label(form, textvariable=error, bg=theme.background, fg=theme.error, justify="left",
                 wraplength=470, font=("Segoe UI", 10)).pack(anchor="w", pady=(5, 1))
        actions = tk.Frame(form, bg=theme.background)
        actions.pack(fill="x", pady=(4, 0))

        def save():
            try:
                callback()
            except (ValueError, sqlite3.Error, OSError) as problem:
                error.set(str(problem))
                return
            window.destroy()

        self.button(actions, save_name, save, theme.accent, theme.on_accent).pack(side="right")
        self.button(actions, "Abbrechen", window.destroy).pack(side="right", padx=7)
        window.bind("<Escape>", lambda _: window.destroy())
        window.bind("<Return>", lambda _: save())
        return window, fields

    def field(self, form, label, value="", options=None, column=0, row=None, span=2):
        if row is None:
            row = len(form.grid_slaves()) // 2
        form.grid_columnconfigure(0, weight=1, uniform="fields")
        form.grid_columnconfigure(1, weight=1, uniform="fields")
        self.text(form, label, 10, "bold").grid(row=row*2, column=column, columnspan=span,
                                                 sticky="w", pady=(4, 1), padx=(0, 7 if span == 1 and column == 0 else 0))
        variable = tk.StringVar(value=value)
        if options is None:
            entry = tk.Entry(form, textvariable=variable, width=23, font=("Segoe UI", 11),
                             relief="flat", highlightthickness=1, highlightbackground=theme.line, highlightcolor=theme.accent)
        else:
            entry = ttk.Combobox(form, textvariable=variable, values=options)
        entry.grid(row=row*2+1, column=column, columnspan=span, sticky="ew", ipady=3, pady=(0, 5),
                   padx=(0, 7 if span == 1 and column == 0 else 0))
        return variable, entry

    def open_dialog(self, window, focus):
        window.update_idletasks()
        width = max(490, window.winfo_reqwidth())
        height = window.winfo_reqheight()
        x = max(0, self.winfo_rootx() + (self.winfo_width() - width)//2)
        y = max(0, self.winfo_rooty() + (self.winfo_height() - height)//2)
        window.geometry(f"{width}x{height}+{x}+{y}")
        window.deiconify()
        window.grab_set()
        focus.focus_set()

    def edit_form(self, mode, item=None):
        editing = mode == "edit"
        adding_variant = mode == "variant"
        name = category = start = None
        item = dict(item) if item else {}
        title = "Variante bearbeiten" if editing else "Variante hinzufügen" if adding_variant else "Neuer Artikel"
        if adding_variant:
            description = f'{item["name"]} · {item["category"]}'
        elif editing:
            description = "Artikelname und Kategorie gelten für alle Varianten dieses Artikels."
        else:
            description = "Mehrere Größen oder Varianten kannst du durch Kommas trennen."
        def save():
            if editing:
                self.store.edit(item["id"], name.get(), category.get(), label.get(),
                                minimum.get(), target.get())
                self.selected_id = item["id"]
            else:
                ids = self.store.add(name.get() if name else "", category.get() if category else "",
                                     label.get(), shelf.get(), start.get(), minimum.get(), target.get(),
                                     product_id=item["product_id"] if adding_variant else None,
                                     place_id=choices.get(shelf.get()))
                self.selected_id = ids[0]
            self.stock_model = None
            self.stock_search.set("")
            self.stock_category.set("Alle Kategorien")
            self.show("Lager")
            self.notice.set("Variante gespeichert." if editing or adding_variant else "Artikel gespeichert.")

        window, form = self.dialog(title, description, "Speichern", save)
        row = 0
        focus = None
        if not adding_variant:
            name, focus = self.field(form, "Artikelname", item.get("name", ""), row=row)
            categories = sorted({row["category"] for row in self.store.products()}, key=str.casefold)
            category, _ = self.field(form, "Kategorie auswählen oder eingeben", item.get("category", ""), options=categories, row=1)
            row = 2
        label, variant_entry = self.field(form, "Variante / Größe" if editing else "Varianten / Größen", item.get("label", "") if editing else "", row=row)
        if not editing:
            locations = self.store.locations(item["id"]) if adding_variant else []
            choices = self.place_choices(self.store.places())
            preferred = locations[0]["id"] if locations else None
            chosen = next((name for name, place_id in choices.items() if place_id == preferred), "")
            shelf, _ = self.field(form, "Lagerplatz auswählen oder Namen eingeben",
                                  chosen, options=list(choices), row=row+1)
        minimum, _ = self.field(form, "Nachbestellen ab", str(item.get("threshold", 4)), row=row+2, column=0, span=1)
        target, _ = self.field(form, "Auffüllziel", str(item.get("target", 12)), row=row+2, column=1, span=1)
        self.text(form, "Für den Bestellvorschlag zählen Lagerbestand und offene Bestellmenge zusammen.",
                  size=10, fg=theme.muted, wraplength=420).grid(
                      row=(row+3)*2, columnspan=2, sticky="w", pady=(1, 4))
        if not editing:
            start, _ = self.field(form, "Anfangsbestand je Variante", "0", row=row+4)
        self.open_dialog(window, focus or variant_entry)

    @staticmethod
    def place_display(place):
        return place_title(place["name"], place["hall"])

    def place_choices(self, places, quantities=None):
        titles = [self.place_display(place) for place in places]
        choices = {}
        counts = Counter(titles)
        for title, place in zip(titles, places):
            if counts[title] > 1:
                title += f' ({place["code"]})'
            if quantities is not None:
                title += f'  |  {quantities.get(place["id"], 0)} vorhanden'
            choices[title] = place["id"]
        return choices

    def booking(self, item, kind, *, fixed_place=None):
        assigned = {p["id"]: p["quantity"] for p in self.store.locations(item["id"])}
        choices = self.place_choices(self.store.places(), assigned)
        if kind == "Entnahme":
            choices = {name: place_id for name, place_id in choices.items() if assigned.get(place_id, 0) > 0}
        if fixed_place is not None:
            choices = {name: key for name, key in choices.items() if key == fixed_place}
        if not choices:
            messagebox.showinfo(kind, "An keinem Lagerplatz ist Bestand verfügbar.", parent=self)
            return
        chosen = next((name for name, place_id in choices.items() if place_id == self.selected_place),
                      next(iter(choices)) if len(choices) == 1 else "")
        def save():
            if place.get() not in choices:
                raise ValueError("Bitte einen Lagerplatz auswählen.")
            target = choices[place.get()]
            balance = self.store.book(item["id"], kind, amount.get(), note.get(), target)
            self.selected_id = item["id"]
            if self.current == "Lager":
                self.stock_selected_place = target
            self.render()
            self.notice.set(f"{kind} gebucht · Gesamtbestand {balance}")
        window, form = self.dialog(kind, f'{item["name"]} · {item["label"]}  |  Gesamtbestand {item["quantity"]}', "Buchen", save)
        place, choice = self.field(form, "Lagerplatz", chosen, options=list(choices), row=0)
        choice.configure(state="readonly")
        correction = kind == "Inventurkorrektur"
        amount, entry = self.field(form, "Gezählter Bestand am Platz" if correction else "Menge",
                                   str(assigned.get(choices.get(chosen), 0)) if correction and chosen else "" if correction else "1", row=1)
        if correction:
            choice.bind("<<ComboboxSelected>>", lambda _: amount.set(str(assigned.get(choices[place.get()], 0))))
        note, _ = self.field(form, "Grund für die Korrektur" if correction else "Notiz (optional)", row=2)
        self.open_dialog(window, entry if chosen else choice)
        entry.selection_range(0, "end")

    def transfer_form(self, item, destination_id=None, suggested=None):
        stock = {p["id"]: p["quantity"] for p in self.store.locations(item["id"]) if p["quantity"] and p["id"] != destination_id
                 and (destination_id is None or p["role"] == "Hauptlager")}
        places = self.store.places()
        sources = self.place_choices([p for p in places if p["id"] in stock], stock)
        targets = self.place_choices(places)
        if not sources or len(targets) < 2:
            messagebox.showinfo("Umbuchen", "Es braucht einen verfügbaren Quellbestand und einen zweiten Lagerplatz.", parent=self)
            return
        def save():
            if source.get() not in sources or target.get() not in targets:
                raise ValueError("Bitte Quelle und Ziel auswählen.")
            self.store.transfer(item["id"], sources[source.get()], targets[target.get()], amount.get(), note.get())
            self.render()
            self.notice.set("Umbuchung gespeichert.")
        window, form = self.dialog("Umbuchen", f'{item["name"]} · {item["label"]}', "Umbuchen", save)
        source_name = next(iter(sources)) if len(sources) == 1 else ""
        dest_name = next((name for name, place_id in targets.items() if place_id == destination_id), "")
        source, source_field = self.field(form, "Quelle", source_name, options=list(sources), row=0)
        target, target_field = self.field(form, "Ziel", dest_name, options=list(targets), row=1)
        source_field.configure(state="readonly")
        target_field.configure(state="readonly")
        amount, entry = self.field(form, "Menge", str(min(suggested, stock[sources[source_name]]))
                                   if suggested and source_name else "", row=2)
        if suggested:
            source_field.bind("<<ComboboxSelected>>", lambda _: amount.set(str(min(suggested, stock[sources[source.get()]]))))
        note, _ = self.field(form, "Notiz (optional)", row=3)
        self.open_dialog(window, source_field if not source_name else target_field if not dest_name else entry)

    def limits_form(self, item):
        choices = self.place_choices([p for p in self.store.places() if p["role"] == "Ausgabeplatz"])
        current = {p["id"]: p for p in self.store.locations(item["id"])}
        def save():
            if place.get() not in choices:
                raise ValueError("Bitte einen Ausgabeplatz wählen.")
            self.store.local_limits(item["id"], choices[place.get()], threshold.get(), target.get())
            self.render()
            self.notice.set("Vorrat am Ausgabeplatz gespeichert.")
        window, form = self.dialog("Vorrat am Ausgabeplatz",
                                   "Für den Vorschlag zählt der Bestand an diesem Platz. Leere Felder schalten den Vorschlag aus.",
                                   "Speichern", save)
        place, selector = self.field(form, "Ausgabeplatz", next(iter(choices)) if len(choices) == 1 else "",
                                     options=list(choices), row=0)
        selector.configure(state="readonly")
        threshold, first = self.field(form, "Auffüllen ab", row=1, column=0, span=1)
        target, _ = self.field(form, "Auffüllziel", row=1, column=1, span=1)
        def load(_=None):
            location = current.get(choices.get(place.get()))
            threshold.set("" if location is None or location["threshold"] is None else location["threshold"])
            target.set("" if location is None or location["target"] is None else location["target"])
        selector.bind("<<ComboboxSelected>>", load)
        load()
        self.open_dialog(window, first if place.get() else selector)

    def archive(self, item):
        archived = not item["archived"]
        if archived and not messagebox.askyesno("Variante archivieren",
                f'{item["name"]} · {item["label"]} archivieren? Der Buchungsverlauf bleibt erhalten.', parent=self):
            return
        try:
            self.store.archive(item["id"], archived)
        except (ValueError, sqlite3.Error) as error:
            messagebox.showerror("Archiv", str(error), parent=self)
            return
        self.render()
        self.notice.set("Variante archiviert." if archived else "Variante reaktiviert.")

    def print_dialog(self):
        active = [row for row in self.store.variants() if not row["archived"]]
        self.labels(active, self.store.places())

    def labels(self, items, places=()):
        if not items and not places:
            messagebox.showinfo("QR-Etiketten", "Es sind keine Artikel für den Export vorhanden.", parent=self)
            return
        path = filedialog.asksaveasfilename(parent=self, title="QR-Etiketten speichern",
                    initialfile="MagMate-QR-Etiketten.pdf", defaultextension=".pdf", filetypes=[("PDF", "*.pdf")])
        if path:
            try:
                export_labels(Path(path), items, places)
                self.notice.set("QR-Etiketten als PDF gespeichert.")
            except (OSError, ValueError) as problem:
                messagebox.showerror("PDF konnte nicht gespeichert werden", str(problem), parent=self)

    def backup(self):
        name = f"MagMate-Sicherung-{datetime.now():%Y-%m-%d_%H%M}.sqlite3"
        path = filedialog.asksaveasfilename(parent=self, title="Datenbank sichern", initialfile=name,
                                           defaultextension=".sqlite3", filetypes=[("SQLite-Datenbank", "*.sqlite3")])
        if path:
            try:
                self.store.backup(path)
                self.notice.set("Datenbank gesichert.")
            except (sqlite3.Error, ValueError, OSError) as problem:
                messagebox.showerror("Sicherung fehlgeschlagen", str(problem), parent=self)


def main():
    try:
        store = Store(DATA / "windows.sqlite3", RESOURCES / "demo.json")
    except (sqlite3.Error, OSError) as problem:
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror("MagMate konnte nicht gestartet werden", str(problem), parent=root)
        root.destroy()
        return 1
    MagMate(store).mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
