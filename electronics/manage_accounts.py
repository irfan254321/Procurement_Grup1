"""Local account setup/recovery; usable before training models are installed."""
from argparse import ArgumentParser
from datetime import datetime, timezone
from pathlib import Path

from company_registry import COMPANY_NAMES
from database import accounts, sessions, storage
from paths import WORLD_DATABASE, account_document


def main(argv=None):
    parser = ArgumentParser(description="Kelola akun BIZ dari terminal server.")
    parser.add_argument("--database", type=Path, default=WORLD_DATABASE,
                        help="SQLite tujuan; default mengikuti BIZ_DATABASE_PATH.")
    commands = parser.add_subparsers(dest="command", required=True)
    initialize = commands.add_parser("init", help="Buat akun yang belum ada; password lama dipertahankan.")
    initialize.add_argument("--mode", choices=("demo", "random"))
    commands.add_parser("list", help="Daftar ID akun dan hak akses; tanpa password.")
    reset = commands.add_parser("reset", help="Pemulihan opsional password; mode demo tidak wajib ganti lagi.")
    targets = reset.add_mutually_exclusive_group(required=True)
    targets.add_argument("--username", help="Satu ID akun aktif.")
    targets.add_argument("--all", action="store_true", help="Seluruh akun aktif, termasuk simulator.")
    reset.add_argument("--mode", choices=("demo", "random"))
    options = parser.parse_args(argv)
    path = options.database.expanduser().resolve()
    if options.command != "init" and not path.is_file():
        parser.error("Database tidak ditemukan. Jalankan init atau tentukan --database yang benar.")
    if options.command == "init":
        path.parent.mkdir(parents=True, exist_ok=True)
        sessions.backup_before_migration(path, suffix="before-floor-accounts")
    elif options.command == "reset":
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        sessions.backup_before_migration(path, suffix="before-account-reset-" + stamp)
    try:
        with storage.connect(path) as db, db:
            if options.command == "list":
                rows = db.execute("""SELECT username,COALESCE(company_slug,'simulator'),
                    COALESCE(floor_slug,'-'),active,must_change_password FROM users ORDER BY username""").fetchall()
                print("ID akun | Perusahaan | Lantai | Aktif | Wajib ganti password")
                for username, company, floor, active, change in rows:
                    print(f"{username} | {company} | {floor} | {bool(active)} | {bool(change)}")
                return
            db.execute("BEGIN IMMEDIATE")
            if options.command == "init":
                credentials = accounts.ensure_schema(db, COMPANY_NAMES, mode=options.mode)
            else:
                targets = ([row[0] for row in db.execute("SELECT username FROM users WHERE active=1 ORDER BY username")]
                           if options.all else [options.username.strip().lower()])
                credentials = [accounts.reset_password(db, username, mode=options.mode) for username in targets]
        document = account_document(path)
        accounts.export_credentials(document, credentials)
        print(f"{len(credentials)} akun {'dibuat' if options.command == 'init' else 'direset'}.")
        print(f"Dokumen password awal: {document}")
        if not credentials and not document.is_file():
            print("Password lama tidak dapat diekspor. Gunakan reset --username ID jika dokumen hilang.")
    except ValueError as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
