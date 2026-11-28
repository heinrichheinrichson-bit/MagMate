"""Gather requests and group outstanding quantities into one picking round."""
from html import escape
import sqlite3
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
        self.view = "Anfragen"
        self.completed = tk.BooleanVar(value=False)
        self.selected_request = None

    @staticmethod
    def group(rows):
        groups = {}
        for row in rows:
            if row["pending"]:
                key = (row["place_id"], row["variant_id"])
                if key not in groups:
                    groups[key] = dict(row, pending=0)
                groups[key]["pending"] += row["pending"]
        return sorted(groups.values(), key=lambda row: (row["hall"], row["place_code"], row["name"], row["label"]))

    def render(self):
        app = self.app
        app.heading("Besorgungsliste", "Anfragen sammeln, gemeinsam holen und gezielt ausgeben.",
                    [("Neue Anfrage", self.add, True)])
        bar = tk.Frame(app.content, bg=app.content.cget("bg"))
        bar.pack(fill="x", pady=(0, 9))
        for name in ("Anfragen", "Holansicht"):
            app.button(bar, name, lambda label=name: self.switch(label),
                       "#135f50" if name == self.view else "#ffffff",
                       "#ffffff" if name == self.view else "#172e32").pack(side="left", padx=(0, 5))
        rows = self.store.requests()
        if self.view == "Holansicht":
            groups = self.group(rows)
            app.button(bar, "Holliste als PDF", lambda: self.print_list(groups)).pack(side="right")
            self.pick_view(groups)
        else:
            ttk.Checkbutton(bar, text="Erledigte anzeigen", variable=self.completed,
                            command=app.render).pack(side="right")
            self.requests_view(rows)

    def switch(self, view):
        self.view = view
        self.app.render()

    def requests_view(self, rows):
        app = self.app
        requests = {str(row["id"]):row for row in sorted(rows, key=lambda item: (item["recipient"].casefold(), item["id"]))
                    if self.completed.get() or row["pending"] or row["ready"]}
        table = app.make_table(app.content, [
            ("name","Für wen?",113), ("item","Artikel / Größe",140), ("pending","Offen",49),
            ("ready","Bereit",53), ("issued","Ausgegeben",82)
        ], [(key, (row["recipient"], f'{row["name"]} · {row["label"]}', row["pending"], row["ready"], row["issued"]), "")
            for key, row in requests.items()])
        table.pack(fill="both", expand=True)

        panel = app.card(app.content)
        panel.pack(fill="x", pady=(8, 0))
        actions = tk.Frame(panel, bg="#ffffff")
        actions.pack(side="bottom", fill="x", padx=8, pady=(3, 7))
        caption = app.text(panel, "", bg="#ffffff", wraplength=615)
        caption.pack(fill="x", padx=10, pady=(7, 1))
        note = app.text(panel, "", size=9, bg="#ffffff", wraplength=615)
        note.pack(fill="x", padx=10, pady=(0, 3))

        def active(callback):
            selected = table.tree.selection()
            if selected:
                callback(requests[selected[0]])

        issue = app.button(actions, "Ausgabe bestätigen", lambda: active(self.issue), "#135f50", "#ffffff")
        issue.pack(side="left")
        cancel = app.button(actions, "Offen streichen", lambda: active(self.cancel))
        cancel.pack(side="left", padx=5)
        restore = app.button(actions, "Zurück ins Lager", lambda: active(self.restore))
        restore.pack(side="left")
        move = app.button(actions, "Holplatz ändern", lambda: active(self.change_place))
        move.pack(side="left", padx=5)

        def update(_=None):
            selected = table.tree.selection()
            row = requests.get(selected[0]) if selected else None
            self.selected_request = row["id"] if row else None
            issue.configure(state="normal" if row and row["ready"] else "disabled")
            cancel.configure(state="normal" if row and row["pending"] else "disabled")
            restore.configure(state="normal" if row and row["ready"] else "disabled")
            move.configure(state="normal" if row and row["pending"] and not row["ready"] else "disabled")
            if row:
                cancelled = f' · {row["cancelled"]} gestrichen' if row["cancelled"] else ""
                caption.configure(text=f'{row["recipient"]} · {row["hall"]} · {row["place_code"]}{cancelled}')
                note.configure(text=row["note"])
            else:
                caption.configure(text="Keine Anfragen in dieser Ansicht.")
                note.configure(text="")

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
        ], [(str(index), (row["hall"], row["place_code"], f'{row["name"]} · {row["label"]}',
                          row["pending"], row["available"]), "" if row["available"] >= row["pending"] else "low")
            for index, row in enumerate(rows)])
        table.pack(fill="both", expand=True)

        def pick_selected():
            keys = table.tree.selection()
            if keys:
                self.pick(rows[int(keys[0])])

        panel = app.card(app.content)
        panel.pack(fill="x", pady=(8, 0))
        app.text(panel, "Beim Holen wird der Bestand am gewählten Platz gebucht." if rows else "Alles geholt. Es sind keine Mengen offen.",
                 bg="#ffffff").pack(side="left", padx=10, pady=9)
        action = app.button(panel, "Geholte Menge buchen", pick_selected, "#135f50", "#ffffff")
        action.pack(side="right", padx=8, pady=6)
        action.configure(state="normal" if rows else "disabled")
        if rows:
            table.tree.selection_set("0")

    def add(self):
        app = self.app
        variants = {f'{row["name"]} · {row["label"]} ({row["code"]})': row["id"]
                    for row in self.store.variants() if not row["archived"]}
        places = app.place_choices(self.store.places())

        def save():
            if model.get() not in variants or place.get() not in places:
                raise ValueError("Bitte Artikelvariante und Lagerplatz auswählen.")
            self.selected_request = self.store.add_request(variants[model.get()], places[place.get()],
                                                           recipient.get(), amount.get(), note.get())
            self.switch("Anfragen")
            app.notice.set("Anfrage erfasst.")

        window, form = app.dialog("Neue Anfrage", "Artikel und Größe wählen. Ein kurzer Name oder ein Kürzel reicht.",
                                  "Erfassen", save)
        recipient, focus = app.field(form, "Für wen?", row=0)
        model, selector = app.field(form, "Artikel / Größe", options=list(variants), row=1)
        selector.configure(state="readonly")
        place, place_picker = app.field(form, "Holen aus", options=list(places), row=2)
        place_picker.configure(state="readonly")
        amount, _ = app.field(form, "Menge", "1", row=3)
        note, _ = app.field(form, "Notiz (optional)", row=4)

        def update(_=None):
            locations = self.store.locations(variants[model.get()])
            stock = {location["id"]: location["quantity"] for location in locations}
            choices = sorted(places, key=lambda choice: -stock.get(places[choice], 0))
            place_picker.configure(values=choices)
            place.set(choices[0] if choices and stock.get(places[choices[0]], 0) else "")
        selector.bind("<<ComboboxSelected>>", update)
        app.open_dialog(window, focus)

    def change_place(self, row):
        app = self.app
        places = app.place_choices(self.store.places())

        def save():
            if choice.get() not in places:
                raise ValueError("Bitte einen Lagerplatz wählen.")
            self.store.move_request(row["id"], places[choice.get()])
            app.render()
            app.notice.set("Holplatz geändert.")

        current = next((name for name, place in places.items() if place == row["place_id"]), "")
        window, form = app.dialog("Holplatz ändern", f'{row["name"]} · {row["label"]}', "Speichern", save)
        choice, focus = app.field(form, "Holen aus", current, options=list(places))
        focus.configure(state="readonly")
        app.open_dialog(window, focus)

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
            f'{row["name"]} · {row["label"]} · {row["place_code"]} | {row["pending"]} offen, {row["available"]} vor Ort. '
            "Bei einer Teilmenge werden die zuerst erfassten Anfragen zuerst bereitgelegt.",
            min(row["pending"], row["available"]) or "",
            lambda value: self.store.pick_requests(row["variant_id"], row["place_id"], value),
            "Geholte Menge gebucht.")

    def issue(self, row):
        self.change_amount("Ausgabe bestätigen", f'{row["recipient"]} · {row["name"]} · {row["label"]}',
                           row["ready"], lambda value: self.store.issue_request(row["id"], value),
                           "Ausgabe bestätigt.")

    def restore(self, row):
        self.change_amount("Zurück ins Lager", f'Die bereite Menge wird am Platz {row["place_code"]} wieder eingebucht.',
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
                            (row["hall"], row["place_code"], item, str(row["pending"]), str(row["available"]))])
        table = Table(records, colWidths=[108, 97, 172, 62, 62], repeatRows=1)
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dcece6")),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f3f8f6")]),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ]))
        pdf = SimpleDocTemplate(path, pagesize=A4, leftMargin=40, rightMargin=40, topMargin=36, bottomMargin=36,
                                title="MagMate Holliste")
        pdf.build([Paragraph("MagMate · Holliste", styles["Title"]), Spacer(1, 12), table])
