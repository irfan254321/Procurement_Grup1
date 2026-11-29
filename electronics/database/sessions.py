"""Durable simulation identities, independent from oversight features."""
from uuid import uuid4
from datetime import datetime, timezone
import json


def initialize(db, world):
    db.execute('CREATE TABLE IF NOT EXISTS simulation_runs (run_id TEXT PRIMARY KEY, created_at TEXT, start_tick INTEGER, archived INTEGER NOT NULL DEFAULT 0)')
    if db.execute("SELECT 1 FROM sqlite_master WHERE name='gm_runs'").fetchone():
        db.execute('INSERT OR IGNORE INTO simulation_runs SELECT * FROM gm_runs')
    if not world.get('run_id'):
        db.execute('UPDATE simulation_runs SET archived=1 WHERE archived=0')
        world['run_id'] = uuid4().hex
    db.execute('INSERT OR IGNORE INTO simulation_runs VALUES (?,?,?,0)',
               (world['run_id'], datetime.now(timezone.utc).isoformat(), world['tick']))
    if world.get('director_approval_version') != 1:
        for draft in world.get('procurement_drafts', {}).values():
            if draft['state'] != 'approved':
                continue
            draft.update(state='pending', revision=draft['revision'] + 1)
            if draft.get('case'):
                draft['case'].pop('human_authorized', None)
                trace = draft['case'].setdefault('plan_trace', {})
                trace['human_approval'] = dict(state='pending', revision=draft['revision'])
            world['procurement_review'] = dict(start_tick=world['tick'], tick=world['tick'], state='pending')
            event = dict(actor='system', action='director_required', reason='Persetujuan Direktur diperlukan.',
                         tick=world['tick'], day=world['day'], at=datetime.now(timezone.utc).isoformat())
            draft.setdefault('audit', []).append(event)
            db.execute('INSERT INTO procurement_approval_audit(run_id,rfq,revision,actor,action,tick,day,payload) VALUES(?,?,?,?,?,?,?,?)',
                       (world['run_id'], draft['rfq'], draft['revision'], 'system', 'director_required', world['tick'], world['day'], json.dumps(event)))
            if (world.get('case') or {}).get('rfq_id') == draft['rfq']:
                world['case'].pop('human_authorized', None)
                world['phase'] = 'buyer'
        world['director_approval_version'] = 1


def backup_before_migration(path, suffix="before-director"):
    """Take a consistent SQLite snapshot once, before upgrading a live database."""
    from pathlib import Path
    import sqlite3
    path = Path(path)
    target = path.with_name(path.name + '.' + suffix + '.bak')
    if path.exists() and not target.exists():
        from contextlib import closing
        with closing(sqlite3.connect(path)) as source, closing(sqlite3.connect(target)) as destination:
            source.backup(destination)
