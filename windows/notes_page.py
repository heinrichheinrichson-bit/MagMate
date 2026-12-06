"""Local scratchpad for notes and potential MagMate improvements."""
from datetime import datetime
import sqlite3
from appearance import theme
import tkinter as tk
from tkinter import messagebox


class NotesPage:
    def __init__(self, app):
        self.app = app
        self.store = app.store
        self.selected = None

    def render(self):
        app = self.app
        app.heading("Notizen & Ideen", "Gedanken festhalten und später weiter ausarbeiten.",
                    [("Zur Übersicht", lambda: app.show("Übersicht"), False),
                     ("Neuer Eintrag", self.edit, True)])
        rows = {str(row["id"]): row for row in self.store.notes()}
        if not rows:
            app.text(app.content, "Hier ist Platz für deine erste Notiz oder Idee.").pack(anchor="w", pady=6)
            return
        preview = app.card(app.content)
        preview.pack(side="bottom", fill="x", pady=(8, 0))
        controls = tk.Frame(preview, bg=theme.paper)
        controls.pack(side="bottom", fill="x", padx=8, pady=5)
        body = tk.Text(preview, height=5, wrap="word", relief="flat", font=("Segoe UI", 10), state="disabled")
        body.pack(fill="x", padx=9, pady=(6, 0))

        def selected():
            keys = table.tree.selection()
            return rows[keys[0]] if keys else None

        def update(_=None):
            item = selected()
            if item:
                self.selected = str(item["id"])
            body.configure(state="normal")
            body.delete("1.0", "end")
            if item:
                body.insert("1.0", item["body"] or "Kein zusätzlicher Text.")
            body.configure(state="disabled")

        app.button(controls, "Bearbeiten", lambda: self.edit(selected()) if selected() else None).pack(side="left")
        app.button(controls, "Löschen", lambda: self.delete(selected()) if selected() else None).pack(side="right")
        table = app.make_table(app.content, [("title","Titel",300), ("updated","Zuletzt bearbeitet",135)],
            [(key, (row["title"], datetime.fromisoformat(row["updated_at"]).astimezone().strftime("%d.%m.%Y %H:%M")), "")
             for key, row in rows.items()], on_open=lambda key: self.edit(rows[str(key)]))
        table.pack(fill="both", expand=True)
        table.tree.selection_set(self.selected if self.selected in rows else next(iter(rows)))
        table.tree.bind("<<TreeviewSelect>>", update)
        update()

    def edit(self, item=None):
        app = self.app
        values = dict(item) if item else {}

        def save():
            self.selected = str(self.store.save_note(title.get(), body.get("1.0","end-1c"), values.get("id")))
            app.render()
            app.notice.set("Eintrag gespeichert.")

        window, form = app.dialog("Eintrag bearbeiten" if item else "Neue Notiz oder Idee",
                                  "Ein Titel genügt. Details kannst du jederzeit ergänzen.", "Speichern", save)
        title, focus = app.field(form, "Titel", values.get("title",""), row=0)
        app.text(form, "Notiz", 10, "bold").grid(row=2, columnspan=2, sticky="w")
        body = tk.Text(form, height=8, width=38, wrap="word", relief="flat", font=("Segoe UI", 10), undo=True)
        body.grid(row=3, columnspan=2, sticky="ew", pady=(3, 0))
        body.insert("1.0", values.get("body",""))
        body.bind("<Return>", self.new_line)
        app.open_dialog(window, focus)

    @staticmethod
    def new_line(event):
        event.widget.insert("insert", "\n")
        return "break"

    def delete(self, item):
        app = self.app
        if not messagebox.askyesno("Eintrag löschen", f'„{item["title"]}“ endgültig löschen?',
                                   default="no", parent=app):
            return
        try:
            self.store.delete_note(item["id"])
        except sqlite3.Error as error:
            messagebox.showerror("Notizen & Ideen", str(error), parent=app)
            return
        app.render()
        app.notice.set("Eintrag gelöscht.")
