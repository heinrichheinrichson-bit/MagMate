"""Capture multiple replenishment suggestions as one order."""
from appearance import theme
import tkinter as tk
from tkinter import ttk

from storage import integer


def open_bulk_order(app, rows):
    entries = []

    def save():
        positions = {}
        for variant_id, caption, selected, amount in entries:
            if selected.get():
                try:
                    positions[variant_id] = integer(amount.get(), "Bestellmenge", 1)
                except ValueError as error:
                    raise ValueError(f"{caption}: {error}") from None
        orders = app.store.order_many(supplier.get(), reference.get(), positions, ordered.get())
        app.selected_order = orders[0]
        app.order_filter = False
        app.order_search.set("")
        app.show("Bestellungen")
        app.notice.set(f"Bestellung mit {len(orders)} Positionen erfasst.")

    window, form = app.dialog(
        "Sammelbestellung erfassen",
        "Wähle die Artikel, die du beim selben Lieferanten bestellt hast, und prüfe die Mengen.",
        "Bestellung erfassen", save)
    supplier, focus = app.field(form, "Lieferant", row=0)
    reference, _ = app.field(form, "Bestellreferenz (optional)", row=1)
    ordered, _ = app.order_date_field(form, 2)
    wrapper = ttk.Frame(form)
    wrapper.grid(row=6, columnspan=2, sticky="ew", pady=(8, 0))
    canvas = tk.Canvas(wrapper, bg=theme.paper, width=445, height=min(252, 36 + len(rows) * 33),
                       highlightthickness=0)
    scroll = ttk.Scrollbar(wrapper, orient="vertical", command=canvas.yview)
    scroll.pack(side="right", fill="y")
    canvas.pack(side="left", fill="both", expand=True)
    canvas.configure(yscrollcommand=scroll.set)
    grid = tk.Frame(canvas, bg=theme.paper, padx=7, pady=4)
    grid.grid_columnconfigure(0, weight=1)
    slot = canvas.create_window(0, 0, window=grid, anchor="nw")
    canvas.bind("<Configure>", lambda event: canvas.itemconfigure(slot, width=event.width))
    grid.bind("<Configure>", lambda _: canvas.configure(scrollregion=canvas.bbox("all")))
    app.text(grid, "Artikel auswählen", 10, "bold", theme.paper).grid(row=0, column=0, sticky="w")
    app.text(grid, "Bestellmenge", 10, "bold", theme.paper).grid(row=0, column=1, padx=4)
    for index, (variant_id, caption, proposed) in enumerate(rows, 1):
        selected = tk.BooleanVar(value=len(rows) == 1)
        amount = tk.StringVar(value=str(proposed))
        choice = tk.Checkbutton(grid, text=caption, variable=selected, bg=theme.paper,
                                anchor="w", wraplength=300)
        choice.grid(row=index, column=0, sticky="ew", pady=2)
        field = ttk.Entry(grid, textvariable=amount, width=9)
        field.grid(row=index, column=1)
        for widget in (choice, field):
            widget.bind("<MouseWheel>", lambda event: canvas.yview_scroll(-int(event.delta / 120), "units"))
        entries.append((variant_id, caption, selected, amount))
    app.open_dialog(window, focus)
