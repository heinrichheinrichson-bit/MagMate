"""Native stock controls styled to match the approved MagMate design."""
import tkinter as tk
from tkinter import font, ttk


from appearance import theme


def rounded(canvas, x, y, width, height, radius, **options):
    r = min(radius, width / 2, height / 2)
    right, bottom = x + width, y + height
    return canvas.create_polygon(x, y+r, x, y, x+r, y, right-r, y, right, y, right, y+r,
                                 right, bottom-r, right, bottom, right-r, bottom, x+r, bottom,
                                 x, bottom, x, bottom-r, smooth=True, **options)


class Surface(tk.Canvas):
    def __init__(self, parent, *, background=None, fill=None, padding=8, radius=12):
        background = theme.background if background is None else background
        fill = theme.paper if fill is None else fill
        super().__init__(parent, bg=background, highlightthickness=0, borderwidth=0)
        self.inner = tk.Frame(self, bg=fill)
        slot = self.create_window(padding, padding, window=self.inner, anchor="nw")

        def resize(event):
            self.delete("frame")
            rounded(self, 1, 1, max(1, event.width-2), max(1, event.height-2), radius,
                    fill=fill, outline=theme.line, tags="frame")
            self.tag_lower("frame")
            self.itemconfigure(slot, width=max(1,event.width-2*padding), height=max(1,event.height-2*padding))
        self.bind("<Configure>", resize)


