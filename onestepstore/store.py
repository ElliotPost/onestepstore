"""Saving products and doing the stock math. No window code in here."""

import os
import re
import sqlite3
import sys
import uuid
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageOps

MAX_QUANTITY = 1_000_000
IMAGE_SIZE = (600, 600)
MAX_PRICE_CENTS = 100_000_000
CURRENCY = "₹"
OWNER_PIN = "1202"


class StoreError(Exception):
    """A problem that can be shown to the person using the program."""


@dataclass(frozen=True)
class Product:
    id: int
    name: str
    quantity: int
    image: Path | None
    price_cents: int


def default_data_dir() -> Path:
    """A per-user folder, so replacing the program never deletes the stock."""
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA") or Path.home())
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    return base / "OneStepStore"


def parse_quantity(text) -> int:
    text = str(text).strip()
    if not (text.isascii() and text.isdigit()):
        raise StoreError("Quantity must be a whole number, like 0, 5 or 120.")
    value = int(text)
    if value > MAX_QUANTITY:
        raise StoreError(f"Quantity can be at most {MAX_QUANTITY:,}.")
    return value


def parse_price(text) -> int:
    """Turn "2", "2.5" or "2,50" into whole cents, so totals are always exact."""
    match = re.fullmatch(r"([0-9]+)(?:[.,]([0-9]{1,2}))?", str(text).strip())
    if not match:
        raise StoreError("Price must be a number, like 2, 1.5 or 0.75.")
    cents = int(match[1]) * 100 + int((match[2] or "").ljust(2, "0"))
    if cents > MAX_PRICE_CENTS:
        raise StoreError(f"Price can be at most {format_price(MAX_PRICE_CENTS)}.")
    return cents


def format_price(cents: int) -> str:
    rupees = str(cents // 100)
    head, tail = rupees[:-3], rupees[-3:]
    if head:  # Indian grouping: 12,34,567
        head = re.sub(r"(?<=[0-9])(?=(?:[0-9]{2})+$)", ",", head)
        rupees = f"{head},{tail}"
    return f"{CURRENCY}{rupees}.{cents % 100:02d}"


class Store:
    def __init__(self, data_dir: Path | str | None = None):
        self.data_dir = Path(data_dir) if data_dir else default_data_dir()
        self.image_dir = self.data_dir / "images"
        self.image_dir.mkdir(parents=True, exist_ok=True)
        self.db_path = self.data_dir / "store.db"
        with closing(self._connect()) as db, db:
            db.execute(
                """CREATE TABLE IF NOT EXISTS products (
                       id       INTEGER PRIMARY KEY AUTOINCREMENT,
                       name     TEXT NOT NULL,
                       quantity INTEGER NOT NULL CHECK (quantity >= 0),
                       image    TEXT
                   )"""
            )
            columns = [row[1] for row in db.execute("PRAGMA table_info(products)")]
            if "price_cents" not in columns:  # data saved before prices existed
                db.execute(
                    "ALTER TABLE products ADD COLUMN price_cents INTEGER NOT NULL DEFAULT 0"
                )

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.db_path)

    def _product(self, row) -> Product:
        pid, name, quantity, image, price_cents = row
        image = self.image_dir / image if image else None
        return Product(pid, name, quantity, image, price_cents)

    def products(self) -> list[Product]:
        with closing(self._connect()) as db:
            rows = db.execute(
                "SELECT id, name, quantity, image, price_cents FROM products "
                "ORDER BY name COLLATE NOCASE, id"
            ).fetchall()
        return [self._product(row) for row in rows]

    def add_product(self, name: str, quantity, price, image_path=None) -> int:
        name = self._clean_name(name)
        quantity = parse_quantity(quantity)
        price_cents = parse_price(price)
        image = self._save_image(image_path) if image_path else None
        with closing(self._connect()) as db, db:
            return db.execute(
                "INSERT INTO products (name, quantity, image, price_cents) VALUES (?, ?, ?, ?)",
                (name, quantity, image, price_cents),
            ).lastrowid

    def update_product(
        self, product_id: int, name: str, quantity, price, image_path=None
    ) -> None:
        """Change a product. The old picture is kept unless a new one is given."""
        name = self._clean_name(name)
        quantity = parse_quantity(quantity)
        price_cents = parse_price(price)
        old_image = self._image_name(product_id)
        new_image = self._save_image(image_path) if image_path else old_image
        with closing(self._connect()) as db, db:
            db.execute(
                "UPDATE products SET name = ?, quantity = ?, image = ?, price_cents = ? "
                "WHERE id = ?",
                (name, quantity, new_image, price_cents, product_id),
            )
        if new_image != old_image:
            self._delete_image(old_image)

    def delete_product(self, product_id: int) -> None:
        image = self._image_name(product_id)
        with closing(self._connect()) as db, db:
            db.execute("DELETE FROM products WHERE id = ?", (product_id,))
        self._delete_image(image)

    def checkout(self, order: dict[int, int]) -> int:
        """Subtract an order ({product id: how many}) from stock.

        Returns the order total in cents.
        All or nothing: if any item is short, no quantity changes.
        """
        if not order:
            raise StoreError("Nothing is selected.")
        if any(amount <= 0 for amount in order.values()):
            raise StoreError("Each amount must be at least 1.")
        total = 0
        with closing(self._connect()) as db, db:  # "with db" rolls back on error
            for product_id, amount in order.items():
                changed = db.execute(
                    "UPDATE products SET quantity = quantity - ? WHERE id = ? AND quantity >= ?",
                    (amount, product_id, amount),
                ).rowcount
                if not changed:
                    row = db.execute(
                        "SELECT name, quantity FROM products WHERE id = ?", (product_id,)
                    ).fetchone()
                    if row is None:
                        raise StoreError("A selected product no longer exists.")
                    raise StoreError(f"Only {row[1]} of {row[0]} left.")
                (price_cents,) = db.execute(
                    "SELECT price_cents FROM products WHERE id = ?", (product_id,)
                ).fetchone()
                total += price_cents * amount
        return total

    @staticmethod
    def _clean_name(name: str) -> str:
        name = " ".join(name.split())
        if not name:
            raise StoreError("Please type a product name.")
        if len(name) > 80:
            raise StoreError("Product name can be at most 80 characters.")
        return name

    def _image_name(self, product_id: int) -> str | None:
        with closing(self._connect()) as db:
            row = db.execute("SELECT image FROM products WHERE id = ?", (product_id,)).fetchone()
        if row is None:
            raise StoreError("That product no longer exists.")
        return row[0]

    def _save_image(self, source) -> str:
        """Keep our own small copy, so moving the original file breaks nothing."""
        filename = f"{uuid.uuid4().hex}.png"
        try:
            with Image.open(source) as original:
                picture = ImageOps.exif_transpose(original).convert("RGBA")
            picture.thumbnail(IMAGE_SIZE)
            picture.save(self.image_dir / filename)
        except (OSError, ValueError, Image.DecompressionBombError) as error:
            raise StoreError("That file could not be opened as a picture.") from error
        return filename

    def _delete_image(self, filename: str | None) -> None:
        if filename:
            (self.image_dir / filename).unlink(missing_ok=True)
