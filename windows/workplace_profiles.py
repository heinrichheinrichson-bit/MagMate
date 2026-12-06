"""Workspace profiles and model-level equipment assignments."""
import sqlite3
from appearance import theme
import tkinter as tk
from tkinter import messagebox, ttk


class WorkplaceProfiles:
    def __init__(self, app):
        self.app = app
        self.store = app.store
        self.selected_profile = None
        self.selected_product = None

    def render(self):
        app = self.app
        app.heading("Arbeitsplatzprofile", "Ausrüstung für Arbeitsplätze hinterlegen.",
                    [("Neuer Arbeitsplatz", self.profile_form, True)])
        profiles = {str(row["id"]): row for row in self.store.workplaces()}
        table = app.make_table(app.content, [
            ("name", "Arbeitsplatz", 170), ("area", "Halle / Bereich", 135), ("type", "Profil", 105)
        ], [(key, (row["name"], row["area"] or "–", "Fiktives Beispiel" if row["demo"] else ""), "")
            for key, row in profiles.items()])
        table.tree.configure(height=4)
        table.pack(fill="x", pady=(0, 9))
        panel = app.card(app.content)
        panel.pack(fill="both", expand=True)

        def show_profile(_=None):
            for child in panel.winfo_children():
                child.destroy()
            selection = table.tree.selection()
            if not selection:
                app.text(panel, "Lege einen Arbeitsplatz an.", bg=theme.paper).pack(anchor="w", padx=12, pady=10)
                return
            profile = profiles[selection[0]]
            self.selected_profile = profile["id"]
            self.equipment(panel, profile)

        keys = table.tree.get_children()
        if keys:
            candidate = str(self.selected_profile)
            table.tree.selection_set(candidate if candidate in keys else keys[0])
        table.tree.bind("<<TreeviewSelect>>", show_profile)
        show_profile()

    def equipment(self, panel, profile):
        app = self.app
        toolbar = tk.Frame(panel, bg=theme.paper)
        toolbar.pack(fill="x", padx=9, pady=(6, 0))
        app.text(toolbar, "Zugeordnete Ausrüstung", 12, "bold", theme.paper).pack(side="left")
        app.button(toolbar, "Artikel zuordnen", lambda: self.assignment_form(profile), theme.accent, theme.on_accent).pack(side="right")
        app.button(toolbar, "Profil bearbeiten", lambda: self.profile_form(profile)).pack(side="right", padx=5)
        if profile["demo"]:
            app.text(panel, "Fiktives Beispiel · keine verbindliche PSA-Vorgabe",
                     10, bg=theme.amber, fg=theme.warning, padx=7, pady=4).pack(fill="x", padx=9, pady=(4, 0))

        rows = {str(row["id"]): row for row in self.store.workplace_products(profile["id"])}
        table = app.make_table(panel, [
            ("model", "Artikel / Modell", 151), ("category", "Kategorie", 100),
            ("issue", "Ausgabe", 67), ("wear", "Tragepflicht", 90),
        ], [(key, (row["name"] if row["active"] else row["name"] + " (archiviert)",
                   row["category"], "Ja" if row["issue"] else "–", "Ja" if row["wear"] else "–"), "")
            for key, row in rows.items()])
        footer = tk.Frame(panel, bg=theme.paper)
        footer.pack(side="bottom", fill="x", padx=9, pady=6)
        table.pack(fill="both", expand=True, padx=9, pady=(6, 0))

        def selected(callback):
            selection = table.tree.selection()
            if selection:
                callback(rows[selection[0]])

        browse = app.button(footer, "Varianten im Lager", lambda: selected(app.open_model))
        browse.pack(side="left")
        edit = app.button(footer, "Zuordnung ändern", lambda: selected(lambda row: self.assignment_form(profile, row)))
        edit.pack(side="left", padx=4)
        remove = app.button(footer, "Entfernen", lambda: selected(lambda row: self.remove_assignment(profile, row)))
        remove.pack(side="left")
        app.button(footer, "Profil löschen", lambda: self.remove_profile(profile)).pack(side="right")

        def update_actions(_=None):
            selection = table.tree.selection()
            row = rows.get(selection[0]) if selection else None
            self.selected_product = row["id"] if row else None
            browse.configure(state="normal" if row and row["active"] else "disabled")
            for control in (edit, remove):
                control.configure(state="normal" if row else "disabled")

        keys = table.tree.get_children()
        if keys:
            candidate = str(self.selected_product)
            table.tree.selection_set(candidate if candidate in keys else keys[0])
        table.tree.bind("<<TreeviewSelect>>", update_actions)
        update_actions()

    def profile_form(self, item=None):
        app = self.app

        def save():
            self.selected_profile = self.store.save_workplace(name.get(), area.get(), item["id"] if item else None)
            app.render()
            app.notice.set("Arbeitsplatzprofil gespeichert.")

        window, form = app.dialog("Profil bearbeiten" if item else "Neuer Arbeitsplatz",
            "Der Name genügt. Halle oder Bereich kannst du bei Bedarf ergänzen.", "Speichern", save)
        name, focus = app.field(form, "Arbeitsplatzname", item["name"] if item else "")
        area, _ = app.field(form, "Halle oder Bereich (optional)", item["area"] if item else "")
        app.open_dialog(window, focus)

    def assignment_form(self, profile, item=None):
        app = self.app
        assigned = {row["id"] for row in self.store.workplace_products(profile["id"])}
        active = {row["product_id"] for row in self.store.variants() if not row["archived"]}
        products = {f'{row["name"]} · {row["category"]}': row["id"] for row in self.store.products()
                    if row["id"] in active and row["id"] not in assigned}
        if item:
            products = {f'{item["name"]} · {item["category"]}': item["id"]}
        if not products:
            messagebox.showinfo("Artikel zuordnen", "Es sind keine weiteren aktiven Artikelmodelle verfügbar.", parent=app)
            return

        def save():
            if product.get() not in products:
                raise ValueError("Bitte ein Artikelmodell auswählen.")
            self.selected_product = products[product.get()]
            self.store.assign_workplace_product(profile["id"], self.selected_product, issue.get(), wear.get())
            app.render()
            app.notice.set("Zuordnung gespeichert.")

        window, form = app.dialog("Zuordnung ändern" if item else "Artikel zuordnen",
            "Wähle das Modell. Die passende Größe wird später im Lager ausgewählt.", "Speichern", save)
        product, focus = app.field(form, "Artikelmodell", next(iter(products)) if len(products) == 1 else "",
                                   options=list(products))
        focus.configure(state="disabled" if item else "readonly")
        issue = tk.BooleanVar(value=bool(item and item["issue"]))
        wear = tk.BooleanVar(value=bool(item and item["wear"]))
        ttk.Checkbutton(form, text="An diesem Arbeitsplatz ausgeben", variable=issue).grid(row=2, columnspan=2,
                                                                                           sticky="w", pady=4)
        wear_box = ttk.Checkbutton(form, text="An diesem Arbeitsplatz tragen", variable=wear)
        wear_box.grid(row=3, columnspan=2, sticky="w", pady=4)
        app.open_dialog(window, wear_box if item else focus)

    def remove_assignment(self, profile, row):
        try:
            self.store.remove_workplace_product(profile["id"], row["id"])
        except sqlite3.Error as error:
            messagebox.showerror("Arbeitsplatzprofile", str(error), parent=self.app)
            return
        self.app.render()
        self.app.notice.set("Zuordnung entfernt.")

    def remove_profile(self, profile):
        app = self.app
        if not messagebox.askyesno("Arbeitsplatzprofil löschen",
                                  f'Profil „{profile["name"]}“ mit seinen Zuordnungen löschen?', parent=app):
            return
        try:
            self.store.remove_workplace(profile["id"])
        except sqlite3.Error as error:
            messagebox.showerror("Arbeitsplatzprofile", str(error), parent=app)
            return
        app.render()
        app.notice.set("Arbeitsplatzprofil gelöscht.")
