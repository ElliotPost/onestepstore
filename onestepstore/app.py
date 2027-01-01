"""The window: a Shop page for customers and a PIN-protected Owner page."""

import sys
from pathlib import Path

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QIntValidator, QPainter, QPainterPath, QPalette, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QButtonGroup, QDialog, QFileDialog, QFrame, QGridLayout,
    QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMainWindow, QMessageBox, QPushButton,
    QScrollArea, QStackedWidget, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from .store import CURRENCY, OWNER_PIN, Store, StoreError, format_price
from .theme import STYLE

CARD_WIDTH = 232
CARD_GAP = 16
PICTURE = (200, 150)
IMAGE_FILTER = "Pictures (*.png *.jpg *.jpeg *.gif *.bmp *.webp);;All files (*)"


def label(text="", name=None, wrap=False):
    widget = QLabel()
    widget.setTextFormat(Qt.PlainText)  # product names are never read as HTML
    widget.setText(text)
    widget.setWordWrap(wrap)
    if name:
        widget.setObjectName(name)
    return widget


def button(text, clicked, name=None):
    widget = QPushButton(text)
    widget.setCursor(Qt.PointingHandCursor)
    widget.setAutoDefault(False)
    widget.clicked.connect(lambda _checked=False: clicked())
    if name:
        widget.setObjectName(name)
    return widget


def panel(name="panel", margin=20, spacing=10):
    frame = QFrame()
    frame.setObjectName(name)
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(margin, margin, margin, margin)
    layout.setSpacing(spacing)
    return frame, layout


def scroll_area(body):
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    body.setObjectName("page")
    area.setWidget(body)
    return area


def clear_layout(layout):
    while layout.count():
        item = layout.takeAt(0)
        if item.widget():
            item.widget().hide()
            item.widget().deleteLater()


