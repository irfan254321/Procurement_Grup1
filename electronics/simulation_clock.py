"""One persistent world clock, independent from browser polling or tab count."""
from contextlib import suppress
import json
import secrets
import sqlite3
from threading import Event, Thread
import time

DAY_SECONDS = 600
NIGHT_SECONDS = 30


def cadence(db, interval_ms):
    """Keep integer business turns; change wall-clock cadence for day and night."""
    if not db.execute("SELECT 1 FROM sqlite_master WHERE name='world'").fetchone():
        return dict(effective_interval_ms=interval_ms)
    row = db.execute('SELECT state FROM world WHERE id=1').fetchone()
    world = json.loads(row[0]) if row else {}
    clock = world.get('calendar')
    if not clock:
        return dict(effective_interval_ms=interval_ms)
    daytime = 360 <= clock['minute'] < 1080
    minutes = clock.get('minutes_per_turn', 10)
    seconds = DAY_SECONDS if daytime else NIGHT_SECONDS
    delay = seconds * minutes / 720 * interval_ms / 2000
    return dict(day_seconds=DAY_SECONDS, night_seconds=NIGHT_SECONDS,
                daytime=daytime, speed=2000/interval_ms,
                effective_interval_ms=round(delay*1000, 3))


def ensure_schema(db):
    db.execute("""CREATE TABLE IF NOT EXISTS simulation_runtime (
        id INTEGER PRIMARY KEY CHECK(id=1), running INTEGER NOT NULL DEFAULT 1,
        interval_ms INTEGER NOT NULL DEFAULT 2000, next_tick_at REAL NOT NULL,
        last_tick_at REAL, last_error TEXT, revision INTEGER NOT NULL DEFAULT 0,
        lease_owner TEXT, lease_until REAL NOT NULL DEFAULT 0)""")
    db.execute("INSERT OR IGNORE INTO simulation_runtime(id,next_tick_at) VALUES (1,?)", (time.time() + 2,))


def state(db):
    row = db.execute("SELECT running,interval_ms,last_tick_at,last_error,revision FROM simulation_runtime WHERE id=1").fetchone()
    if row is None:
        return dict(running=False, interval_ms=2000, last_tick_at=None, last_error="Pengatur waktu belum tersedia.", revision=0)
    return dict(running=bool(row[0]), interval_ms=row[1], last_tick_at=row[2], last_error=row[3], revision=row[4],
                **cadence(db, row[1]))


def public_state(db):
    """Public clock data never contains internal exception details."""
    result = state(db)
    result['last_error'] = 'Simulasi dijeda karena kendala internal.' if result['last_error'] else None
    return result


def configure(db, *, running=None, interval_ms=None):
    if running is not None and type(running) is not bool:
        raise ValueError("Status putaran harus boolean.")
    if interval_ms is not None and (type(interval_ms) is not int or interval_ms not in (1000, 1500, 2000)):
        raise ValueError("Jeda harus 1000, 1500, atau 2000 milidetik.")
    current = state(db)
    effective_running = current["running"] if running is None else running
    effective_interval = current["interval_ms"] if interval_ms is None else interval_ms
    db.execute("""UPDATE simulation_runtime SET running=?,interval_ms=?,next_tick_at=?,
                  last_error=NULL,revision=revision+1 WHERE id=1""",
               (int(effective_running), effective_interval,
                time.time() + cadence(db, effective_interval)['effective_interval_ms'] / 1000))
    return state(db)


class SimulationClock:
    """Run advance(db) in the same write transaction as a durable clock lease.

    Every process uses the database singleton and due time, so starting another
    server or opening many browser tabs cannot create another independent tick.
    """
    def __init__(self, connect, advance, interval_ms=2000):
        self.connect, self.advance = connect, advance
        self.owner = secrets.token_hex(16)
        self.interval_ms = interval_ms
        self._stop = Event()
        self._thread = None

    def run_once(self, *, now=None):
        stamp = time.time() if now is None else now
        try:
            with self.connect() as db, db:
                db.execute("BEGIN IMMEDIATE")
                row = db.execute("SELECT running,interval_ms,next_tick_at,lease_owner,lease_until FROM simulation_runtime WHERE id=1").fetchone()
                if not row or not row[0] or row[2] > stamp or row[3] not in (None, self.owner) and row[4] > stamp:
                    return False
                db.execute("UPDATE simulation_runtime SET lease_owner=?,lease_until=? WHERE id=1", (self.owner, stamp + max(10, row[1] / 250)))
                self.advance(db)
                # A slow turn never catches up by issuing a burst of overdue turns.
                finished = time.time() if now is None else stamp
                delay = cadence(db,row[1])['effective_interval_ms']/1000
                due = stamp + delay if finished-stamp < delay else finished + delay
                db.execute("""UPDATE simulation_runtime SET next_tick_at=?,last_tick_at=?,last_error=NULL,
                    revision=revision+1,lease_owner=NULL,lease_until=0 WHERE id=1""",
                           (due, finished))
            return True
        except Exception as error:
            if isinstance(error, sqlite3.OperationalError) and any(
                    word in str(error).lower() for word in ('locked', 'busy')):
                # Another writer is temporary contention, not a failed business turn.
                return False
            # The failed business turn is rolled back before recording the failure.
            with self.connect() as db, db:
                db.execute("BEGIN IMMEDIATE")
                db.execute("""UPDATE simulation_runtime SET running=0,last_error=?,revision=revision+1,
                    lease_owner=NULL,lease_until=0 WHERE id=1""", (str(error)[:400] or type(error).__name__,))
            return False

    def _run(self):
        delay = .2
        while not self._stop.wait(delay):
            with suppress(Exception):
                self.run_once()
                with self.connect() as db:
                    row = db.execute('SELECT running,next_tick_at FROM simulation_runtime WHERE id=1').fetchone()
                delay = max(.01,min(.2,row[1]-time.time())) if row and row[0] else .2

    def start(self):
        if self._thread and self._thread.is_alive():
            return self
        self._stop.clear()
        self._thread = Thread(target=self._run, name="toweragent-world-clock", daemon=True)
        self._thread.start()
        return self

    def stop(self):
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=15)
