"""Drives the real window without showing it, answering the pop-ups automatically."""

import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from onestepstore.app import PinDialog, StoreApp, apply_theme
from onestepstore.store import Store


class AppTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.qt = QApplication.instance() or QApplication([])
        apply_theme(cls.qt)

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.store = Store(Path(folder.name))
        self.window = StoreApp(self.store)
        self.addCleanup(self.window.close)
        self.window.ask = lambda title, text: True
        self.window.notify = lambda title, text: None
        self.window.ask_pin = lambda: True

    def add(self, name, quantity, price):
        self.window.show_owner()
        self.window.name_field.setText(name)
        self.window.quantity_field.setText(quantity)
        self.window.price_field.setText(price)
        self.window.save_product()

    def test_pin(self):
        dialog = PinDialog()
        dialog.field.insert("0000")
        self.assertEqual(dialog.result(), 0)
        self.assertEqual(dialog.field.text(), "")
        dialog.field.insert("1202")
        self.assertEqual(dialog.result(), PinDialog.Accepted)

    def test_owner_page_stays_locked_without_pin(self):
        self.window.ask_pin = lambda: False
        self.window.show_owner()
        self.assertEqual(self.window.pages.currentIndex(), 0)

    def test_add_then_order(self):
        self.add("Cola", "10", "1.25")
        self.assertEqual(self.window.pages.currentIndex(), 0)
        (product,) = self.window.products
        self.window.change(product, 1)
        self.window.typed_amount(product, "99")
        self.assertEqual(self.window.cart, {product: 10})
        self.window.typed_amount(product, "")
        self.assertEqual(self.window.cart, {})
        self.window.typed_amount(product, "4")
        self.assertEqual(self.window.total_label.text(), "$5.00")
        self.window.confirm_order()
        self.assertEqual(self.store.products()[0].quantity, 6)
        self.assertEqual(self.window.cart, {})


if __name__ == "__main__":
    unittest.main()
