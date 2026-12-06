"""Book the delivered quantities of an order together."""
from appearance import theme
import tkinter as tk
from tkinter import messagebox, ttk

from storage import integer


def open_delivery(app, rows):
    places = app.place_choices([place for place in app.store.places() if place["role"] == "Hauptlager"])
    if not places and any(row["variant_id"] is not None for row in rows):
        messagebox.showinfo("Wareneingang", "Lege zuerst einen Platz im Hauptlager an.", parent=app)
        return

    entries = []
    def save():
        delivery = {}
        for row, qty, target in entries:
            try:
                amount = integer(qty.get().strip() or "0", "Gelieferte Menge")
                if not amount:
                    continue
                if amount > row["quantity"] - row["received"]:
                    raise ValueError("Die Menge übersteigt die offene Bestellmenge.")
                if target is not None and target.get() not in places:
                    raise ValueError("Bitte einen Zielplatz auswählen.")
            except ValueError as problem:
                raise ValueError(f'{row["name"]} · {row["label"]}: {problem}') from None
            delivery[row["id"]] = (places[target.get()] if target is not None else None, amount)
        app.store.receive_many(delivery)
        app.order_filter = True
        app.render()
        app.notice.set(f"Wareneingang für {len(delivery)} Positionen gebucht.")

    first = rows[0]
    window, form = app.dialog("Lieferung buchen",
        f'{first["supplier"]} · {first["reference"]}. Leere Mengen bleiben offen.',
        "Lieferung buchen", save)
    wrapper = tk.Frame(form, bg=theme.paper)
    wrapper.pack(fill="both")
    canvas = tk.Canvas(wrapper, bg=theme.paper, width=570, height=min(295, 42+len(rows)*43),
                       highlightthickness=0)
    scroll = ttk.Scrollbar(wrapper, orient="vertical", command=canvas.yview)
    scroll.pack(side="right", fill="y")
    canvas.pack(side="left", fill="both", expand=True)
    canvas.configure(yscrollcommand=scroll.set)
    grid = tk.Frame(canvas, bg=theme.paper, padx=6, pady=4)
    slot = canvas.create_window(0, 0, window=grid, anchor="nw")
    canvas.bind("<Configure>", lambda event: canvas.itemconfigure(slot, width=event.width))
    grid.bind("<Configure>", lambda _: canvas.configure(scrollregion=canvas.bbox("all")))
    grid.grid_columnconfigure(0, weight=1)
    for col, label in enumerate(("Artikel / Variante", "Offen", "Geliefert", "Zielplatz")):
        app.text(grid, label, 10, "bold", theme.paper).grid(row=0, column=col, sticky="w", padx=4)
    default = next(iter(places)) if len(places) == 1 else ""
    focus = None
    for index, row in enumerate(rows, 1):
        manual = row["variant_id"] is None
        caption = row["name"] if manual else f'{row["name"]} · {row["label"]}'
        name = app.text(grid, caption, 10, bg=theme.paper, wraplength=220)
        name.grid(row=index, column=0, sticky="w", padx=4, pady=4)
        app.text(grid, row["quantity"] - row["received"], 10, bg=theme.paper).grid(
            row=index, column=1, sticky="w", padx=4, pady=4)
        quantity = ttk.Entry(grid, width=7)
        quantity.grid(row=index, column=2, padx=4, pady=4)
        if focus is None:
            focus = quantity
        if manual:
            target = None
            place_widget = app.text(grid, "Freitext · ohne Lagerbuchung", 9, bg=theme.paper)
        else:
            assigned = [place["id"] for place in app.store.locations(row["variant_id"]) if place["role"] == "Hauptlager"]
            preferred = assigned[0] if len(assigned) == 1 else None
            target = ttk.Combobox(grid, width=21, state="readonly", values=list(places))
            target.set(next((name for name, key in places.items() if key == preferred), default))
            place_widget = target
        place_widget.grid(row=index, column=3, padx=4, pady=4)
        for widget in (name, quantity, place_widget):
            widget.bind("<MouseWheel>", lambda event: canvas.yview_scroll(-int(event.delta / 120), "units"))
        entries.append((row, quantity, target))
    app.open_dialog(window, focus)