def rounded_picture(path: Path | None) -> QPixmap:
    result = QPixmap(*PICTURE)
    result.fill(Qt.transparent)
    painter = QPainter(result)
    painter.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
    shape = QPainterPath()
    shape.addRoundedRect(QRectF(0, 0, *PICTURE), 12, 12)
    painter.setClipPath(shape)
    painter.fillRect(result.rect(), QColor("#eef0f6"))
    source = QPixmap(str(path)) if path else QPixmap()
    if source.isNull():
        painter.setPen(QColor("#8a90a2"))
        painter.drawText(result.rect(), Qt.AlignCenter, "No picture")
    else:
        source = source.scaled(*PICTURE, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        painter.drawPixmap(
            (PICTURE[0] - source.width()) // 2, (PICTURE[1] - source.height()) // 2, source
        )
    painter.end()
    return result


class PinDialog(QDialog):
    """A number pad that works with a finger, a mouse or the keyboard."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Owner PIN")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(12)
        layout.addWidget(label("Enter owner PIN", "heading"), alignment=Qt.AlignCenter)
        self.field = QLineEdit()
        self.field.setEchoMode(QLineEdit.Password)
        self.field.setMaxLength(len(OWNER_PIN))
        self.field.setAlignment(Qt.AlignCenter)
        self.field.setObjectName("pin")
        self.field.textChanged.connect(self._check)
        layout.addWidget(self.field)
        self.message = label(" ", "error")
        layout.addWidget(self.message, alignment=Qt.AlignCenter)
        pad = QGridLayout()
        pad.setSpacing(8)
        for index, key in enumerate("123456789"):
            pad.addWidget(self._key(key), index // 3, index % 3)
        pad.addWidget(button("Cancel", self.reject, "key"), 3, 0)
        pad.addWidget(self._key("0"), 3, 1)
        pad.addWidget(button("⌫", self.field.backspace, "key"), 3, 2)
        layout.addLayout(pad)
        self.field.setFocus()

    def _key(self, digit):
        widget = button(digit, lambda: self.field.insert(digit), "key")
        widget.setFocusPolicy(Qt.NoFocus)
        return widget

    def _check(self, text):
        if text == OWNER_PIN:
            self.accept()
        elif len(text) == len(OWNER_PIN):
            self.field.clear()
            self.message.setText("Wrong PIN, try again.")
        elif text:
            self.message.setText(" ")


class StoreApp(QMainWindow):
    def __init__(self, store: Store):
        super().__init__()
        self.store = store
        self.products = {}
        self.cart: dict[int, int] = {}
        self.cards: dict[int, tuple] = {}
        self.columns = 0
        self.editing: int | None = None
        self.picture_path: str | None = None

        self.setWindowTitle("One Step Store")
        self.resize(1200, 760)
        self.setMinimumSize(960, 640)

        root = QWidget()
        root.setObjectName("page")
        layout = QVBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self._build_header())
        self.pages = QStackedWidget()
        self.pages.addWidget(self._build_shop())
        self.pages.addWidget(self._build_owner())
        layout.addWidget(self.pages)
        self.setCentralWidget(root)
        self.refresh()

    # ---------- dialogs ----------

    def _message(self, title, text, buttons):
        box = QMessageBox(self)
        box.setWindowTitle(title)
        box.setTextFormat(Qt.PlainText)
        box.setText(text)
        box.setStandardButtons(buttons)
        return box.exec()

    def notify(self, title, text):
        self._message(title, text, QMessageBox.Ok)

    def ask(self, title, text) -> bool:
        return self._message(title, text, QMessageBox.Yes | QMessageBox.No) == QMessageBox.Yes

    def ask_pin(self) -> bool:
        return PinDialog(self).exec() == QDialog.Accepted

    # ---------- header and page switching ----------

    def _build_header(self):
        header = QFrame()
        header.setObjectName("header")
        row = QHBoxLayout(header)
        row.setContentsMargins(24, 12, 24, 12)
        row.addWidget(label("One Step Store", "brand"))
        row.addStretch()
        group = QButtonGroup(self)
        self.shop_button = button("Shop", self.show_shop, "nav")
        self.owner_button = button("🔒 Owner", self.show_owner, "nav")
        for nav in (self.shop_button, self.owner_button):
            nav.setCheckable(True)
            group.addButton(nav)
            row.addWidget(nav)
        self.shop_button.setChecked(True)
        return header

    def show_shop(self):
        """Leaving the owner page locks it again."""
        self.reset_form()
        self.pages.setCurrentIndex(0)
        self.shop_button.setChecked(True)

    def show_owner(self):
        if self.pages.currentIndex() != 1:
            if not self.ask_pin():
                self.shop_button.setChecked(True)
                return
            self.pages.setCurrentIndex(1)
        self.owner_button.setChecked(True)

    # ---------- Shop page (customers) ----------

    def _build_shop(self):
        page = QWidget()
        row = QHBoxLayout(page)
        row.setContentsMargins(8, 8, 20, 20)
        row.setSpacing(12)

        body = QWidget()
        self.grid = QGridLayout(body)
        self.grid.setContentsMargins(12, 12, 12, 12)
        self.grid.setSpacing(CARD_GAP)
        self.grid.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self.grid_scroll = scroll_area(body)
        row.addWidget(self.grid_scroll, 1)

        side, layout = panel()
        side.setFixedWidth(340)
        layout.addWidget(label("Your order", "heading"))
        lines = QWidget()
        lines.setObjectName("plain")
        self.order_lines = QVBoxLayout(lines)
        self.order_lines.setContentsMargins(0, 0, 0, 0)
        self.order_lines.setSpacing(8)
        self.order_lines.setAlignment(Qt.AlignTop)
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        area.setWidget(lines)
        layout.addWidget(area, 1)

        totals = QHBoxLayout()
        self.count_label = label(name="muted")
        self.total_label = label(name="total")
        totals.addWidget(self.count_label, alignment=Qt.AlignBottom)
        totals.addStretch()
        totals.addWidget(self.total_label)
        layout.addLayout(totals)
        self.confirm_button = button("Confirm order", self.confirm_order, "primary")
        layout.addWidget(self.confirm_button)
        self.clear_button = button("Clear", self.clear_cart, "quiet")
        layout.addWidget(self.clear_button)
        row.addWidget(side)
        return page

    def _column_count(self):
        # Leave room for the margins and the scrollbar.
        return max(1, (self.grid_scroll.width() - 36 + CARD_GAP) // (CARD_WIDTH + CARD_GAP))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._reflow()

    def showEvent(self, event):
        super().showEvent(event)
        self.centralWidget().layout().activate()
        self._reflow()

    def _reflow(self):
        if self._column_count() != self.columns:
            self._draw_cards()

    def _draw_cards(self):
        clear_layout(self.grid)
        self.cards = {}
        self.columns = self._column_count()
        if not self.products:
            self.grid.addWidget(label("No products yet. The owner can add some.", "muted"), 0, 0)
        for index, product in enumerate(self.products.values()):
            self.grid.addWidget(self._card(product), index // self.columns, index % self.columns)
        self._update_amounts()

    def _card(self, product):
        card, layout = panel("card", margin=15, spacing=8)
        card.setFixedWidth(CARD_WIDTH)
        picture = QLabel()
        picture.setPixmap(rounded_picture(product.image))
        layout.addWidget(picture, alignment=Qt.AlignCenter)
        layout.addWidget(label(product.name, "name", wrap=True))
        layout.addWidget(label(format_price(product.price_cents), "price"))
        left = label()
        layout.addWidget(left)
        layout.addStretch()

        row = QHBoxLayout()
        minus = button("−", lambda: self.change(product.id, -1), "step")
        entry = QLineEdit()
        entry.setValidator(QIntValidator(0, 9_999_999, entry))
        entry.setAlignment(Qt.AlignCenter)
        entry.textEdited.connect(lambda text: self.typed_amount(product.id, text))
        entry.editingFinished.connect(self._update_amounts)
        plus = button("+", lambda: self.change(product.id, 1), "step")
        for widget in (minus, entry, plus):
            row.addWidget(widget)
        layout.addLayout(row)
        self.cards[product.id] = (left, minus, entry, plus)
        return card

    def change(self, product_id: int, step: int):
        self.set_amount(product_id, self.cart.get(product_id, 0) + step)

    def typed_amount(self, product_id: int, text: str):
        digits = "".join(c for c in text if c in "0123456789")
        self.set_amount(product_id, int(digits or 0), typing=not digits)

    def set_amount(self, product_id: int, amount: int, typing=False):
        amount = max(0, min(amount, self.products[product_id].quantity))
        if amount:
            self.cart[product_id] = amount
        else:
            self.cart.pop(product_id, None)
        self._update_amounts(keep_empty=product_id if typing else None)

    def clear_cart(self):
        self.cart.clear()
        self._update_amounts()

    def cart_total(self) -> int:
        return sum(self.products[p].price_cents * n for p, n in self.cart.items())

    def _update_amounts(self, keep_empty=None):
        for product_id, (left, minus, entry, plus) in self.cards.items():
            stock = self.products[product_id].quantity
            chosen = self.cart.get(product_id, 0)
            remaining = stock - chosen
            state = "out" if not stock else "low" if remaining <= 5 else "ok"
            left.setText(f"{remaining} left" if stock else "Sold out")
            if left.objectName() != state:
                left.setObjectName(state)
                left.style().unpolish(left)
                left.style().polish(left)
            if product_id != keep_empty:  # let someone erase the box and type again
                entry.setText(str(chosen))
            minus.setEnabled(chosen > 0)
            plus.setEnabled(chosen < stock)
            entry.setEnabled(stock > 0)
        self._draw_order()

    def _draw_order(self):
        clear_layout(self.order_lines)
        if not self.cart:
            self.order_lines.addWidget(label("Tap + to add something.", "muted"))
        for product_id, chosen in self.cart.items():
            product = self.products[product_id]
            line, layout = panel("line", margin=12, spacing=4)
            top = QHBoxLayout()
            top.addWidget(label(product.name, "name", wrap=True), 1)
            top.addWidget(label(format_price(product.price_cents * chosen), "name"),
                          alignment=Qt.AlignTop)
            layout.addLayout(top)
            detail = (f"{chosen} × {format_price(product.price_cents)}  ·  "
                      f"{product.quantity - chosen} left after")
            layout.addWidget(label(detail, "muted"))
            self.order_lines.addWidget(line)
        count = sum(self.cart.values())
        self.count_label.setText(f"{count} item{'' if count == 1 else 's'}")
        self.total_label.setText(format_price(self.cart_total()))
        self.confirm_button.setEnabled(bool(self.cart))
        self.clear_button.setEnabled(bool(self.cart))

    def confirm_order(self):
        if not self.cart:
            return
        lines = "\n".join(
            f"{n} × {self.products[p].name}  —  {format_price(self.products[p].price_cents * n)}"
            for p, n in self.cart.items()
        )
        total = format_price(self.cart_total())
        if not self.ask("Confirm order", f"{lines}\n\nTotal: {total}\n\nConfirm this order?"):
            return
        try:
            paid = self.store.checkout(self.cart)
        except StoreError as error:
            self.notify("Order not saved", str(error))
            self.refresh()
            return
        self.cart.clear()
        self.refresh()
        self.notify("Thank you", f"Order confirmed. Total: {format_price(paid)}")

    # ---------- Owner page ----------

    def _build_owner(self):
        page = QWidget()
        row = QHBoxLayout(page)
        row.setContentsMargins(20, 20, 20, 20)
        row.setSpacing(20)

        form, layout = panel()
        form.setFixedWidth(360)
        self.form_title = label(name="heading")
        layout.addWidget(self.form_title)
        self.name_field, self.quantity_field, self.price_field = (QLineEdit() for _ in range(3))
        for text, field in (("Product name", self.name_field),
                            ("Quantity in stock", self.quantity_field),
                            (f"Price each ({CURRENCY})", self.price_field)):
            layout.addWidget(label(text, "muted"))
            layout.addWidget(field)
            field.returnPressed.connect(self.save_product)
        layout.addWidget(button("Choose picture (optional)", self.choose_picture))
        self.picture_label = label(name="muted", wrap=True)
        layout.addWidget(self.picture_label)
        layout.addStretch()
        self.save_button = button("", self.save_product, "primary")
        layout.addWidget(self.save_button)
        layout.addWidget(button("Cancel / clear", self.reset_form, "quiet"))
        row.addWidget(form)

        right, layout = panel()
        layout.addWidget(label("Your products", "heading"))
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["Product", "In stock", "Price"])
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(44)
        header = self.table.horizontalHeader()
        header.setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        header.setDefaultSectionSize(120)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setShowGrid(False)
        self.table.cellDoubleClicked.connect(lambda *_: self.edit_selected())
        layout.addWidget(self.table)
        buttons = QHBoxLayout()
        buttons.addWidget(button("Edit / restock", self.edit_selected))
        buttons.addWidget(button("Delete", self.delete_selected, "danger"))
        buttons.addStretch()
        layout.addLayout(buttons)
        row.addWidget(right, 1)
        self.reset_form()
        return page

    def choose_picture(self):
        path, _ = QFileDialog.getOpenFileName(self, "Choose a picture", "", IMAGE_FILTER)
        if path:
            self.picture_path = path
            self.picture_label.setText(Path(path).name)

    def reset_form(self):
        self.editing = None
        self.picture_path = None
        for field in (self.name_field, self.quantity_field, self.price_field):
            field.clear()
        self.picture_label.setText("No picture chosen")
        self.form_title.setText("Add a product")
        self.save_button.setText("Add product")

    def save_product(self):
        values = (self.name_field.text(), self.quantity_field.text(),
                  self.price_field.text(), self.picture_path)
        adding = self.editing is None
        try:
            if adding:
                self.store.add_product(*values)
            else:
                self.store.update_product(self.editing, *values)
        except StoreError as error:
            self.notify("Check the product", str(error))
            return
        self.reset_form()
        self.refresh()
        if adding:  # editing stays here, so several can be restocked in a row
            self.show_shop()

    def _selected(self):
        rows = self.table.selectionModel().selectedRows()
        if not rows:
            self.notify("Pick a product", "Click a product in the list first.")
            return None
        return self.products[self.table.item(rows[0].row(), 0).data(Qt.UserRole)]

    def edit_selected(self):
        product = self._selected()
        if product:
            self.reset_form()
            self.editing = product.id
            self.name_field.setText(product.name)
            self.quantity_field.setText(str(product.quantity))
            self.price_field.setText(f"{product.price_cents // 100}.{product.price_cents % 100:02d}")
            self.picture_label.setText(
                "Keeping current picture" if product.image else "No picture chosen"
            )
            self.form_title.setText("Edit product")
            self.save_button.setText("Save changes")
            self.name_field.setFocus()

    def delete_selected(self):
        product = self._selected()
        if product and self.ask(
            "Delete product", f"Delete “{product.name}”? This cannot be undone."
        ):
            self.store.delete_product(product.id)
            if self.editing == product.id:
                self.reset_form()
            self.refresh()

    # ---------- shared ----------

    def refresh(self):
        """Reload from disk and redraw both pages."""
        self.products = {p.id: p for p in self.store.products()}
        self.cart = {
            p: min(n, self.products[p].quantity)
            for p, n in self.cart.items()
            if p in self.products and self.products[p].quantity
        }
        self._draw_cards()
        self.table.setRowCount(len(self.products))
        for row, product in enumerate(self.products.values()):
            cells = (product.name, str(product.quantity), format_price(product.price_cents))
            for column, text in enumerate(cells):
                item = QTableWidgetItem(text)
                if column == 0:
                    item.setData(Qt.UserRole, product.id)
                self.table.setItem(row, column, item)
        self.table.clearSelection()


def apply_theme(app: QApplication):
    app.setStyle("Fusion")
    palette = QPalette()  # set every colour, so Windows dark mode can't mix in
    for role, colour in (
        (QPalette.Window, "#f5f6fa"), (QPalette.Base, "#ffffff"), (QPalette.Button, "#ffffff"),
        (QPalette.Text, "#1c2033"), (QPalette.WindowText, "#1c2033"),
        (QPalette.ButtonText, "#1c2033"), (QPalette.Highlight, "#4f46e5"),
        (QPalette.HighlightedText, "#ffffff"), (QPalette.PlaceholderText, "#8a90a2"),
    ):
        palette.setColor(role, QColor(colour))
    app.setPalette(palette)
    app.setStyleSheet(STYLE)


def main():
    app = QApplication(sys.argv)
    apply_theme(app)
    window = StoreApp(Store())
    window.show()
    sys.exit(app.exec())
