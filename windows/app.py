"""Native Windows frontend for MagMate."""
from datetime import datetime
from pathlib import Path
import os
import sqlite3
import sys
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from labels import export_labels
from storage import Store

RESOURCES = Path(__file__).resolve().parent
DATA = Path(os.environ.get("MAGMATE_DATA_DIR", Path(os.environ.get("LOCALAPPDATA", Path.home())) / "MagMate"))
DARK, ACTIVE, MINT = "#102b33", "#21474d", "#a9efd6"
BG, WHITE, INK, MUTED, GREEN, LINE = "#edf4f1", "#ffffff", "#172e32", "#4a6467", "#135f50", "#d2e2dc"
AMBER, GOLD = "#ffedcf", "#774515"
MODULES = {
    "Kalender": "Termine und Übergaben im Team planen.",
    "Kontakte": "Lieferanten und Ansprechpersonen griffbereit halten.",
    "Rundgänge": "Regelmäßige Kontrollen mit Checklisten dokumentieren.",
    "Arbeitsplanung": "Aufgaben terminieren und Wiederholungen organisieren.",
    "Arbeitsplatzprofile": "Ausgabe und Tragepflicht pro Arbeitsplatz hinterlegen.",
    "Wäscherei": "Abgabe und Rücklauf von Arbeitskleidung verfolgen.",
    "Abfallmanagement": "Sammelstellen und Abholungen organisieren.",
    "Statistik": "Verbrauch und Bestandsbewegungen auswerten.",
}


def low(item):
    return item["quantity"] <= item["threshold"]


def need(item):
    return item["target"] - item["quantity"]


def stamp(value):
    return datetime.fromisoformat(value).astimezone().strftime("%d.%m.%Y · %H:%M")


