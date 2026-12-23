"""Yerel olay ve bakım kaydı (SQLite-WAL). Buluta hiçbir çağrı yok."""
from __future__ import annotations

import json
import sqlite3
import threading
import time


class Store:
    def __init__(self, path: str):
        self.db = sqlite3.connect(path, check_same_thread=False); self.db.row_factory = sqlite3.Row
        self.lock = threading.Lock()
        self.db.executescript("""PRAGMA journal_mode=WAL; PRAGMA synchronous=FULL;
        CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, motor TEXT, opened REAL, updated REAL, buckets TEXT, evidence TEXT,
          actions TEXT, level TEXT, status TEXT DEFAULT 'acik', result TEXT, note TEXT, closed REAL);
        CREATE TABLE IF NOT EXISTS missed(id INTEGER PRIMARY KEY, motor TEXT, at REAL, note TEXT, scores TEXT);""")

    def _run(self, sql, args=()):
        with self.lock, self.db:
            return self.db.execute(sql, args)

    def upsert(self, motor: str, d: dict, level: str) -> None:
        """Motor başına tek açık olay; yeni kanıt aynı olaya işlenir (D3)."""
        now, row = time.time(), (json.dumps(d["kovalar"]), json.dumps(d["kanit"], ensure_ascii=False), json.dumps(d["eylem"], ensure_ascii=False), level)
        cur = self._run("SELECT id FROM events WHERE motor=? AND status!='kapali'", (motor,)).fetchone()
        if cur:
            self._run("UPDATE events SET updated=?,buckets=?,evidence=?,actions=?,level=? WHERE id=?", (now, *row, cur["id"]))
        else:
            self._run("INSERT INTO events(motor,opened,updated,buckets,evidence,actions,level) VALUES(?,?,?,?,?,?,?)", (motor, now, now, *row))

    def ack(self, eid: int) -> bool:
        return self._run("UPDATE events SET status='onaylandi' WHERE id=? AND status='acik'", (eid,)).rowcount > 0

    def close(self, eid: int, result: str, note: str) -> str | None:
        r = self._run("SELECT motor FROM events WHERE id=? AND status!='kapali'", (eid,)).fetchone()
        if not r:
            return None
        self._run("UPDATE events SET status='kapali',result=?,note=?,closed=? WHERE id=?", (result, note, time.time(), eid))
        return r["motor"]

    def add_missed(self, motor: str, note: str, scores: list) -> None:
        self._run("INSERT INTO missed(motor,at,note,scores) VALUES(?,?,?,?)", (motor, time.time(), note, json.dumps(scores)))

    def events(self, limit=40) -> list[dict]:
        rows = self._run("SELECT * FROM events ORDER BY status='kapali', updated DESC LIMIT ?", (limit,)).fetchall()
        return [{**dict(r), **{k: json.loads(r[k]) for k in ("buckets", "evidence", "actions")}} for r in rows]
