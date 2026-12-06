"""Local contacts and Windows email integration."""
import os
import sqlite3
from appearance import theme
import tkinter as tk
from tkinter import messagebox, ttk
from urllib.parse import quote


class ContactsPage:
    def __init__(self, app):
        self.app = app
        self.store = app.store
        self.search = tk.StringVar()
        self.selected = None
        self.sort = ("name", False)

    def render(self):
        app = self.app
        app.heading("Kontakte", "Ansprechpersonen und Firmen schnell finden.",
                    [("Neuer Kontakt", self.edit, True)])
        bar = tk.Frame(app.content, bg=app.content.cget("bg"))
        bar.pack(fill="x", pady=(0, 9))
        app.text(bar, "Suchen").pack(side="left", padx=(0, 7))
        search = ttk.Entry(bar, textvariable=self.search)
        search.pack(side="left", fill="x", expand=True)
        columns = [("name", "Name", 160), ("company", "Firma", 115),
                   ("email", "E-Mail", 195), ("phone", "Telefon", 100)]
        rows = {str(row["id"]): row for row in self.store.contacts()}
        table = app.make_table(app.content, columns, (), on_open=lambda key: self.edit(rows[str(key)]))
        details = app.card(app.content)
        details.pack(side="bottom", fill="x", pady=(8, 0))
        table.pack(fill="both", expand=True)

        def show_details(_=None):
            for child in details.winfo_children():
                child.destroy()
            keys = table.tree.selection()
            if not keys:
                message = "Keine passenden Kontakte." if rows else "Lege deinen ersten Kontakt an."
                app.text(details, message, bg=theme.paper).pack(anchor="w", padx=10, pady=8)
                return
            self.selected = keys[0]
            row = rows[self.selected]
            info = tk.Frame(details, bg=theme.paper)
            info.pack(fill="x", padx=10, pady=(5, 2))
            if row["email"]:
                app.button(info, row["email"], lambda: self.open_email(row["email"]),
                           theme.paper, theme.accent).pack(side="left")
                app.button(info, "E-Mail kopieren", lambda: self.copy(row["email"], "E-Mail-Adresse")).pack(side="left", padx=4)
            if row["phone"]:
                app.button(info, "Telefon kopieren", lambda: self.copy(row["phone"], "Telefonnummer")).pack(side="left")
            actions = tk.Frame(details, bg=theme.paper)
            actions.pack(side="bottom", fill="x", padx=10, pady=(3, 6))
            app.button(actions, "Bearbeiten", lambda: self.edit(row)).pack(side="left")
            app.button(actions, "Löschen", lambda: self.delete(row)).pack(side="right")
            if row["note"]:
                note = tk.Text(details, height=2, wrap="word", relief="flat", font=("Segoe UI", 10))
                note.insert("1.0", row["note"])
                note.configure(state="disabled")
                note.pack(fill="x", padx=10, pady=(2, 3))

        def refill(_=None):
            query = self.search.get().casefold().split()
            field, descending = self.sort
            visible = []
            for key, row in rows.items():
                terms = " ".join(row[name] for name in ("name", "company", "email", "phone", "note")).casefold()
                if all(word in terms for word in query):
                    visible.append((key, tuple(row[name] for name, _, _ in columns), ""))
            visible.sort(key=lambda record: rows[record[0]][field].casefold(), reverse=descending)
            app.fill_table(table.tree, visible)
            for name, title, _ in columns:
                arrow = (" ▼" if descending else " ▲") if name == field else ""
                table.tree.heading(name, text=title + arrow)
            keys = table.tree.get_children()
            if keys:
                selected = self.selected if self.selected in keys else keys[0]
                table.tree.selection_set(selected)
                table.tree.see(selected)
            show_details()

        def sort(field):
            previous, descending = self.sort
            self.sort = (field, not descending if previous == field else False)
            refill()

        for field, _, _ in columns:
            table.tree.heading(field, command=lambda name=field: sort(name))
        table.tree.bind("<<TreeviewSelect>>", show_details)
        search.bind("<KeyRelease>", refill)
        refill()

    def edit(self, row=None):
        app = self.app
        values = dict(row) if row else {}

        def save():
            key = self.store.save_contact(name.get(), company.get(), email.get(), phone.get(),
                                          note.get("1.0", "end-1c"), values.get("id"))
            self.selected = str(key)
            self.search.set("")
            app.render()
            app.notice.set("Kontakt gespeichert.")

        window, form = app.dialog("Kontakt bearbeiten" if row else "Neuer Kontakt",
                                  "Ein Name genügt. Die übrigen Angaben sind optional.", "Speichern", save)
        name, focus = app.field(form, "Name", values.get("name", ""), row=0)
        company, _ = app.field(form, "Firma", values.get("company", ""), row=1)
        email, _ = app.field(form, "E-Mail", values.get("email", ""), row=2)
        phone, _ = app.field(form, "Telefon", values.get("phone", ""), row=3)
        app.text(form, "Notiz", 10, "bold").grid(row=8, columnspan=2, sticky="w")
        note = tk.Text(form, height=4, width=35, wrap="word", font=("Segoe UI", 10), relief="flat")
        note.grid(row=9, columnspan=2, sticky="ew", pady=(3, 0))
        note.insert("1.0", values.get("note", ""))
        note.bind("<Return>", lambda _: self.note_line(note))
        app.open_dialog(window, focus)

    @staticmethod
    def note_line(note):
        note.insert("insert", "\n")
        return "break"

    def delete(self, row):
        app = self.app
        if not messagebox.askyesno("Kontakt löschen", f'Kontakt „{row["name"]}“ löschen?', parent=app):
            return
        try:
            self.store.delete_contact(row["id"])
        except sqlite3.Error as error:
            messagebox.showerror("Kontakte", str(error), parent=app)
            return
        app.render()
        app.notice.set("Kontakt gelöscht.")

    def open_email(self, address):
        try:
            os.startfile("mailto:" + quote(address, safe="@+"))
        except OSError:
            messagebox.showinfo("E-Mail öffnen",
                                "Windows konnte die Mail-App nicht öffnen. Du kannst die Adresse kopieren.",
                                parent=self.app)

    def copy(self, value, label):
        self.app.clipboard_clear()
        self.app.clipboard_append(value)
        self.app.notice.set(f"{label} kopiert.")
