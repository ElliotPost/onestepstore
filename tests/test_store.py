import tempfile
import unittest
from pathlib import Path

from PIL import Image

from onestepstore.store import Store, StoreError


class StoreTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.store = Store(self.folder / "data")

    def stock(self):
        return {p.name: p.quantity for p in self.store.products()}

    def test_checkout_subtracts_and_is_saved(self):
        cola = self.store.add_product("Cola", "10")
        self.store.checkout({cola: 3})
        self.store.checkout({cola: 2})
        self.assertEqual(Store(self.folder / "data").products()[0].quantity, 5)

    def test_short_stock_changes_nothing(self):
        cola = self.store.add_product("Cola", 10)
        chips = self.store.add_product("Chips", 1)
        with self.assertRaisesRegex(StoreError, "Only 1 of Chips left"):
            self.store.checkout({cola: 3, chips: 2})
        self.assertEqual(self.stock(), {"Cola": 10, "Chips": 1})

    def test_bad_input_is_rejected(self):
        for name, quantity in [("", 1), ("A", ""), ("A", "-1"), ("A", "2.5"), ("A", "²")]:
            with self.assertRaises(StoreError):
                self.store.add_product(name, quantity)
        cola = self.store.add_product("Cola", 5)
        for order in ({}, {cola: 0}, {cola: -2}, {999: 1}):
            with self.assertRaises(StoreError):
                self.store.checkout(order)
        self.assertEqual(self.stock(), {"Cola": 5})

    def test_picture_is_copied_replaced_and_deleted(self):
        source = self.folder / "photo.jpg"
        Image.new("RGB", (2000, 1000), "red").save(source)
        cola = self.store.add_product("Cola", 1, source)
        source.unlink()
        first = self.store.products()[0].image
        with Image.open(first) as copy:
            self.assertEqual(copy.size, (600, 300))
        self.store.update_product(cola, "Cola", 8)
        self.assertEqual(self.store.products()[0].image, first)
        self.store.delete_product(cola)
        self.assertFalse(first.exists())

    def test_non_picture_is_rejected(self):
        source = self.folder / "notes.png"
        source.write_text("hello")
        with self.assertRaises(StoreError):
            self.store.add_product("Cola", 1, source)
        self.assertEqual(self.store.products(), [])


if __name__ == "__main__":
    unittest.main()
