"""Gather requests and group outstanding quantities into one picking round."""
from html import escape
import sqlite3
from appearance import theme
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


class PickList:
    def __init__(self, app):
        self.app = app
        self.store = app.store
        self.view = "Erfassen"
        self.capture_who = self.capture_cat = self.capture_model = self.capture_size = ""
        self.completed = tk.BooleanVar(value=False)
        self.selected_request = None
        self.selected_plan_variant = None

    def render(self):
        app = self.app
        app.heading("Besorgungsliste", "Anfragen erfassen, Holgang planen und ausgeben.",
                    [("Erstausstattung", self.starter_kit, True)])
        bar = tk.Frame(app.content, bg=app.content.cget("bg"))
        bar.pack(fill="x", pady=(0, 9))
        for name in ("Erfassen", "Holgang planen", "Holansicht"):
            app.button(bar, name, lambda label=name: self.switch(label),
                       theme.accent if name == self.view else theme.paper,
                       theme.on_accent if name == self.view else theme.ink).pack(side="left", padx=(0, 5))
        if self.view == "Holansicht":
            groups = self.store.pick_groups()
            app.button(bar, "Holliste als PDF", lambda: self.print_list(groups)).pack(side="right")
            self.pick_view(groups)
        elif self.view == "Holgang planen":
            self.plan_view()
        else:
            ttk.Checkbutton(bar, text="Erledigte anzeigen", variable=self.completed,
                            command=app.render).pack(side="right")
            area = tk.Frame(app.content, bg=app.content.cget("bg"))
            area.pack(fill="both", expand=True)
            capture = app.card(area)
            capture.pack(side="left", fill="y", padx=(0, 8))
            self.capture(capture)
            requests = tk.Frame(area, bg=area.cget("bg"))
            requests.pack(side="left", fill="both", expand=True)
            self.requests_view(requests, self.store.requests())

    def starter_kit(self):
        app = self.app
        profiles = {f'{row["name"]} · {row["area"] or "Ohne Bereich"} ({"Demo " if row["demo"] else ""}Nr. {row["id"]})': row
                    for row in self.store.workplaces()}
        if not profiles:
            messagebox.showinfo("Erstausstattung",
                                "Lege zuerst ein Arbeitsplatzprofil mit Ausrüstung an.", parent=app)
            return
        rows = {}

        def save():
            profile = profiles.get(workplace.get())
            if profile is None:
                raise ValueError("Bitte einen Arbeitsplatz wählen.")
            ids = self.store.add_starter_kit(profile["id"], who.get(), {
                product_id: (sizes.get(chosen.get()), quantity.get())
                for product_id, (sizes, chosen, quantity) in rows.items()
            })
            self.selected_request = ids[0]
            self.view = "Erfassen"
            app.render()
            app.notice.set(f"{len(ids)} Artikel zur Besorgungsliste hinzugefügt.")

        window, form = app.dialog("Erstausstattung",
                                  "Arbeitsplatz wählen, Größen ergänzen und alles zusammen übernehmen.",
                                  "Alles zur Besorgungsliste", save)
        who, focus = app.field(form, "Für wen?", row=0)
        workplace, selector = app.field(form, "Arbeitsplatz", options=list(profiles), row=1)
        selector.configure(state="readonly")
        status = tk.StringVar(value="Wähle den Arbeitsplatz für die Erstausstattung.")
        tk.Label(form, textvariable=status, bg=form.cget("bg"), fg=theme.muted, anchor="w").grid(
            row=4, columnspan=2, sticky="ew", pady=(3, 0))
        wrapper = tk.Frame(form, bg=theme.paper)
        wrapper.grid(row=5, columnspan=2, sticky="ew", pady=(6, 2))
        canvas = tk.Canvas(wrapper, bg=theme.paper, height=205, width=440, bd=0, highlightthickness=0)
        scroll = ttk.Scrollbar(wrapper, orient="vertical", command=canvas.yview)
        scroll.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        canvas.configure(yscrollcommand=scroll.set)
        listing = tk.Frame(canvas, bg=theme.paper, padx=6)
        target = canvas.create_window(0, 0, window=listing, anchor="nw")
        canvas.bind("<Configure>", lambda event: canvas.itemconfigure(target, width=event.width))
        listing.bind("<Configure>", lambda _: canvas.configure(scrollregion=canvas.bbox("all")))
        listing.grid_columnconfigure(0, weight=1)

        def wheel(event):
            canvas.yview_scroll(-int(event.delta / 120), "units")

        def populate(_):
            for child in listing.winfo_children():
                child.destroy()
            rows.clear()
            profile = profiles[workplace.get()]
            equipment = self.store.workplace_products(profile["id"])
            variants = self.store.variants()
            if profile["demo"]:
                status.set("Fiktives Beispiel · keine verbindliche PSA-Vorgabe")
            else:
                status.set(f'{len(equipment)} Artikel aus dem Arbeitsplatzprofil')
            if not equipment:
                app.text(listing, "Diesem Arbeitsplatz sind noch keine Artikel zugeordnet.", bg=theme.paper).grid(
                    row=0, columnspan=3, sticky="w", pady=8)
                return
            for index, item in enumerate(equipment, 1):
                if index == 1:
                    for column, title in enumerate(("Artikel", "Größe / Variante", "Menge")):
                        app.text(listing, title, 9, "bold", theme.paper).grid(row=0, column=column, sticky="w", padx=3)
                roles = " · ".join(label for label, key in (("Ausgabe", "issue"), ("Tragepflicht", "wear")) if item[key])
                sizes = {row["label"]: row["id"] for row in variants
                         if row["product_id"] == item["id"] and not row["archived"]}
                caption = item["name"] + "\n" + (roles if sizes else "Keine aktive Variante")
                label = app.text(listing, caption, 10, bg=theme.paper, wraplength=213)
                label.grid(row=index, column=0, sticky="ew", padx=3, pady=4)
                size = ttk.Combobox(listing, state="readonly" if sizes else "disabled", values=list(sizes), width=15)
                size.set(next(iter(sizes)) if len(sizes) == 1 else "")
                size.grid(row=index, column=1, padx=(2, 7), pady=4, sticky="ew")
                amount = ttk.Entry(listing, width=6)
                amount.insert(0, "1")
                amount.grid(row=index, column=2, padx=3, pady=4, sticky="ew")
                rows[item["id"]] = (sizes, size, amount)
                for control in (label, size, amount):
                    control.bind("<MouseWheel>", wheel)
            canvas.yview_moveto(0)

        selector.bind("<<ComboboxSelected>>", populate)
        canvas.bind("<MouseWheel>", wheel)
        if len(profiles) == 1:
            selector.current(0)
            populate(None)
        app.open_dialog(window, focus)

    def capture(self, parent):
        app = self.app
        form = tk.Frame(parent, bg=app.content.cget("bg"), padx=8, pady=8)
        form.pack(fill="both", expand=True)
        app.text(form, "Neue Anfrage", 13, "bold").grid(row=0, column=0, columnspan=2, sticky="w")
        variants = [row for row in self.store.variants() if not row["archived"]]
        categories = sorted({row["category"] for row in variants}, key=str.casefold)
        who, focus = app.field(form, "Für wen?", self.capture_who, row=1)
        catalog = {f'{row["name"]} · {row["label"]} ({row["code"]})': row for row in variants}
        lookup = tk.StringVar()
        app.text(form, "Artikel suchen", 10, "bold").grid(row=4, columnspan=2, sticky="w")
        search = ttk.Combobox(form, textvariable=lookup, values=tuple(catalog), width=20)
        search.grid(row=5, columnspan=2, sticky="ew", pady=(0, 4))

        cat, cat_box = app.field(form, "Kategorie", self.capture_cat, options=categories, row=3)
        model, model_box = app.field(form, "Artikelmodell", self.capture_model, options=[], row=4)
        size, size_box = app.field(form, "Größe / Variante", self.capture_size, options=[], row=5)
        qty, qty_box = app.field(form, "Menge", "1", row=6)
        note, note_box = app.field(form, "Notiz (optional)", row=7)
        for box in (cat_box, model_box, size_box):
            box.configure(state="readonly", width=20)
        for box in (focus, qty_box, note_box):
            box.configure(width=20)


        def matches():
            tokens = lookup.get().casefold().split()
            return [label for label, row in catalog.items()
                    if all(token in f'{label} {row["category"]}'.casefold() for token in tokens)]

        def choose_search(_=None):
            label = lookup.get()
            options = matches()
            item = catalog.get(label) or (catalog[options[0]] if len(options) == 1 else None)
            if item is None:
                error.set("Wähle einen Suchtreffer aus der Liste.")
                return "break"
            cat.set(item["category"])
            model.set(item["name"])
            size.set(item["label"])
            models()
            error.set("")
            qty_box.focus_set()
            qty_box.selection_range(0, "end")
            return "break"

        def filter_search(event):
            if event.keysym not in ("Up", "Down", "Return", "Tab", "Escape"):
                search.configure(values=matches())

        search.bind("<KeyRelease>", filter_search)
        search.bind("<Return>", choose_search)
        search.bind("<<ComboboxSelected>>", choose_search)

        def sizes(_=None):
            options = [row["label"] for row in variants if row["category"] == cat.get() and row["name"] == model.get()]
            size_box.configure(values=options)
            if size.get() not in options:
                size.set(options[0] if len(options) == 1 else "")
            if _ is not None:
                (qty_box if size.get() else size_box).focus_set()

        def models(_=None):
            options = sorted({row["name"] for row in variants if row["category"] == cat.get()}, key=str.casefold)
            model_box.configure(values=options)
            if model.get() not in options:
                model.set(options[0] if len(options) == 1 else "")
            sizes()
            if _ is not None:
                (size_box if model.get() else model_box).focus_set()

        def add():
            item = next((row for row in variants if (row["category"],row["name"],row["label"]) ==
                         (cat.get(),model.get(),size.get())), None)
            if item is None:
                error.set("Bitte Kategorie, Modell und Größe wählen.")
                return
            try:
                self.selected_request = self.store.add_request(item["id"],who.get(),qty.get(),note.get())
            except (ValueError,sqlite3.Error) as problem:
                error.set(str(problem))
                return
            self.capture_who,self.capture_cat,self.capture_model,self.capture_size = who.get(),cat.get(),model.get(),size.get()
            app.render()
            app.notice.set("Anfrage hinzugefügt.")

        error = tk.StringVar()
        tk.Label(form,textvariable=error,bg=form.cget("bg"),fg=theme.error,wraplength=185,
                 justify="left").grid(row=16,columnspan=2,sticky="w")
        app.button(form, "Hinzufügen", add, theme.accent, theme.on_accent).grid(row=17,columnspan=2,sticky="ew",pady=(3,0))
        cat_box.bind("<<ComboboxSelected>>", models)
        model_box.bind("<<ComboboxSelected>>", sizes)
        for control in (qty_box,note_box):
            control.bind("<Return>", lambda _: add())
        models()
        focus.focus_set()
        focus.selection_range(0,"end")

    def switch(self, view):
        self.view = view
        self.app.render()

    def requests_view(self, parent, rows):
        app = self.app
        requests = {str(row["id"]):row for row in sorted(rows, key=lambda item: (item["recipient"].casefold(), item["id"]))
                    if self.completed.get() or row["pending"] or row["ready"]}
        table = app.make_table(parent, [
            ("check","✓",28), ("name","Für wen?",69), ("item","Artikel / Größe",110), ("pending","Offen",46),
            ("ready","Bereit",48), ("issued","Ausg.",48)
        ], [(key, ("☐" if row["ready"] else "", row["recipient"], f'{row["name"]} · {row["label"]}', row["pending"], row["ready"], row["issued"]), "")
            for key, row in requests.items()])
        table.pack(fill="both", expand=True)

        checked = set()
        panel = app.card(parent)
        panel.pack(fill="x", pady=(8, 0))
        actions = tk.Frame(panel, bg=theme.paper)
        actions.pack(side="bottom", fill="x", padx=8, pady=(3, 7))
        caption = app.text(panel, "", bg=theme.paper, wraplength=360)
        caption.pack(fill="x", padx=10, pady=(7, 1))
        note = app.text(panel, "", size=9, bg=theme.paper, wraplength=360)
        note.pack(fill="x", padx=10, pady=(0, 3))

        def active(callback):
            selected = table.tree.selection()
            if selected:
                callback(requests[selected[0]])

        def confirm():
            if not checked:
                active(self.issue)
                return
            try:
                self.store.issue_requests({requests[key]["id"]: requests[key]["ready"] for key in sorted(checked)})
            except (ValueError, sqlite3.Error) as error:
                messagebox.showerror("Ausgabe", str(error), parent=app)
                app.render()
                return
            app.render()
            app.notice.set(f"{len(checked)} Positionen ausgegeben.")

        issue = app.button(actions, "Ausgabe bestätigen", confirm, theme.accent, theme.on_accent)
        issue.grid(row=0,column=1,sticky="ew",padx=(3,0))
        cancel = app.button(actions, "Offen streichen", lambda: active(self.cancel))
        cancel.grid(row=1,column=0,sticky="ew",pady=(4,0))
        restore = app.button(actions, "Zurück ins Lager", lambda: active(self.restore))
        restore.grid(row=1,column=1,sticky="ew",padx=(3,0),pady=(4,0))
        direct = app.button(actions, "Sofort ausgeben", lambda: active(self.issue_now))
        direct.grid(row=0,column=0,sticky="ew")
        actions.grid_columnconfigure((0,1),weight=1)

        def update(_=None):
            selected = table.tree.selection()
            row = requests.get(selected[0]) if selected else None
            self.selected_request = row["id"] if row else None
            issue.configure(text=f"{len(checked)} Positionen ausgeben" if checked else "Ausgabe bestätigen",
                            state="normal" if checked or (row and row["ready"]) else "disabled")
            cancel.configure(state="normal" if row and row["pending"] else "disabled")
            restore.configure(state="normal" if row and row["ready"] else "disabled")
            direct.configure(state="normal" if row and row["pending"] else "disabled")
            if row:
                cancelled = f' · {row["cancelled"]} gestrichen' if row["cancelled"] else ""
                caption.configure(text=f'{row["name"]} · {row["label"]} · {row["planned"]} eingeplant{cancelled}')
                locations = self.store.request_locations(row["variant_id"])
                stock = " · ".join(f'{app.place_display(place)}: {place["quantity"]}' for place in locations if place["quantity"])
                note.configure(text=(stock or "Kein Bestand vor Ort.") + ("\n" + row["note"] if row["note"] else ""))
            else:
                caption.configure(text="Keine Anfragen in dieser Ansicht.")
                note.configure(text="")

        def toggle(key):
            if key not in requests or not requests[key]["ready"]:
                return
            if key in checked:
                checked.remove(key)
            else:
                checked.add(key)
            table.tree.set(key, "check", "☑" if key in checked else "☐")
            table.tree.selection_set(key)
            update()

        def check_click(event):
            if table.tree.identify_column(event.x) == "#1":
                toggle(table.tree.identify_row(event.y))
                return "break"

        def check_keyboard(_):
            selection = table.tree.selection()
            if selection:
                toggle(selection[0])
            return "break"

        table.tree.bind("<Button-1>", check_click)
        table.tree.bind("<space>", check_keyboard)
        keys = table.tree.get_children()
        if keys:
            selected = str(self.selected_request)
            table.tree.selection_set(selected if selected in keys else keys[0])
        table.tree.bind("<<TreeviewSelect>>", update)
        update()

    def pick_view(self, rows):
        app = self.app
        table = app.make_table(app.content, [
            ("hall","Halle / Bereich",120), ("place","Platz",103), ("item","Artikel / Größe",170),
            ("pending","Zu holen",66), ("available","Vor Ort",67)
        ], [(str(index), (row["hall"] or "–", row["place_name"], f'{row["name"]} · {row["label"]}',
                          row["pending"], row["available"]), "" if row["available"] >= row["pending"] else "low")
            for index, row in enumerate(rows)])
        table.pack(fill="both", expand=True)

        def pick_selected():
            keys = table.tree.selection()
            if keys:
                self.pick(rows[int(keys[0])])

        panel = app.card(app.content)
        panel.pack(fill="x", pady=(8, 0))
        app.text(panel, "Gebucht wird beim Holen." if rows else "Keine geplanten Stopps.",
                 bg=theme.paper).pack(side="left", padx=10, pady=9)
        action = app.button(panel, "Geholte Menge buchen", pick_selected, theme.accent, theme.on_accent)
        action.pack(side="right", padx=8, pady=6)
        def remove_plan():
            keys = table.tree.selection()
            if keys:
                row = rows[int(keys[0])]
                self.store.unplan_requests(row["variant_id"],row["place_id"])
                app.render()
                app.notice.set("Holplanung aufgehoben. Anfrage bleibt offen.")

        undo = app.button(panel,"Planung aufheben",remove_plan)
        undo.pack(side="right",pady=6)
        undo.configure(state="normal" if rows else "disabled")
        action.configure(state="normal" if rows else "disabled")
        if rows:
            table.tree.selection_set("0")

    def plan_view(self):
        app = self.app
        variants = {}
        for row in self.store.requests():
            if row["pending"] > row["planned"]:
                group = variants.setdefault(row["variant_id"], [row,0])
                group[1] += row["pending"] - row["planned"]
        table = app.make_table(app.content, [("item","Artikel / Größe",250),("pending","Noch einzuplanen",135)], [
            (str(key),(f'{row["name"]} · {row["label"]}',unplanned),"") for key,(row,unplanned) in variants.items()])
        table.tree.configure(height=5)
        table.pack(fill="x")
        panel = app.card(app.content)
        panel.pack(fill="both",expand=True,pady=(8,0))

        def show(_=None):
            for child in panel.winfo_children():
                child.destroy()
            selected = table.tree.selection()
            if not selected:
                app.text(panel,"Alles eingeplant. Die Stopps stehen in der Holansicht.",bg=theme.paper).pack(anchor="w",padx=9,pady=8)
                return
            row, unplanned = variants[int(selected[0])]
            self.selected_plan_variant = selected[0]
            places = self.store.request_locations(row["variant_id"])
            if not places:
                app.text(panel, "Für diesen Artikel ist noch kein Lagerplatz erfasst.", bg=theme.paper).pack(
                    anchor="w", padx=9, pady=8)
                return
            error = tk.StringVar()
            tk.Label(panel, textvariable=error, bg=theme.paper, fg=theme.error, anchor="w").pack(
                side="bottom", fill="x", padx=9, pady=(0, 4))
            canvas = tk.Canvas(panel, bg=theme.paper, bd=0, highlightthickness=0)
            scroll = ttk.Scrollbar(panel, orient="vertical", command=canvas.yview)
            scroll.pack(side="right", fill="y")
            canvas.pack(fill="both", expand=True)
            canvas.configure(yscrollcommand=scroll.set)
            listing = tk.Frame(canvas, bg=theme.paper, padx=8)
            section = canvas.create_window(0, 0, window=listing, anchor="nw")
            canvas.bind("<Configure>", lambda event: canvas.itemconfigure(section, width=event.width))
            listing.bind("<Configure>", lambda _: canvas.configure(scrollregion=canvas.bbox("all")))
            listing.grid_columnconfigure(0, weight=1)

            for index, place in enumerate(places):
                available = max(0, place["quantity"] - place["planned"])
                suggested = min(available, unplanned)
                caption = f'{app.place_display(place)}  |  {available} frei'
                if place["planned"]:
                    caption += f' · {place["planned"]} eingeplant'
                name = app.text(listing, caption, 10, bg=theme.paper, wraplength=385)
                name.grid(row=index, column=0, sticky="w", padx=(2, 4), pady=3)
                amount = ttk.Entry(listing, width=5)
                amount.insert(0, str(suggested))
                amount.grid(row=index, column=1, padx=(2, 5), pady=3)

                def plan(target=place["id"], entry=amount):
                    try:
                        self.store.plan_request(row["variant_id"], target, entry.get())
                    except (ValueError, sqlite3.Error) as problem:
                        error.set(str(problem))
                        return
                    app.render()
                    app.notice.set("Menge auf der Holliste.")

                button = app.button(listing, "Auf die Holliste", plan, theme.accent, theme.on_accent)
                button.grid(row=index, column=2, sticky="e", pady=3)
                if suggested:
                    amount.bind("<Return>", lambda _, submit=plan: submit())
                else:
                    amount.configure(state="disabled")
                    button.configure(state="disabled")
                for widget in (name, amount, button):
                    widget.bind("<MouseWheel>", lambda event: canvas.yview_scroll(-int(event.delta / 120), "units"))

        keys = table.tree.get_children()
        if keys:
            selected = self.selected_plan_variant
            table.tree.selection_set(selected if selected in keys else keys[0])
        table.tree.bind("<<TreeviewSelect>>",show)
        show()

    def issue_now(self, row):
        app = self.app
        places = app.place_choices([place for place in self.store.request_locations(row["variant_id"]) if place["quantity"]])
        if not places:
            messagebox.showinfo("Sofort ausgeben","Für diese Variante ist kein Bestand vorhanden.",parent=app)
            return

        def save():
            if place.get() not in places:
                raise ValueError("Bitte den Platz wählen, aus dem du direkt ausgibst.")
            self.store.issue_direct(row["id"],places[place.get()],amount.get())
            app.render()
            app.notice.set("Direktausgabe gebucht.")

        window,form = app.dialog("Sofort ausgeben",f'{row["recipient"]} · {row["name"]} · {row["label"]}',
                                "Ausgeben",save)
        place,focus = app.field(form,"Aus welchem Platz?",next(iter(places)) if len(places)==1 else "",options=list(places))
        focus.configure(state="readonly")
        amount,entry = app.field(form,"Menge","1")
        app.open_dialog(window,entry if place.get() else focus)

    def change_amount(self, title, description, amount, operation, notice):
        app = self.app

        def save():
            operation(value.get())
            app.render()
            app.notice.set(notice)

        window, form = app.dialog(title, description, title, save)
        value, focus = app.field(form, "Menge", str(amount))
        app.open_dialog(window, focus)
        focus.selection_range(0, "end")

    def pick(self, row):
        self.change_amount("Geholte Menge buchen",
            f'{row["name"]} · {row["label"]} · {row["place_name"]} | {row["pending"]} geplant, {row["available"]} vor Ort. '
            "Bei einer Teilmenge werden die zuerst erfassten Anfragen zuerst bereitgelegt.",
            min(row["pending"], row["available"]) or "",
            lambda value: self.store.pick_requests(row["variant_id"], row["place_id"], value),
            "Geholte Menge gebucht.")

    def issue(self, row):
        self.change_amount("Ausgabe bestätigen", f'{row["recipient"]} · {row["name"]} · {row["label"]}',
                           row["ready"], lambda value: self.store.issue_request(row["id"], value),
                           "Ausgabe bestätigt.")

    def restore(self, row):
        self.change_amount("Zurück ins Lager", "Die bereite Menge wird am ursprünglichen Holplatz wieder eingebucht.",
                           row["ready"], lambda value: self.store.return_request(row["id"], value),
                           "Menge zurückgebucht.")

    def cancel(self, row):
        if messagebox.askyesno("Offene Menge streichen", f'{row["pending"]} offene Einheiten für {row["recipient"]} streichen?',
                               parent=self.app):
            try:
                self.store.cancel_request(row["id"])
            except (ValueError, sqlite3.Error) as error:
                messagebox.showerror("Besorgungsliste", str(error), parent=self.app)
                return
            self.app.render()
            self.app.notice.set("Offene Menge gestrichen.")

    def print_list(self, groups):
        app = self.app
        if not groups:
            messagebox.showinfo("Holliste", "Es sind keine offenen Mengen vorhanden.", parent=app)
            return
        path = filedialog.asksaveasfilename(parent=app, title="Holliste speichern", initialfile="MagMate-Holliste.pdf",
                                            defaultextension=".pdf", filetypes=[("PDF", "*.pdf")])
        if not path:
            return
        try:
            self.export_pdf(path, groups)
            app.notice.set("Holliste als PDF gespeichert.")
        except (OSError, ValueError) as error:
            messagebox.showerror("Holliste", str(error), parent=app)

    @staticmethod
    def export_pdf(path, groups):
        styles = getSampleStyleSheet()
        records = [["Halle / Bereich", "Platz", "Artikel / Größe", "Zu holen", "Vor Ort"]]
        for row in groups:
            item = f'{row["name"]} · {row["label"]}'
            records.append([Paragraph(escape(text), styles["Normal"]) for text in
                            (row["hall"] or "–", row["place_name"], item, str(row["pending"]), str(row["available"]))])
        table = Table(records, colWidths=[108, 97, 172, 62, 62], repeatRows=1)
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(theme.hover)),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor(theme.stripe)]),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ]))
        pdf = SimpleDocTemplate(path, pagesize=A4, leftMargin=40, rightMargin=40, topMargin=36, bottomMargin=36,
                                title="MagMate Holliste")
        pdf.build([Paragraph("MagMate · Holliste", styles["Title"]), Spacer(1, 12), table])
