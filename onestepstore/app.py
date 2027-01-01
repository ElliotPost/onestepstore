"""The window: a Products tab for customers and a Manage tab for the owner."""

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from PIL import Image, ImageDraw, ImageTk

from .store import Store, StoreError

CARD_WIDTH = 230
PICTURE = (180, 140)
FONT = ("Segoe UI", 11)
BOLD = ("Segoe UI", 13, "bold")
IMAGE_TYPES = [("Pictures", "*.png *.jpg *.jpeg *.gif *.bmp *.webp"), ("All files", "*.*")]


class ScrollFrame(ttk.Frame):
    """A frame that scrolls up and down; put widgets inside `.body`."""

    def __init__(self, parent):
        super().__init__(parent)
        self.canvas = tk.Canvas(self, highlightthickness=0, background="#f3f4f6")
        bar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.body = ttk.Frame(self.canvas, style="Page.TFrame")
        window = self.canvas.create_window(0, 0, window=self.body, anchor="nw")
        self.body.bind(
            "<Configure>",
            lambda e: self.canvas.configure(scrollregion=(0, 0, e.width, e.height)),
        )
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(window, width=e.width))
        for event in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            self.bind_all(event, self._wheel, add="+")

    def _wheel(self, event):
        if not str(event.widget).startswith(str(self)):
            return
        if self.body.winfo_height() <= self.canvas.winfo_height():
            return
        up = event.num == 4 or getattr(event, "delta", 0) > 0
        self.canvas.yview_scroll(-1 if up else 1, "units")


