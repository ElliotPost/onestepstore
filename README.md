# One Step Store

A small offline stock and ordering program for a local shop computer.

- **Add / manage** tab: the owner adds a product (name, quantity, optional picture),
  restocks, edits or deletes it.
- **Products** tab: a customer picks products and amounts, then presses
  **Confirm order**. The ordered amounts are subtracted and saved.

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
