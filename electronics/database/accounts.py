"""Company-owned user accounts and separate director/simulator identities.

All database mutations belong to the caller's transaction. Initial passwords are
returned to the installer; only salted password hashes are kept in SQLite.
"""
from hmac import compare_digest
import json
import os
from pathlib import Path
import secrets
import re
import time

from .company_access import password_digest, token_digest

SESSION_SECONDS = 3600
PASSWORD_MIN = 8


def password_mode(mode=None):
    selected = (mode if mode is not None else os.environ.get("BIZ_INITIAL_PASSWORD_MODE", "demo")).strip().lower()
    if selected not in {"demo", "random"}:
        raise ValueError("BIZ_INITIAL_PASSWORD_MODE harus demo atau random.")
    return selected


def initial_password(company_slug, *, mode=None):
    if password_mode(mode) == "random":
        return secrets.token_urlsafe(18)
    prefix = {"jt-cargo": "jnt", "pos-logistik": "poslogistik"}.get(company_slug, company_slug)
    return (prefix or "simulator") + "12345"


def ensure_schema(db, companies, *, mode=None):
    selected_mode = password_mode(mode)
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
    for slug, name in companies.items():
        db.execute("INSERT INTO companies(slug,name) VALUES (?,?) ON CONFLICT(slug) DO UPDATE SET name=excluded.name", (slug, name))
        from local_domains import COMPANY_DOMAINS
        business_type = "retailer" if slug == "biz" else "carrier" if slug in {"jne", "jt-cargo", "pos-logistik"} else "supplier"
        db.execute("UPDATE companies SET domain=?,business_type=? WHERE slug=?",
                   (COMPANY_DOMAINS.get(slug), business_type, slug))
    if 'floor_slug' not in {r[1] for r in db.execute('PRAGMA table_info(users)')}:
        db.execute('ALTER TABLE users ADD COLUMN floor_slug TEXT')
    db.execute("DELETE FROM user_sessions WHERE user_id IN (SELECT id FROM users WHERE username='admin.biz')")
    db.execute("UPDATE users SET active=0 WHERE username='admin.biz'")
    identities = [("admin." + slug, "company_admin", slug, name) for slug, name in companies.items() if slug != 'biz']
    from .floors import ACCOUNTS, LABELS
    identities += [(username,'company_admin','biz',LABELS[floor]) for floor,username in ACCOUNTS.items() if floor != 'director']
    identities += [("direktur.biz", "biz_director", "biz", "Direktur BIZ"),
                   ("simulator", "simulator_admin", None, "Admin simulator")]
    created = []
    for username, role, slug, name in identities:
        if db.execute("SELECT 1 FROM users WHERE username=?", (username,)).fetchone():
            continue
        password, salt = initial_password(slug, mode=selected_mode), secrets.token_bytes(24)
        digest = password_digest(password, salt)
        legacy = None
        if role == "company_admin" and slug != "biz" and slug and db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='company_passwords'").fetchone():
            legacy = db.execute("SELECT salt,digest FROM company_passwords WHERE slug=?", (slug,)).fetchone()
        if legacy:
            salt, digest = legacy
            password = "Gunakan kata sandi perusahaan sebelumnya"
        db.execute("INSERT INTO users(username,company_slug,role,salt,digest,must_change_password) VALUES (?,?,?,?,?,?)",
                   (username, slug, role, salt, digest, int(selected_mode == 'random')))
        created.append(dict(username=username, password=password, role=role,
                            company_slug=slug, company_name=name, migrated=bool(legacy),
                            password_mode=selected_mode))
        _audit(db, username, "account_created", {"role": role, "company_slug": slug})
    # Existing passwords and sessions survive updates. Only release the old
    # first-login gate when the stored password is already the documented demo.
    if selected_mode == 'demo':
        for user_id, slug, salt, digest in db.execute(
                'SELECT id,company_slug,salt,digest FROM users WHERE must_change_password=1 AND active=1').fetchall():
            if compare_digest(password_digest(initial_password(slug, mode='demo'), salt), digest):
                db.execute('UPDATE users SET must_change_password=0 WHERE id=?', (user_id,))
                _audit(db, None, 'demo_login_gate_removed', {'user_id': user_id})
    for floor,username in ACCOUNTS.items():
        db.execute('UPDATE users SET floor_slug=? WHERE username=? AND company_slug=?',(floor,username,'biz'))
    for slug in companies:
        if slug == 'biz':
            continue
        extra = db.execute('SELECT username FROM users WHERE company_slug=? AND username<>? AND active=1', (slug,'admin.'+slug)).fetchall()
        for (username,) in extra:
            db.execute('UPDATE users SET active=0 WHERE username=?',(username,))
            _audit(db,username,'account_retired',{'reason':'Satu akun operasional per perusahaan.'})
    db.execute('DELETE FROM user_sessions WHERE user_id IN (SELECT id FROM users WHERE active=0)')
    db.execute("CREATE UNIQUE INDEX IF NOT EXISTS one_company_account ON users(company_slug) WHERE active=1 AND company_slug<>'biz'")
    db.execute("CREATE UNIQUE INDEX IF NOT EXISTS one_floor_account ON users(floor_slug) WHERE active=1 AND company_slug='biz' AND floor_slug IS NOT NULL")
    return created