class MagMate(tk.Tk):
    def __init__(self, store):
        super().__init__()
        self.store = store
        self.title("MagMate · Magazinverwaltung")
        self.iconbitmap(default=str(RESOURCES / "magmate.ico"))
        self.geometry("1210x780")
        self.minsize(900, 650)
        self.configure(background=BG)
        self.current = ""
        self.notice = tk.StringVar(value="")
        self.stock_search = tk.StringVar()
        self.stock_category = tk.StringVar(value="Alle Kategorien")
        self.stock_archive = tk.BooleanVar()
        self.selected_id = None
        self.style = ttk.Style(self)
        self.style.theme_use("clam")
        self.style.configure("TCombobox", padding=5, font=("Segoe UI", 10))
        self.style.configure("TCheckbutton", background=BG, foreground=INK, font=("Segoe UI", 10))
        self.style.configure("Treeview", background=WHITE, fieldbackground=WHITE,
                             foreground=INK, borderwidth=0, rowheight=36, font=("Segoe UI", 10))
        self.style.configure("Treeview.Heading", background="#e7f0ed", foreground=INK,
                             padding=(7, 9), font=("Segoe UI Semibold", 10), relief="flat")
        self.style.map("Treeview", background=[("selected", "#cef0e4")], foreground=[("selected", INK)])
        self.style.map("Treeview.Heading", background=[("active", "#dfede7")])

        self.rail = tk.Frame(self, bg=DARK, width=212)
        self.rail.pack(side="left", fill="y")
        self.rail.pack_propagate(False)
        self.logo = tk.PhotoImage(file=RESOURCES / "logo.png").subsample(5, 5)
        identity = tk.Frame(self.rail, bg=DARK)
        identity.pack(fill="x", padx=18, pady=(20, 17))
        tk.Label(identity, image=self.logo, bg=DARK).pack(side="left")
        self.text(identity, "MagMate", 18, "bold", DARK, WHITE).pack(side="left", padx=7)
        nav = tk.Frame(self.rail, bg=DARK)
        nav.pack(fill="both", expand=True, padx=11)
        self.nav = {}
        for key in ("Übersicht", "Lager", "Nachschub", "Buchungsverlauf"):
            self.nav[key] = self.nav_button(nav, key)
        self.text(nav, "IN PLANUNG", 9, "bold", DARK, "#9bc2bc").pack(anchor="w", padx=11, pady=(17, 3))
        for key in MODULES:
            self.nav[key] = self.nav_button(nav, key, compact=True)
        self.button(self.rail, "Datenbank sichern", self.backup, bg=ACTIVE, fg=WHITE).pack(fill="x", padx=16, pady=(4, 8))
        self.text(self.rail, "●  Lokal  ·  Windows 1.0", 9, "normal", DARK, "#a8c7c3").pack(anchor="w", padx=18, pady=(0, 12))

        workspace = tk.Frame(self, bg=BG)
        workspace.pack(fill="both", expand=True)
        top = tk.Frame(workspace, bg=WHITE)
        top.pack(fill="x")
        self.text(top, "Magazinverwaltung", 11, "bold", WHITE, MUTED).pack(side="left", padx=23, pady=11)
        tk.Label(top, textvariable=self.notice, bg=WHITE, fg=GREEN,
                 font=("Segoe UI", 10)).pack(side="right", padx=23)
        self.content = tk.Frame(workspace, bg=BG)
        self.content.pack(fill="both", expand=True, padx=22, pady=17)
        self.bind("<Control-f>", self.focus_search)
        self.bind("<Control-n>", lambda _: self.edit_form("new"))
        self.show("Übersicht")

    @staticmethod
    def text(parent, value, size=11, weight="normal", bg=BG, fg=INK, **options):
        return tk.Label(parent, text=value, font=("Segoe UI", size, weight),
                        bg=bg, fg=fg, anchor="w", justify="left", **options)

    @staticmethod
    def button(parent, title, command, bg=WHITE, fg=INK):
        return tk.Button(parent, text=title, command=command, bg=bg, fg=fg,
                         activebackground=MINT, activeforeground=DARK, font=("Segoe UI Semibold", 10),
                         relief="flat", bd=0, cursor="hand2", padx=12, pady=7,
                         highlightthickness=1, highlightcolor=GREEN, highlightbackground=bg, takefocus=True)

    def nav_button(self, parent, key, compact=False):
        control = self.button(parent, key, lambda: self.show(key), DARK, "#d0e4e2")
        control.configure(anchor="w", pady=3 if compact else 6)
        control.pack(fill="x", pady=1)
        return control

    def card(self, parent, bg=WHITE):
        return tk.Frame(parent, bg=bg, highlightthickness=1, highlightbackground=LINE if bg == WHITE else bg)

    def show(self, page):
        self.current = page
        self.notice.set("")
        self.render()

    def render(self):
        for key, button in self.nav.items():
            button.configure(bg=ACTIVE if key == self.current else DARK, fg=MINT if key == self.current else "#d0e4e2")
        for child in self.content.winfo_children():
            child.destroy()
        if self.current == "Übersicht":
            self.home()
        elif self.current in ("Lager", "Nachschub"):
            self.inventory()
        elif self.current == "Buchungsverlauf":
            self.history()
        else:
            self.placeholder()

    def heading(self, title, subtitle, actions=()):
        area = tk.Frame(self.content, bg=BG)
        area.pack(fill="x", pady=(0, 15))
        copy = tk.Frame(area, bg=BG)
        copy.pack(side="left")
        self.text(copy, title, 26, "bold").pack(anchor="w")
        self.text(copy, subtitle, 10, fg=MUTED).pack(anchor="w", pady=(2, 0))
        for name, command, primary in reversed(actions):
            self.button(area, name, command, GREEN if primary else WHITE, WHITE if primary else INK).pack(side="right", padx=(7, 0))

    def home(self):
        active = [row for row in self.store.variants() if not row["archived"]]
        reorder = [row for row in active if low(row)]
        self.heading("Übersicht", datetime.now().strftime("%d.%m.%Y"))
        hero = self.card(self.content, DARK)
        hero.pack(fill="x", pady=(0, 12))
        self.text(hero, "Dein Magazin im Blick", 27, "bold", DARK, WHITE).pack(anchor="w", padx=20, pady=(14, 2))
        self.text(hero, "Bestände buchen und Nachschub im Blick behalten.", 11, bg=DARK, fg="#cde5df").pack(anchor="w", padx=20)
        actions = tk.Frame(hero, bg=DARK)
        actions.pack(anchor="w", padx=20, pady=(11, 15))
        self.button(actions, "Lager öffnen", lambda: self.show("Lager"), MINT, DARK).pack(side="left", padx=(0, 8))
        self.button(actions, "Neuer Artikel", lambda: self.edit_form("new"), ACTIVE, WHITE).pack(side="left")

        stats = tk.Frame(self.content, bg=BG)
        stats.pack(fill="x", pady=(0, 12))
        for column, (count, label, page) in enumerate([
            (len(active), "Aktive Varianten", "Lager"),
            (len(reorder), "Nachschub nötig", "Nachschub"),
            (len({row['shelf'] for row in active}), "Belegte Regalfächer", "Lager"),
        ]):
            stats.grid_columnconfigure(column, weight=1, uniform="metric")
            metric = self.card(stats)
            metric.grid(row=0, column=column, sticky="nsew", padx=(0, 8 if column < 2 else 0))
            self.text(metric, str(count), 23, "bold", WHITE, GREEN).pack(anchor="w", padx=13, pady=(5, 0))
            self.button(metric, label, lambda name=page: self.show(name), WHITE, INK).pack(anchor="w", padx=3, pady=(0, 4))
        panel = self.card(self.content)
        panel.pack(fill="both", expand=True)
        title = tk.Frame(panel, bg=WHITE)
        title.pack(fill="x", padx=12, pady=(7, 4))
        self.text(title, "Nachschubbedarf", 15, "bold", WHITE).pack(side="left")
        self.button(title, "Zur Nachschubliste", lambda: self.show("Nachschub")).pack(side="right")
        if reorder:
            self.make_table(panel, [("item","Artikel / Variante",270),("shelf","Regalfach",125),("qty","Auf Lager",90),
                                    ("proposal","Nachfüllen",100)], [
                (str(row["id"]), (f'{row["name"]} · {row["label"]}', row["shelf"], row["quantity"], need(row)), "low")
                for row in reorder], on_open=self.open_stock).pack(fill="both", expand=True, padx=10, pady=(0, 10))
        else:
            self.text(panel, "Alle Varianten liegen über ihrem Meldebestand.", bg=WHITE, fg=MUTED).pack(anchor="w", padx=16, pady=8)

    def make_table(self, parent, columns, records, on_open=None):
        frame = tk.Frame(parent, bg=WHITE)
        tree = ttk.Treeview(frame, columns=[col[0] for col in columns], show="headings", selectmode="browse")
        tree.pack(side="left", fill="both", expand=True)
        vertical = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        vertical.pack(side="right", fill="y")
        tree.configure(yscrollcommand=vertical.set)
        tree.tag_configure("low", foreground=GOLD)
        tree.tag_configure("even", background="#f6faf8")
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

    def open_stock(self, row_id):
        self.stock_search.set("")
        self.stock_category.set("Alle Kategorien")
        self.stock_archive.set(False)
        self.selected_id = row_id
        self.show("Lager")

    def inventory(self):
        is_reorder = self.current == "Nachschub"
        if is_reorder:
            self.heading("Nachschub", "Varianten am oder unter dem Meldebestand.",
                         [("QR-Etiketten", self.print_dialog, False)])
        else:
            self.heading("Lager", "Artikel, Varianten und Bestände verwalten.",
                         [("QR-Etiketten", self.print_dialog, False), ("Neuer Artikel", lambda: self.edit_form("new"), True)])
        bar = tk.Frame(self.content, bg=BG)
        bar.pack(fill="x", pady=(0, 10))
        self.text(bar, "Suchen").pack(side="left", padx=(0, 6))
        self.search_box = tk.Entry(bar, textvariable=self.stock_search, font=("Segoe UI", 11), relief="flat",
                                   highlightthickness=1, highlightbackground=LINE, highlightcolor=GREEN)
        self.search_box.pack(side="left", fill="x", expand=True, ipady=5)
        options = ["Alle Kategorien"] + sorted({row["category"] for row in self.store.products()}, key=str.casefold)
        self.categories = ttk.Combobox(bar, state="readonly", textvariable=self.stock_category, values=options, width=20)
        if self.stock_category.get() not in options:
            self.stock_category.set(options[0])
        self.categories.pack(side="left", padx=8)
        if not is_reorder:
            ttk.Checkbutton(bar, text="Archiv anzeigen", variable=self.stock_archive, command=self.update_stock_table).pack(side="left")
        self.search_box.bind("<KeyRelease>", lambda _: self.update_stock_table())
        self.categories.bind("<<ComboboxSelected>>", lambda _: self.update_stock_table())
        content = tk.Frame(self.content, bg=BG)
        content.pack(fill="both", expand=True)
        shell = self.card(content)
        content.grid_columnconfigure(0, weight=1)
        content.grid_rowconfigure(0, weight=1)
        shell.grid(row=0, column=0, sticky="nsew")
        columns = [("article","Artikel / Variante",115),("shelf","Fach",85),("qty","Auf Lager",68)]
        columns.append(("action","Nachfüllen" if is_reorder else "Status",83))
        table = self.make_table(shell, columns, (), on_open=self.show_stock)
        table.pack(fill="both", expand=True, padx=1, pady=1)
        self.stock_tree = table.tree
        self.stock_tree.bind("<<TreeviewSelect>>", self.stock_selection)
        detail_panel = self.card(content)
        detail_panel.grid(row=0, column=1, sticky="ns", padx=(10, 0))
        detail_panel.configure(width=246)
        detail_panel.pack_propagate(False)
        self.detail_canvas = tk.Canvas(detail_panel, bg=WHITE, bd=0, highlightthickness=0)
        detail_scroll = ttk.Scrollbar(detail_panel, orient="vertical", command=self.detail_canvas.yview)
        detail_scroll.pack(side="right", fill="y")
        self.detail_canvas.pack(side="left", fill="both", expand=True)
        self.detail_canvas.configure(yscrollcommand=detail_scroll.set)
        self.detail = tk.Frame(self.detail_canvas, bg=WHITE)
        detail_window = self.detail_canvas.create_window(0, 0, anchor="nw", window=self.detail)
        self.detail_canvas.bind("<Configure>", lambda event: self.detail_canvas.itemconfigure(detail_window, width=event.width))
        self.detail.bind("<Configure>", lambda _: self.detail_canvas.configure(scrollregion=self.detail_canvas.bbox("all")))
        self.detail_canvas.bind("<MouseWheel>", self.scroll_detail)
        self.stock_count = tk.StringVar()
        tk.Label(self.content, textvariable=self.stock_count, bg=BG, fg=MUTED, font=("Segoe UI", 9)).pack(anchor="w", pady=(5, 0))
        self.update_stock_table()

    def update_stock_table(self):
        text = self.stock_search.get().strip().casefold()
        category = self.stock_category.get()
        reorder = self.current == "Nachschub"
        records = []
        for row in self.store.variants():
            if reorder and (row["archived"] or not low(row)):
                continue
            if not reorder and row["archived"] and not self.stock_archive.get():
                continue
            if category != "Alle Kategorien" and category != row["category"]:
                continue
            if text not in " ".join(row[key] for key in ("name", "label", "shelf", "code", "category")).casefold():
                continue
            status = "Archiviert" if row["archived"] else "Nachschub nötig" if low(row) else "In Ordnung"
            values = (f'{row["name"]} · {row["label"]}', row["shelf"], row["quantity"], need(row) if reorder else status)
            records.append((str(row["id"]), values, "low" if low(row) and not row["archived"] else ""))
        self.fill_table(self.stock_tree, records)
        ids = self.stock_tree.get_children()
        candidate = str(self.selected_id)
        selected = candidate if candidate in ids else (ids[0] if ids else "")
        if selected:
            self.stock_tree.selection_set(selected)
            self.stock_tree.see(selected)
        self.stock_count.set(f"{len(records)} Varianten" if records else "Keine passenden Varianten.")
        self.stock_selection()

    def stock_selection(self, _=None):
        selection = self.stock_tree.selection()
        row = self.store.one(int(selection[0])) if selection else None
        self.selected_id = row["id"] if row else None
        for child in self.detail.winfo_children():
            child.destroy()
        if row is None:
            self.text(self.detail, "Keine Variante ausgewählt", bg=WHITE, fg=MUTED).pack(anchor="w", padx=11, pady=12)
            return
        header = self.text(self.detail, row["name"], 16, "bold", WHITE, wraplength=199)
        header.pack(fill="x", padx=12, pady=(12, 2))
        self.text(self.detail, f'{row["label"]}  ·  {row["category"]}', 10, bg=WHITE, fg=MUTED, wraplength=199).pack(fill="x", padx=12)
        for title, key in (("Auf Lager", "quantity"), ("Meldebestand", "threshold"), ("Auffüllziel", "target")):
            line = tk.Frame(self.detail, bg=WHITE)
            line.pack(fill="x", padx=12, pady=(4, 0))
            self.text(line, title, 10, bg=WHITE, fg=MUTED).pack(side="left")
            self.text(line, str(row[key]), 12, "bold", WHITE, GREEN).pack(side="right")
        status = "Archiviert" if row["archived"] else f"{need(row)} nachfüllen" if low(row) else "Bestand in Ordnung"
        self.text(self.detail, status, 10, "bold", AMBER if low(row) else "#e3f3eb", GOLD if low(row) else GREEN,
                  padx=7, pady=4).pack(fill="x", padx=12, pady=7)
        self.text(self.detail, f'{row["shelf"]} · {row["code"]}', 9, bg=WHITE, fg=MUTED).pack(fill="x", padx=12, pady=(0, 5))
        def action(label, command, primary=False):
            self.button(self.detail, label, command, GREEN if primary else "#eff5f2",
                        WHITE if primary else INK).pack(fill="x", padx=12, pady=(0, 3))
        if not row["archived"]:
            pair = tk.Frame(self.detail, bg=WHITE)
            pair.pack(fill="x", padx=12, pady=(0, 3))
            for i, kind in enumerate(("Entnahme", "Zugang")):
                pair.grid_columnconfigure(i, weight=1)
                self.button(pair, kind, lambda k=kind: self.booking(row, k), GREEN if i == 0 else "#eff5f2",
                            WHITE if i == 0 else INK).grid(row=0, column=i, sticky="ew", padx=(0, 4 if i == 0 else 0))
            action("Inventurkorrektur", lambda: self.booking(row, "Inventurkorrektur"))
        action("Bearbeiten", lambda: self.edit_form("edit", row))
        if not row["archived"]:
            action("Variante hinzufügen", lambda: self.edit_form("variant", row))
        action("Etiketten als PDF", lambda: self.labels([row]))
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
        self.heading("Buchungsverlauf", "Anfangsbestände, Entnahmen, Zugänge und Inventurkorrekturen.")
        search = tk.StringVar()
        entry = tk.Entry(self.content, textvariable=search, font=("Segoe UI", 11), relief="flat",
                         highlightthickness=1, highlightbackground=LINE, highlightcolor=GREEN)
        self.text(self.content, "Nach Artikel, Code oder Buchungsart suchen", 10, fg=MUTED).pack(anchor="w", pady=(0, 4))
        entry.pack(fill="x", ipady=5, pady=(0, 8))
        table = self.make_table(self.content, [("date","Zeitpunkt",135),("item","Artikel / Variante",185),
            ("type","Buchung",105),("amount","Menge",60),("balance","Bestand",60),("note","Notiz",135)], ())
        table.pack(fill="both", expand=True)
        entries = self.store.movements()
        def refill(_=None):
            text = search.get().strip().casefold()
            self.fill_table(table.tree, [
                (str(row["id"]), (stamp(row["at"]), f'{row["name"]} · {row["label"]}', row["kind"],
                                  f'{row["amount"]:+}', row["balance"], row["note"]), "")
                for row in entries if text in " ".join(row[key] for key in ("name", "label", "code", "kind", "note")).casefold()])
        entry.bind("<KeyRelease>", refill)
        refill()

    def placeholder(self):
        self.heading(self.current, "Geplantes Modul")
        panel = self.card(self.content)
        panel.pack(fill="x")
        self.text(panel, MODULES[self.current], 16, "bold", WHITE, wraplength=650).pack(anchor="w", padx=16, pady=18)

    def dialog(self, title, description, save_name, callback):
        window = tk.Toplevel(self)
        window.withdraw()
        window.title(title)
        window.transient(self)
        window.resizable(False, False)
        window.configure(bg=BG)
        form = tk.Frame(window, bg=BG, padx=23, pady=17)
        form.pack(fill="both", expand=True)
        self.text(form, title, 22, "bold").pack(anchor="w")
        self.text(form, description, 10, fg=MUTED, wraplength=470).pack(anchor="w", pady=(3, 12))
        fields = tk.Frame(form, bg=BG)
        fields.pack(fill="x")
        error = tk.StringVar()
        tk.Label(form, textvariable=error, bg=BG, fg="#a13036", justify="left",
                 wraplength=470, font=("Segoe UI", 10)).pack(anchor="w", pady=(5, 1))
        actions = tk.Frame(form, bg=BG)
        actions.pack(fill="x", pady=(4, 0))

        def save():
            try:
                callback()
            except (ValueError, sqlite3.Error, OSError) as problem:
                error.set(str(problem))
                return
            window.destroy()

        self.button(actions, save_name, save, GREEN, WHITE).pack(side="right")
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
                             relief="flat", highlightthickness=1, highlightbackground=LINE, highlightcolor=GREEN)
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
                                shelf.get(), minimum.get(), target.get())
                self.selected_id = item["id"]
            else:
                ids = self.store.add(name.get() if name else "", category.get() if category else "",
                                     label.get(), shelf.get(), start.get(), minimum.get(), target.get(),
                                     product_id=item["product_id"] if adding_variant else None)
                self.selected_id = ids[0]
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
        shelf, _ = self.field(form, "Regalfach, etwa B-04", item.get("shelf", ""), row=row+1)
        minimum, _ = self.field(form, "Meldebestand", str(item.get("threshold", 4)), row=row+2, column=0, span=1)
        target, _ = self.field(form, "Auffüllziel", str(item.get("target", 12)), row=row+2, column=1, span=1)
        if not editing:
            start, _ = self.field(form, "Anfangsbestand je Variante", "0", row=row+3)
        self.open_dialog(window, focus or variant_entry)

    def booking(self, item, kind):
        def save():
            balance = self.store.book(item["id"], kind, amount.get(), note.get())
            self.selected_id = item["id"]
            self.render()
            self.notice.set(f"{kind} gebucht · {balance} auf Lager")
        window, form = self.dialog(kind, f'{item["name"]} · {item["label"]}   |   Auf Lager: {item["quantity"]}', "Buchen", save)
        correction = kind == "Inventurkorrektur"
        amount, entry = self.field(form, "Gezählter Bestand" if correction else "Menge",
                                   str(item["quantity"]) if correction else "1", row=0)
        note, _ = self.field(form, "Grund für die Korrektur" if correction else "Notiz (optional)", row=1)
        self.open_dialog(window, entry)
        entry.selection_range(0, "end")

    def archive(self, item):
        archived = not item["archived"]
        if archived and not messagebox.askyesno("Variante archivieren",
                f'{item["name"]} · {item["label"]} archivieren? Der Buchungsverlauf bleibt erhalten.', parent=self):
            return
        try:
            self.store.archive(item["id"], archived)
        except sqlite3.Error as error:
            messagebox.showerror("Archiv", str(error), parent=self)
            return
        self.render()
        self.notice.set("Variante archiviert." if archived else "Variante reaktiviert.")

    def print_dialog(self):
        active = [row for row in self.store.variants() if not row["archived"]]
        if self.current == "Nachschub":
            active = [row for row in active if low(row)]
        self.labels(active)

    def labels(self, items):
        if not items:
            messagebox.showinfo("QR-Etiketten", "Es sind keine Artikel für den Export vorhanden.", parent=self)
            return
        path = filedialog.asksaveasfilename(parent=self, title="QR-Etiketten speichern",
                    initialfile="MagMate-QR-Etiketten.pdf", defaultextension=".pdf", filetypes=[("PDF", "*.pdf")])
        if path:
            try:
                export_labels(Path(path), items)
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