class StoreApp(tk.Tk):
    def __init__(self, store: Store):
        super().__init__()
        self.store = store
        self.products = {}
        self.cart: dict[int, int] = {}
        self.cards: dict[int, tuple] = {}
        self.columns = 0
        self.editing: int | None = None
        self.picture_path: str | None = None
        self._pictures = {}

        self.title("One Step Store")
        self.geometry("1100x720")
        self.minsize(900, 600)
        self._style()

        self.tabs = ttk.Notebook(self)
        self.tabs.pack(fill="both", expand=True)
        self.shop_tab = ttk.Frame(self.tabs)
        self.manage_tab = ttk.Frame(self.tabs, padding=20)
        self.tabs.add(self.shop_tab, text="Products")
        self.tabs.add(self.manage_tab, text="Add / manage")
        self._build_shop()
        self._build_manage()
        self.refresh()
        if not self.products:
            self.tabs.select(self.manage_tab)

    def _style(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        self.option_add("*Font", FONT)
        style.configure(".", font=FONT)
        style.configure("TNotebook.Tab", padding=(24, 10), font=BOLD)
        style.configure("TButton", padding=(12, 8))
        style.configure("Big.TButton", padding=(12, 14), font=BOLD)
        style.configure("Title.TLabel", font=BOLD)
        style.configure("Page.TFrame", background="#f3f4f6")
        style.configure("Page.TLabel", background="#f3f4f6")
        style.configure("Treeview", rowheight=30)

    # ---------- Products tab (customers) ----------

    def _build_shop(self):
        side = ttk.Frame(self.shop_tab, padding=16, width=320)
        side.pack(side="right", fill="y")
        side.pack_propagate(False)
        ttk.Label(side, text="Your order", style="Title.TLabel").pack(anchor="w")

        # Buttons are packed first so a long order can never push them off screen.
        ttk.Button(side, text="Clear", command=self.clear_cart).pack(side="bottom", fill="x")
        self.confirm_button = ttk.Button(
            side, text="Confirm order", style="Big.TButton", command=self.confirm_order
        )
        self.confirm_button.pack(side="bottom", fill="x", pady=8)
        self.total_label = ttk.Label(side, style="Title.TLabel")
        self.total_label.pack(side="bottom", anchor="w")

        self.summary = ttk.Treeview(side, columns=("qty", "left"), selectmode="none")
        self.summary.heading("#0", text="Product", anchor="w")
        self.summary.heading("qty", text="Qty")
        self.summary.heading("left", text="Left after")
        self.summary.column("#0", width=140)
        self.summary.column("qty", width=50, anchor="center")
        self.summary.column("left", width=90, anchor="center")
        self.summary.pack(fill="both", expand=True, pady=10)

        self.grid_area = ScrollFrame(self.shop_tab)
        self.grid_area.pack(side="left", fill="both", expand=True)
        self.grid_area.canvas.bind("<Configure>", self._on_resize, add="+")

    def _on_resize(self, event):
        if max(1, event.width // CARD_WIDTH) != self.columns:
            self._draw_cards()

    def _picture(self, path: Path | None):
        if path not in self._pictures:
            canvas = Image.new("RGB", PICTURE, "#e5e7eb")
            try:
                if path is None:
                    raise OSError
                with Image.open(path) as source:
                    picture = source.convert("RGBA")
                picture.thumbnail(PICTURE)
                offset = ((PICTURE[0] - picture.width) // 2, (PICTURE[1] - picture.height) // 2)
                canvas.paste(picture, offset, picture)
            except OSError:
                ImageDraw.Draw(canvas).text(
                    (PICTURE[0] / 2, PICTURE[1] / 2), "No picture", fill="#6b7280", anchor="mm"
                )
            self._pictures[path] = ImageTk.PhotoImage(canvas)
        return self._pictures[path]

    def _draw_cards(self):
        body = self.grid_area.body
        for child in body.winfo_children():
            child.destroy()
        self.cards = {}
        self.columns = max(1, self.grid_area.canvas.winfo_width() // CARD_WIDTH)
        if not self.products:
            ttk.Label(
                body, text="No products yet. Add one in the “Add / manage” tab.", style="Page.TLabel"
            ).grid(padx=24, pady=24)
            return
        for index, product in enumerate(self.products.values()):
            card = ttk.Frame(body, padding=12, relief="solid", borderwidth=1)
            card.grid(row=index // self.columns, column=index % self.columns,
                      padx=8, pady=8, sticky="nsew")
            ttk.Label(card, image=self._picture(product.image)).pack()
            ttk.Label(card, text=product.name, style="Title.TLabel",
                      wraplength=PICTURE[0], justify="center").pack(pady=(8, 0))
            left = ttk.Label(card)
            left.pack(pady=(2, 8))

            row = ttk.Frame(card)
            row.pack(side="bottom")
            minus = ttk.Button(row, text="−", width=3,
                               command=lambda p=product.id: self.change(p, -1))
            amount = tk.StringVar()
            entry = ttk.Entry(row, textvariable=amount, width=5, justify="center", font=BOLD)
            plus = ttk.Button(row, text="+", width=3,
                              command=lambda p=product.id: self.change(p, 1))
            for widget in (minus, entry, plus):
                widget.pack(side="left", padx=3)
            for event in ("<Return>", "<FocusOut>"):
                entry.bind(event, lambda e, p=product.id: self.typed_amount(p))
            self.cards[product.id] = (left, minus, entry, plus, amount)
        self._update_amounts()

    def change(self, product_id: int, step: int):
        self.set_amount(product_id, self.cart.get(product_id, 0) + step)

    def typed_amount(self, product_id: int):
        if product_id not in self.cards:
            return
        text = self.cards[product_id][4].get().strip()
        try:
            amount = int(text or 0)
        except ValueError:
            amount = self.cart.get(product_id, 0)
        self.set_amount(product_id, amount)

    def set_amount(self, product_id: int, amount: int):
        amount = max(0, min(amount, self.products[product_id].quantity))
        if amount:
            self.cart[product_id] = amount
        else:
            self.cart.pop(product_id, None)
        self._update_amounts()

    def clear_cart(self):
        self.cart.clear()
        self._update_amounts()

    def _update_amounts(self):
        for product_id, (left, minus, entry, plus, amount) in self.cards.items():
            stock = self.products[product_id].quantity
            chosen = self.cart.get(product_id, 0)
            left.configure(
                text=f"{stock - chosen} left" if stock else "Sold out",
                foreground="#b91c1c" if stock == 0 else "#15803d",
            )
            amount.set(str(chosen))
            minus.state(["!disabled" if chosen else "disabled"])
            plus.state(["!disabled" if chosen < stock else "disabled"])
            entry.state(["!disabled" if stock else "disabled"])
        self.summary.delete(*self.summary.get_children())
        for product_id, chosen in self.cart.items():
            product = self.products[product_id]
            self.summary.insert("", "end", text=product.name,
                                values=(chosen, product.quantity - chosen))
        self.total_label.configure(text=f"Total items: {sum(self.cart.values())}")
        self.confirm_button.state(["!disabled" if self.cart else "disabled"])

    def confirm_order(self):
        focused = self.focus_get()  # count a number that was typed but not yet entered
        for product_id, card in list(self.cards.items()):
            if card[2] is focused:
                self.typed_amount(product_id)
        if not self.cart:
            return
        lines = "\n".join(f"{n} × {self.products[p].name}" for p, n in self.cart.items())
        if not messagebox.askyesno("Confirm order", f"{lines}\n\nConfirm this order?", parent=self):
            return
        try:
            self.store.checkout(self.cart)
        except StoreError as error:
            messagebox.showerror("Order not saved", str(error), parent=self)
            self.refresh()
            return
        self.cart.clear()
        self.refresh()
        messagebox.showinfo("Thank you", "Order confirmed.", parent=self)

    # ---------- Manage tab (owner) ----------

    def _build_manage(self):
        form = ttk.Frame(self.manage_tab, width=340)
        form.pack(side="left", fill="y", padx=(0, 24))
        self.form_title = ttk.Label(form, style="Title.TLabel")
        self.form_title.pack(anchor="w", pady=(0, 12))

        self.name_var, self.quantity_var = tk.StringVar(), tk.StringVar()
        ttk.Label(form, text="Product name").pack(anchor="w")
        self.name_entry = ttk.Entry(form, textvariable=self.name_var, width=32)
        self.name_entry.pack(fill="x", pady=(2, 12))
        ttk.Label(form, text="Quantity in stock").pack(anchor="w")
        quantity_entry = ttk.Entry(form, textvariable=self.quantity_var)
        quantity_entry.pack(fill="x", pady=(2, 12))
        for entry in (self.name_entry, quantity_entry):
            entry.bind("<Return>", lambda e: self.save_product())

        ttk.Button(form, text="Choose picture (optional)", command=self.choose_picture).pack(fill="x")
        self.picture_label = ttk.Label(form, wraplength=320)
        self.picture_label.pack(anchor="w", pady=(4, 16))
        self.save_button = ttk.Button(form, style="Big.TButton", command=self.save_product)
        self.save_button.pack(fill="x")
        ttk.Button(form, text="Cancel / clear", command=self.reset_form).pack(fill="x", pady=8)

        right = ttk.Frame(self.manage_tab)
        right.pack(side="left", fill="both", expand=True)
        ttk.Label(right, text="Your products", style="Title.TLabel").pack(anchor="w")
        buttons = ttk.Frame(right)
        buttons.pack(side="bottom", fill="x")
        ttk.Button(buttons, text="Edit / restock", command=self.edit_selected).pack(side="left")
        ttk.Button(buttons, text="Delete", command=self.delete_selected).pack(side="left", padx=8)
        self.table = ttk.Treeview(right, columns=("qty",), selectmode="browse")
        self.table.heading("#0", text="Product", anchor="w")
        self.table.heading("qty", text="In stock")
        self.table.column("qty", width=120, anchor="center", stretch=False)
        self.table.pack(fill="both", expand=True, pady=10)
        self.table.bind("<Double-1>", lambda e: self.edit_selected())
        self.reset_form()

    def choose_picture(self):
        path = filedialog.askopenfilename(parent=self, title="Choose a picture", filetypes=IMAGE_TYPES)
        if path:
            self.picture_path = path
            self.picture_label.configure(text=Path(path).name)

    def reset_form(self):
        self.editing = None
        self.picture_path = None
        self.name_var.set("")
        self.quantity_var.set("")
        self.picture_label.configure(text="No picture chosen")
        self.form_title.configure(text="Add a product")
        self.save_button.configure(text="Add product")

    def save_product(self):
        values = (self.name_var.get(), self.quantity_var.get(), self.picture_path)
        try:
            if self.editing is None:
                self.store.add_product(*values)
            else:
                self.store.update_product(self.editing, *values)
        except StoreError as error:
            messagebox.showerror("Check the product", str(error), parent=self)
            return
        self.reset_form()
        self.refresh()
        self.tabs.select(self.shop_tab)

    def _selected(self):
        selection = self.table.selection()
        if not selection:
            messagebox.showinfo("Pick a product", "Click a product in the list first.", parent=self)
            return None
        return self.products[int(selection[0])]

    def edit_selected(self):
        product = self._selected()
        if product:
            self.reset_form()
            self.editing = product.id
            self.name_var.set(product.name)
            self.quantity_var.set(str(product.quantity))
            self.picture_label.configure(
                text="Keeping current picture" if product.image else "No picture chosen"
            )
            self.form_title.configure(text="Edit product")
            self.save_button.configure(text="Save changes")
            self.name_entry.focus_set()

    def delete_selected(self):
        product = self._selected()
        if product and messagebox.askyesno(
            "Delete product", f"Delete “{product.name}”? This cannot be undone.",
            icon="warning", parent=self,
        ):
            self.store.delete_product(product.id)
            if self.editing == product.id:
                self.reset_form()
            self.refresh()

    # ---------- shared ----------

    def refresh(self):
        """Reload from disk and redraw both tabs."""
        self.products = {p.id: p for p in self.store.products()}
        self.cart = {
            p: min(n, self.products[p].quantity)
            for p, n in self.cart.items()
            if p in self.products and self.products[p].quantity
        }
        self._draw_cards()
        self.table.delete(*self.table.get_children())
        for product in self.products.values():
            self.table.insert("", "end", iid=str(product.id), text=product.name,
                              values=(product.quantity,))


def main():
    StoreApp(Store()).mainloop()
