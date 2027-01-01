# One Step Store

A small offline stock and ordering program for a local shop computer.

- **Shop** page: a customer picks products and amounts, sees the total, then presses
  **Confirm order**. The ordered amounts are subtracted and saved.
- **Owner** page (PIN protected): add a product (name, quantity, price, optional
  picture), restock, edit or delete it. Going back to Shop locks it again.

The PIN (`OWNER_PIN`) and currency sign (`CURRENCY`) are set near the top of
`onestepstore/store.py`.

## Running it on Windows

**Ready-made program:** on GitHub open *Actions → Build Windows program*, pick the
latest green run, and download **OneStepStore-windows**. Unzip it and double-click
`OneStepStore.exe`. Nothing else needs installing. Windows may warn that the
program is from an unknown publisher (it is not code-signed).

**From the source:** install [Python 3.10+](https://www.python.org/downloads/),
then double-click `run.bat`. The first start needs internet.

## Running it on Mac or Linux

    pip install -r requirements.txt
    python main.py

## Where the data is saved

`%APPDATA%\OneStepStore` on Windows (`~/Library/Application Support/OneStepStore`
on Mac, `~/.local/share/OneStepStore` on Linux). Copy that folder to back up.

## Tests

    python -m unittest discover