def _audit(db, username, action, detail=None):
    db.execute("INSERT INTO account_audit(username,action,created_at,detail) VALUES (?,?,?,?)",
               (username, action, time.time(), json.dumps(detail or {})))


def _user(row):
    return dict(id=row[0], username=row[1], company_slug=row[2], role=row[3],
                must_change_password=bool(row[4]), floor_slug=row[5])


def authenticate(db, username, password, *, company=None, floor=None):
    if not isinstance(username, str) or not isinstance(password, str) or len(username) > 120 or len(password) > 128:
        return 400, {"error": "Username dan kata sandi tidak valid."}
    username = username.strip().lower()
    row = db.execute("SELECT id,username,company_slug,role,must_change_password,salt,digest,active,failures,retry_after FROM users WHERE username=?", (username,)).fetchone()
    if not row or not row[7]:
        _audit(db, username, "login_failed")
        return 401, {"error": "Username atau kata sandi salah."}
    if (company is not None and row[2] != company) or (floor is not None and
            db.execute('SELECT floor_slug FROM users WHERE id=?',(row[0],)).fetchone()[0] != floor):
        _audit(db, username, 'login_scope_denied', {'company':company, 'floor':floor})
        return 403, {'error':'Akun tidak sesuai dengan perusahaan.'}
    if row[9] > time.time():
        return 429, {"error": "Terlalu banyak percobaan. Coba kembali dalam 60 detik."}
    if not compare_digest(password_digest(password, row[5]), row[6]):
        failures = row[8] + 1
        db.execute("UPDATE users SET failures=?,retry_after=? WHERE id=?",
                   (0 if failures >= 5 else failures, time.time() + 60 if failures >= 5 else 0, row[0]))
        _audit(db, username, "login_failed")
        return 401, {"error": "Username atau kata sandi salah."}
    db.execute("UPDATE users SET failures=0,retry_after=0 WHERE id=?", (row[0],))
    db.execute("DELETE FROM user_sessions WHERE expires<=?", (time.time(),))
    token = secrets.token_urlsafe(32)
    db.execute("INSERT INTO user_sessions VALUES (?,?,?)", (token_digest(token), row[0], time.time() + SESSION_SECONDS))
    _audit(db, username, "login")
    user = _user((*row[:5], db.execute("SELECT floor_slug FROM users WHERE id=?",(row[0],)).fetchone()[0]))
    return 200, dict(token=token, user=user, expires_in=SESSION_SECONDS,
                     must_change_password=user["must_change_password"])


def principal(db, authorization):
    if not isinstance(authorization, str):
        return None
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not 32 <= len(token) <= 128:
        return None
    row = db.execute("""SELECT u.id,u.username,u.company_slug,u.role,u.must_change_password,u.floor_slug
        FROM user_sessions s JOIN users u ON u.id=s.user_id
        WHERE s.token_hash=? AND s.expires>? AND u.active=1""", (token_digest(token), time.time())).fetchone()
    return _user(row) if row else None


def logout(db, authorization):
    user = principal(db, authorization)
    if user:
        db.execute("DELETE FROM user_sessions WHERE token_hash=?", (token_digest(authorization.partition(" ")[2]),))
        _audit(db, user["username"], "logout")