class StockTable(tk.Frame):
    """Fixed header and scrollable native canvas rows with keyboard selection."""
    weights = (24, 13, 27, 12, 9, 15)

    def __init__(self, parent, columns, sort, open_details):
        super().__init__(parent, bg=theme.paper)
        self.columns = columns
        self.sort = sort
        self.open_details = open_details
        self.records = {}
        self.current = None
        self.header = tk.Canvas(self, height=39, bg=theme.background, highlightthickness=0)
        self.header.pack(fill="x")
        row = tk.Frame(self, bg=theme.paper)
        row.pack(fill="both", expand=True)
        self.canvas = tk.Canvas(row, bg=theme.paper, highlightthickness=0, takefocus=True)
        self.canvas.pack(side="left", fill="both", expand=True)
        style = ttk.Style(self)
        style.layout("StockDesign.Vertical.TScrollbar", [("Vertical.Scrollbar.trough", {
            "sticky":"ns", "children":[("Vertical.Scrollbar.thumb", {"sticky":"nswe","expand":"1"})]})])
        style.configure("StockDesign.Vertical.TScrollbar", background=theme.scrollbar, troughcolor=theme.background,
                        bordercolor=theme.background, lightcolor=theme.scrollbar, darkcolor=theme.scrollbar, width=8)
        scroll = ttk.Scrollbar(row, orient="vertical", command=self.canvas.yview,
                               style="StockDesign.Vertical.TScrollbar")
        scroll.pack(side="right", fill="y")
        self.canvas.configure(yscrollcommand=scroll.set)
        self.normal = font.Font(self, family="Segoe UI", size=10)
        self.strong = font.Font(self, family="Segoe UI Semibold", size=10)
        self.link = font.Font(self, family="Segoe UI Semibold", size=10, underline=True)
        self.row_height = self.normal.metrics("linespace") * 2 + 13
        self.labels = {key: title for key, title, _ in columns}
        self.header.bind("<Configure>", lambda _: self.draw_header())
        self.canvas.bind("<Configure>", lambda _: self.draw_rows())
        self.header.bind("<Button-1>", self.click_header)
        self.canvas.bind("<Button-1>", self.click_row)
        self.canvas.bind("<Double-1>", lambda _: self.open_details())
        self.canvas.bind("<Return>", lambda _: self.open_details())
        self.canvas.bind("<Up>", lambda _: self.step(-1))
        self.canvas.bind("<Down>", lambda _: self.step(1))
        self.canvas.bind("<MouseWheel>", lambda e: self.canvas.yview_scroll(-int(e.delta/120), "units"))
        self.canvas.configure(yscrollincrement=self.row_height)

    def edges(self):
        width = max(1, self.canvas.winfo_width())
        result = [0]
        for share in self.weights:
            result.append(result[-1] + share*width/100)
        return result

    def draw_header(self):
        self.header.delete("all")
        edges = self.edges()
        for index, (key, _, _) in enumerate(self.columns):
            numeric = index in (3,4)
            self.header.create_text(edges[index+1]-8 if numeric else edges[index]+10, 19,
                text=self.labels[key], fill=theme.ink, font=self.strong, anchor="e" if numeric else "w")
        self.header.create_line(0,38,self.header.winfo_width(),38,fill=theme.line)

    def crop(self, title, width, face):
        if face.measure(title) <= width:
            return title
        while title and face.measure(title + "…") > width:
            title = title[:-1]
        return title + "…" if title else ""

    def draw_rows(self):
        c = self.canvas
        c.delete("row")
        edges = self.edges()
        for index,(key,(values,tag)) in enumerate(self.records.items()):
            y = index*self.row_height
            c.create_rectangle(0,y,edges[-1],y+self.row_height,
                               fill=theme.selected if key==self.current else theme.paper, outline="", tags="row")
            for column, value in enumerate(values):
                text = str(value)
                numeric = column in (3,4)
                face = self.link if column == 0 else self.strong if column == 4 else self.normal
                color = theme.warning if tag == "low" and column == 5 else theme.accent if column == 0 else theme.ink
                pos = edges[column+1]-8 if numeric else edges[column]+10
                width = edges[column+1]-edges[column]-17
                if column == 2 and " · " in text:
                    first, second = text.split(" · ", 1)
                    c.create_text(pos,y+self.row_height/2-9,anchor="w",text=self.crop(first,width,face),
                                  fill=color,font=face,tags="row")
                    c.create_text(pos,y+self.row_height/2+9,anchor="w",text=self.crop(second,width,face),
                                  fill=theme.muted,font=self.normal,tags="row")
                else:
                    c.create_text(pos,y+self.row_height/2,anchor="e" if numeric else "w",
                                  text=self.crop(text,width,face),fill=color,font=face,tags="row")
            c.create_line(0,y+self.row_height-1,edges[-1],y+self.row_height-1,fill=theme.line,tags="row")
        c.configure(scrollregion=(0,0,max(1,c.winfo_width()),len(self.records)*self.row_height))
        self.draw_header()

    def click_header(self, event):
        for index, edge in enumerate(self.edges()[1:]):
            if event.x < edge:
                self.sort(self.columns[index][0])
                return

    def click_row(self, event):
        index = int(self.canvas.canvasy(event.y)//self.row_height)
        keys = self.get_children()
        if 0 <= index < len(keys):
            self.canvas.focus_set()
            self.selection_set(keys[index])


    def step(self, delta):
        keys = self.get_children()
        if keys:
            index = keys.index(self.current) if self.current in keys else 0
            key = keys[max(0,min(len(keys)-1,index+delta))]
            self.selection_set(key)
            self.see(key)

        return "break"

    def replace(self, records):
        self.records = {key:(values,tag) for key,values,tag in records}
        if self.current not in self.records:
            self.current = None
        self.draw_rows()

    def get_children(self):
        return tuple(self.records)

    def selection(self):
        return (self.current,) if self.current else ()

    def selection_set(self, key):
        self.current = key
        self.draw_rows()
        self.event_generate("<<TreeviewSelect>>", when="tail")

    def see(self, key):
        index = self.get_children().index(key)
        top = self.canvas.canvasy(0)
        height = self.canvas.winfo_height()
        if index*self.row_height < top or (index+1)*self.row_height > top+height:
            self.canvas.yview_moveto(index/max(1,len(self.records)))

    def heading(self, key, *, text):
        self.labels[key] = text

    def item(self, key, option):
        if option != "values":
            raise ValueError(option)
        return self.records[key][0]
