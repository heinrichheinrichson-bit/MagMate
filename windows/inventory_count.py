"""Guided stocktaking for a single storage location."""
from appearance import theme
import tkinter as tk
from tkinter import messagebox, ttk

from storage import integer


class InventoryCount:
    def __init__(self, app):
        self.app = app
        self.store = app.store
        self.place_id = None
        self.baseline = {}
        self.entries = {}
        self.changed = set()

    def render(self):
        app = self.app
        app.heading("Inventur", "Einen Lagerplatz zählen und Abweichungen gesammelt buchen.")
        toolbar = tk.Frame(app.content, bg=app.content.cget("bg"))
        toolbar.pack(fill="x", pady=(0, 9))
        places = app.place_choices(self.store.places())
        selected_name = next((name for name, place in places.items() if place == self.place_id), "")
        chosen = ttk.Combobox(toolbar, values=list(places), state="readonly")
        chosen.set(selected_name)
        chosen.pack(side="left", fill="x", expand=True)
        count_table = app.make_table(app.content, [
            ("variant", "Artikel / Variante", 220), ("expected", "Gebucht", 75),
            ("count", "Gezählt", 75), ("status", "Abweichung", 120),
        ], ())
        count_table.pack(fill="both", expand=True)

        editor = app.card(app.content)
        editor.pack(fill="x", pady=(8, 0))
        controls = tk.Frame(editor, bg=theme.paper)
        controls.pack(fill="x", padx=11, pady=(8, 4))
        self.focused_row = None
        loading = False
        qty = tk.StringVar()
        label = tk.StringVar(value="Platz wählen und Liste laden.")
        tk.Label(controls, textvariable=label, bg=theme.paper, anchor="w",
                 font=("Segoe UI Semibold", 10)).pack(side="left", fill="x", expand=True)
        entry = ttk.Entry(controls, textvariable=qty, width=10)
        entry.pack(side="right")
        progress = tk.StringVar()
        tk.Label(editor, textvariable=progress, bg=theme.paper, anchor="w", font=("Segoe UI", 10)).pack(
            fill="x", padx=11, pady=(0, 5))
        footer = tk.Frame(editor, bg=theme.paper)
        footer.pack(fill="x", padx=11, pady=(0, 7))
        review_button = app.button(footer, "Abweichungen prüfen", self.review, theme.accent, theme.on_accent)
        review_button.pack(side="right")

        def update_progress():
            entered = sum(bool(value.strip()) for value in self.entries.values())
            progress.set(f"{entered} von {len(self.baseline)} erfasst · Leer bleibt offen · 0 zählt als leer"
                         if self.baseline else "Keine aktiven Varianten an diesem Platz."
                         if self.place_id is not None else "Wähle den zu zählenden Lagerplatz.")
            review_button.configure(state="normal" if entered else "disabled")

        def row_values(row_id):
            row = self.baseline[row_id]
            raw = self.entries.get(row_id, "")
            if self.diff(row_id, raw) is None:
                difference = "Ungültige Menge" if raw.strip() else "Neu zählen" if row_id in self.changed else "Offen"
            else:
                delta = self.diff(row_id, raw)
                difference = f"{delta:+}" if delta else "Stimmt"
            return (f'{row["name"]} · {row["label"]}', row["quantity"], raw, difference)

        def select(_=None):
            nonlocal loading
            keys = count_table.tree.selection()
            self.focused_row = int(keys[0]) if keys else None
            loading = True
            entry.configure(state="normal" if keys else "disabled")
            if keys:
                row = self.baseline[self.focused_row]
                label.set(f'Gezählte Menge · {row["name"]} · {row["label"]}')
                qty.set(self.entries.get(self.focused_row, ""))
            else:
                label.set("Zeile auswählen und gezählte Menge eingeben.")
                qty.set("")
            loading = False

        def update_entry(*_):
            if loading or self.focused_row is None:
                return
            row_id = self.focused_row
            self.entries[row_id] = qty.get()
            count_table.tree.item(str(row_id), values=row_values(row_id))
            update_progress()

        def advance(_):
            keys = count_table.tree.selection()
            following = count_table.tree.next(keys[0]) if keys else ""
            if following:
                count_table.tree.selection_set(following)
                count_table.tree.see(following)
                select()
                entry.selection_range(0, "end")
            else:
                review_button.focus_set()
            return "break"

        def refill():
            previous = str(self.focused_row)
            app.fill_table(count_table.tree, [(str(row), row_values(row), "low" if row in self.changed else "")
                                             for row in self.baseline])
            keys = count_table.tree.get_children()
            if keys:
                count_table.tree.selection_set(previous if previous in keys else keys[0])
            select()
            update_progress()

        def load():
            if chosen.get() not in places:
                return
            target = places[chosen.get()]
            same_place = target == self.place_id
            if not same_place and any(value.strip() for value in self.entries.values()):
                if not messagebox.askyesno("Lagerplatz wechseln",
                        "Gezählte Mengen dieses Platzes verwerfen und den anderen Platz laden?", parent=app):
                    chosen.set(next(name for name, place in places.items() if place == self.place_id))
                    return
            previous = self.baseline if same_place else {}
            current = {row["id"]: row for row in self.store.count_rows(target)}
            changed = {row for row in current.keys() & previous.keys() if
                       (current[row]["quantity"], current[row]["revision"]) !=
                       (previous[row]["quantity"], previous[row]["revision"])}
            self.changed = ((self.changed & current.keys()) | changed) if same_place else set()
            self.entries = {row: value for row, value in self.entries.items()
                            if same_place and row in current and row not in changed}
            self.baseline = current
            self.place_id = target
            refill()
            if changed:
                app.notice.set(f"{len(changed)} geänderte Zeilen markiert. Bitte neu zählen.")
            elif current:
                entry.focus_set()
                entry.selection_range(0, "end")

        app.button(toolbar, "Liste laden / aktualisieren", load).pack(side="right", padx=(7, 0))
        chosen.bind("<<ComboboxSelected>>", lambda _: load())
        count_table.tree.bind("<<TreeviewSelect>>", select)
        count_table.tree.bind("<Double-1>", lambda _: (entry.focus_set(), entry.selection_range(0, "end")))
        count_table.tree.bind("<Return>", lambda _: entry.focus_set())
        entry.bind("<Return>", advance)
        qty.trace_add("write", update_entry)
        refill()

    def diff(self, row_id, raw):
        try:
            return integer(raw, "Gezählte Menge") - self.baseline[row_id]["quantity"]
        except ValueError:
            return None

    def review(self):
        app = self.app
        counts = {row: raw for row, raw in self.entries.items() if raw.strip()}
        for row_id, raw in counts.items():
            if self.diff(row_id, raw) is None:
                row = self.baseline[row_id]
                messagebox.showerror("Inventur", f'{row["name"]} · {row["label"]}: Bitte eine gültige ganze Menge eingeben.',
                                     parent=app)
                return
        changes = [(row, raw, self.diff(row, raw)) for row, raw in counts.items() if self.diff(row, raw)]
        untouched = len(self.baseline) - len(counts)

        def save():
            booked = self.store.apply_count(self.place_id, self.baseline, counts)
            self.baseline = {row["id"]: row for row in self.store.count_rows(self.place_id)}
            self.entries.clear()
            self.changed.clear()
            app.render()
            app.notice.set(f"Inventur abgeschlossen · {booked} Korrekturen")

        window, body = app.dialog("Inventur prüfen",
            f"{len(counts)} gezählt · {len(changes)} Abweichungen · {untouched} ungezählt. Ungezählte Mengen bleiben erhalten.",
            "Inventur abschließen", save)
        if changes:
            report = app.make_table(body, [("item","Artikel / Variante",205),("old","Gebucht",72),
                ("new","Gezählt",72),("diff","Differenz",72)], [
                (str(row), (f'{self.baseline[row]["name"]} · {self.baseline[row]["label"]}',
                self.baseline[row]["quantity"], raw, f"{delta:+}"), "low") for row, raw, delta in changes])
            report.tree.configure(height=min(7, len(changes)))
            report.pack(fill="x")
        else:
            app.text(body, "Die gezählten Mengen stimmen mit dem gebuchten Bestand überein.").pack(anchor="w")
        app.open_dialog(window, body)
