from contextlib import closing
import json
import sqlite3


def connect(path):
    return closing(sqlite3.connect(path, timeout=10))


def create_schema(db):
    db.execute('''CREATE TABLE IF NOT EXISTS finance_action_audit (
        id INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT, actor TEXT, tick INTEGER, day INTEGER, payload TEXT)''')
    db.execute("""CREATE TABLE IF NOT EXISTS procurement_approval_audit (
        id INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT, rfq TEXT, revision INTEGER,
        actor TEXT, action TEXT, tick INTEGER, day INTEGER, payload TEXT)""")
    db.execute("CREATE TABLE IF NOT EXISTS daily_demand (run_id TEXT, day INTEGER, sku TEXT, payload TEXT, PRIMARY KEY(run_id,day,sku))")
    db.execute("CREATE TABLE IF NOT EXISTS demand_events (run_id TEXT, tick INTEGER, sku TEXT, kind TEXT, customer INTEGER, payload TEXT)")
    db.execute("CREATE TABLE IF NOT EXISTS world (id INTEGER PRIMARY KEY CHECK(id=1), state TEXT)")
    db.execute("""CREATE TABLE IF NOT EXISTS agent_memory (
        role TEXT, tick INTEGER, day INTEGER, subject TEXT, facts TEXT, decision TEXT, reason TEXT,
        PRIMARY KEY (role, tick))""")
    db.execute("""CREATE TABLE IF NOT EXISTS epcis_events (
        epc_id TEXT, tick INTEGER, biz_step TEXT, disposition TEXT, payload TEXT,
        PRIMARY KEY (epc_id, tick, biz_step))""")
    db.execute("""CREATE TABLE IF NOT EXISTS negotiation_logs (
        company TEXT, tick INTEGER, cycle TEXT, kind TEXT, payload TEXT,
        PRIMARY KEY (company, tick, kind))""")
    db.execute("""CREATE TABLE IF NOT EXISTS delivery_schedules (
        company TEXT, cycle TEXT, order_key TEXT, payload TEXT,
        PRIMARY KEY (company, cycle, order_key))""")
    db.execute("""CREATE TABLE IF NOT EXISTS negotiation_schedules (
        company TEXT, cycle TEXT, partner TEXT, payload TEXT,
        PRIMARY KEY (company, cycle, partner))""")
    db.execute("CREATE TABLE IF NOT EXISTS procurement_cycles (cycle TEXT PRIMARY KEY, tick INTEGER, payload TEXT)")
    db.execute("""CREATE TABLE IF NOT EXISTS anomaly_alerts (
        tick INTEGER, code TEXT, subject TEXT, score REAL, severity TEXT, payload TEXT,
        PRIMARY KEY (tick, code, subject))""")
    db.execute("""CREATE TABLE IF NOT EXISTS company_passwords (
        slug TEXT PRIMARY KEY, salt BLOB, digest BLOB, failures INTEGER DEFAULT 0, retry_after INTEGER DEFAULT 0)""")
    db.execute("""CREATE TABLE IF NOT EXISTS company_sessions (
        token_hash BLOB PRIMARY KEY, slug TEXT, expires INTEGER)""")
    db.execute("CREATE INDEX IF NOT EXISTS agent_memory_by_tick ON agent_memory(tick DESC, role)")


def clear_scenario(db):
    for table in ("agent_memory", "epcis_events", "negotiation_logs", "delivery_schedules", "negotiation_schedules",
                  "procurement_cycles", "anomaly_alerts", "company_sessions", "daily_demand", "demand_events"):
        db.execute(f"DELETE FROM {table}")


def read_world(db):
    return json.loads(db.execute("SELECT state FROM world WHERE id=1").fetchone()[0])


def _save_daily_demand(db, world, run_id):
    saved = {(day, sku): payload for day, sku, payload in db.execute(
        'SELECT day,sku,payload FROM daily_demand WHERE run_id=?', (run_id,))}
    for row in world.get("daily_demand", {}).values():
        payload = json.dumps(row)
        if saved.get((row['day'], row['sku'])) != payload:
            db.execute("INSERT OR REPLACE INTO daily_demand VALUES (?,?,?,?)",
                       (run_id, row["day"], row["sku"], payload))


def _save_demand_events(db, world, run_id):
    for event in world.pop("demand_events", []):
        db.execute("INSERT INTO demand_events VALUES (?,?,?,?,?,?)",
                   (run_id, event["tick"], event["sku"], event["kind"], event.get("customer"), json.dumps(event)))


def save_world(db, world):
    """Persist observations and world state in the caller's transaction."""
    if "calendar" in world:
        run_id = world.get("run_id", "legacy")
        _save_daily_demand(db, world, run_id)
        _save_demand_events(db, world, run_id)
    db.execute("INSERT OR REPLACE INTO world (id,state) VALUES (1,?)", (json.dumps(world),))