def change_password(db, authorization, current_password, new_password):
    user = principal(db, authorization)
    if not user:
        return 401, {"error": "Silakan login kembali."}
    if not isinstance(current_password, str) or not isinstance(new_password, str) or not PASSWORD_MIN <= len(new_password) <= 128:
        return 400, {"error": "Kata sandi baru harus 8–128 karakter."}
    salt, digest = db.execute("SELECT salt,digest FROM users WHERE id=?", (user["id"],)).fetchone()
    if not compare_digest(password_digest(current_password, salt), digest):
        return 403, {"error": "Kata sandi saat ini salah."}
    if compare_digest(current_password, new_password):
        return 400, {"error": "Gunakan kata sandi yang berbeda dari kata sandi awal."}
    salt = secrets.token_bytes(24)
    db.execute("UPDATE users SET salt=?,digest=?,must_change_password=0,failures=0,retry_after=0 WHERE id=?",
               (salt, password_digest(new_password, salt), user["id"]))
    # Keep this session; signing out other devices prevents stale access after a change.
    db.execute("DELETE FROM user_sessions WHERE user_id=? AND token_hash<>?",
               (user["id"], token_digest(authorization.partition(" ")[2])))
    _audit(db, user["username"], "password_changed")
    return 200, {"user": principal(db, authorization), "must_change_password": False}


def reset_password(db, username, *, mode=None):
    """Local administrator recovery; preserve identity, business data, and roles."""
    row = db.execute("""SELECT u.id,u.username,u.company_slug,u.role,c.name
        FROM users u LEFT JOIN companies c ON c.slug=u.company_slug
        WHERE u.username=? AND u.active=1""", (username,)).fetchone()
    if not row:
        raise ValueError("Akun aktif tidak ditemukan. Gunakan perintah list untuk melihat ID akun.")
    selected_mode = password_mode(mode)
    password, salt = initial_password(row[2], mode=selected_mode), secrets.token_bytes(24)
    db.execute("""UPDATE users SET salt=?,digest=?,must_change_password=?,failures=0,retry_after=0
        WHERE id=?""", (salt, password_digest(password, salt), int(selected_mode == 'random'), row[0]))
    db.execute("DELETE FROM user_sessions WHERE user_id=?", (row[0],))
    _audit(db, row[1], "password_reset_local", {"password_mode": selected_mode})
    return dict(username=row[1], password=password, company_slug=row[2], role=row[3],
                company_name=row[4] or "Admin simulator", password_mode=selected_mode)


def export_credentials(path, credentials):
    """Export only newly generated credentials after their transaction commits."""
    if not credentials:
        return
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    heading = ("# Akun lokal TowerAgent\n\nDokumen pribadi untuk administrator. Jangan unggah ke GitHub. "
               "Mode demo dapat langsung dipakai tanpa ganti password; mode random wajib diganti saat login pertama. "
               "Dokumen ini tidak mengikuti perubahan password pengguna.\n\n"
               "| Perusahaan / peran | Username | Password awal | Peran |\n"
               "|---|---|---|---|\n")
    existing = target.read_text(encoding="utf-8") if target.exists() else heading
    existing = existing.replace('Password di bawah adalah password awal; pengguna wajib menggantinya setelah login pertama.',
                                'Mode demo dapat langsung dipakai tanpa ganti password; mode random wajib diganti saat login pertama.')
    existing = "\n".join(line for line in existing.splitlines() if not line.rstrip().endswith('| government |') and '`admin.biz`' not in line) + "\n"
    # Replace reset accounts rather than leaving contradictory password rows.
    usernames = {c['username'] for c in credentials}
    existing = "\n".join(line for line in existing.splitlines()
                         if not any(f"`{username}`" in line for username in usernames)) + "\n"
    rows = "".join(f"| {c['company_name']} | `{c['username']}` | `{c['password']}` | {c['role']} |\n" for c in credentials)
    temporary = target.with_name(target.name + ".tmp")
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as document:
        document.write(existing + rows)
    if os.name != "nt":
        temporary.chmod(0o600)
    temporary.replace(target)
