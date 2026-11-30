from pathlib import Path
import os

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
WEB = ROOT / "web"
PROCUREMENT_SOURCE = DATA / "spend_analysis_dataset.csv"
SUPPLIER_DATA = DATA / "supplier"
SUPPLIER_SOURCE = SUPPLIER_DATA / "SCMS_Delivery_History_Dataset.csv"
WORLD_DATABASE = Path(os.environ.get("BIZ_DATABASE_PATH") or DATA / "electronics.sqlite3").expanduser()


def account_document(database):
    """Keep runtime exports separate from the versioned public demo account list."""
    folder = Path(database).resolve().parent
    if folder == ROOT:
        folder = folder / '.biz-private'
    return folder / 'akun-lokal.md'
