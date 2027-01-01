import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from PIL import Image

from onestepstore.store import Store, StoreError, format_price, parse_price


class StoreTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.store = Store(self.folder / "data")

    def stock(self):
        return {p.name: p.quantity for p in self.store.products()}

    def test_checkout_subtracts_and_is_saved(self):
        cola = self.store.add_product("Cola", "10", "1")
        self.store.checkout({cola: 3})
        self.store.checkout({cola: 2})
        self.assertEqual(Store(self.folder / "data").products()[0].quantity, 5)

    def test_prices_are_exact_and_totalled(self):
        gum = self.store.add_product("Gum", 10, "0.10")
        milk = self.store.add_product("Milk", 10, "1,5")
        self.assertEqual(self.store.checkout({gum: 3, milk: 2}), 330)
        self.assertEqual(format_price(330), "₹3.30")
        self.assertEqual(format_price(100_000), "₹1,000.00")
        self.assertEqual(format_price(123_456_789), "₹12,34,567.89")
        self.assertEqual(parse_price("2"), 200)
        for bad in ("", "-1", "1.234", "1,000", "abc", "₹2"):
            with self.assertRaises(StoreError):
                parse_price(bad)

    def test_old_data_without_prices_still_opens(self):
        old = self.folder / "old"
        old.mkdir()
        with closing(sqlite3.connect(old / "store.db")) as db, db:
            db.execute(
                "CREATE TABLE products (id INTEGER PRIMARY KEY AUTOINCREMENT,"
                " name TEXT NOT NULL, quantity INTEGER NOT NULL, image TEXT)"
            )
            db.execute("INSERT INTO products (name, quantity) VALUES ('Cola', 4)")
        (product,) = Store(old).products()
        self.assertEqual((product.name, product.quantity, product.price_cents), ("Cola", 4, 0))

    def test_short_stock_changes_nothing(self):
        cola = self.store.add_product("Cola", 10, 1)
        chips = self.store.add_product("Chips", 1, 1)
        with self.assertRaisesRegex(StoreError, "Only 1 of Chips left"):
            self.store.checkout({cola: 3, chips: 2})
        self.assertEqual(self.stock(), {"Cola": 10, "Chips": 1})

    def test_bad_input_is_rejected(self):
        for name, quantity in [("", 1), ("A", ""), ("A", "-1"), ("A", "2.5"), ("A", "²")]:
            with self.assertRaises(StoreError):
                self.store.add_product(name, quantity, 1)
        cola = self.store.add_product("Cola", 5, 1)
        for order in ({}, {cola: 0}, {cola: -2}, {999: 1}):
            with self.assertRaises(StoreError):
                self.store.checkout(order)
        self.assertEqual(self.stock(), {"Cola": 5})

    def test_picture_is_copied_replaced_and_deleted(self):
        source = self.folder / "photo.jpg"
        Image.new("RGB", (2000, 1000), "red").save(source)
        cola = self.store.add_product("Cola", 1, 1, source)
        source.unlink()
        first = self.store.products()[0].image
        with Image.open(first) as copy:
            self.assertEqual(copy.size, (600, 300))
        self.store.update_product(cola, "Cola", 8, 1)
        self.assertEqual(self.store.products()[0].image, first)
        self.store.delete_product(cola)
        self.assertFalse(first.exists())

    def test_non_picture_is_rejected(self):
        source = self.folder / "notes.png"
        source.write_text("hello")
        with self.assertRaises(StoreError):
            self.store.add_product("Cola", 1, 1, source)
        self.assertEqual(self.store.products(), [])


if __name__ == "__main__":
    unittest.main()
