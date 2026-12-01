"""Existing account schema and legacy migration, without provisioning users.

The caller still owns the transaction. SQL and migration order are retained.
"""
import re


def ensure_account_tables(db):
    db.execute("""CREATE TABLE IF NOT EXISTS companies (
        slug TEXT PRIMARY KEY, name TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'active')""")
    schema = db.execute("SELECT sql FROM sqlite_master WHERE name='users'").fetchone()
    if schema and "'government'" in schema[0]:
        db.execute("DELETE FROM user_sessions WHERE user_id IN (SELECT id FROM users WHERE role='government')")
        db.execute("DELETE FROM users WHERE role='government'")
        replacement = re.sub(r'CREATE TABLE\s+(?:"users"|users)', 'CREATE TABLE users_director', schema[0], count=1, flags=re.I)
        db.execute(replacement.replace("'government'", "'biz_director'"))
        db.execute('INSERT INTO users_director SELECT * FROM users')
        db.execute('DROP TABLE users')
        db.execute('ALTER TABLE users_director RENAME TO users')
    existing_columns = {row[1] for row in db.execute("PRAGMA table_info(companies)")}
    for column in ("domain", "business_type", "address"):
        if column not in existing_columns:
            db.execute(f"ALTER TABLE companies ADD COLUMN {column} TEXT")
    db.execute("""CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT NOT NULL UNIQUE,
        company_slug TEXT REFERENCES companies(slug), role TEXT NOT NULL,
        salt BLOB NOT NULL, digest BLOB NOT NULL, active INTEGER NOT NULL DEFAULT 1,
        must_change_password INTEGER NOT NULL DEFAULT 1,
        failures INTEGER NOT NULL DEFAULT 0, retry_after REAL NOT NULL DEFAULT 0,
        CHECK(role IN ('company_admin','biz_director','simulator_admin')))""")
    db.execute("""CREATE TABLE IF NOT EXISTS user_sessions (
        token_hash BLOB PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id),
        expires REAL NOT NULL)""")
    db.execute("""CREATE TABLE IF NOT EXISTS account_audit (
        id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT,
        action TEXT NOT NULL, created_at REAL NOT NULL, detail TEXT NOT NULL)""")
