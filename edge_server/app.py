"""Statoris yerel sunucu: FastAPI + SQLite-WAL. İnternet gerektirmez."""
from __future__ import annotations

import json
import os
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

import numpy as np
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from dsp_ml.c_bridge import build_ae, compare, footprint, run_ae_c, run_c
from dsp_ml.features import FEATURE_NAMES, extract
from dsp_ml.tinyml import int8_score, qmodel_from_dict
from edge_server.diagnosis import CFG, FS
from edge_server.fleet import FAULTS, Fleet, num
from edge_server.store import Store

HERE = Path(__file__).parent
STATIC = HERE.parent / "dashboard" / "static"
store = Store(os.environ.get("STATORIS_DB", str(HERE / "statoris.db")))
fleet = Fleet(store)
_ae: dict = {}
_ae_lock = threading.Lock()


@asynccontextmanager
async def lifespan(_):
    stop = threading.Event()
    if not os.environ.get("STATORIS_NO_WORKER"):
        threading.Thread(target=fleet.run, args=(stop,), daemon=True).start()
    yield
    stop.set()


app = FastAPI(title="Statoris", lifespan=lifespan, docs_url=None, redoc_url=None)   # /docs dış CDN kullanır → kapalı


class Control(BaseModel):
    fault: Literal[tuple(FAULTS)] | None = None
    severity: float | None = Field(None, ge=0, le=1)
    load: float | None = Field(None, ge=.2, le=1.1)
    mode: Literal["3F", "1F"] | None = None
    timeline: Literal[tuple(FAULTS)] | None = None


class Close(BaseModel):
    result: Literal["dogru", "yanlis", "dogrulanamadi", "erken"]
    note: str = Field("", max_length=300)


class Missed(BaseModel):
    note: str = Field("", max_length=300)


def need(mid: str):
    if mid not in fleet.motors:
        raise HTTPException(404, "motor yok")
    return fleet.motors[mid]


@app.get("/api/state")
def state():
    fleet.last_poll = time.time()
    return {"motors": fleet.summary(), "events": store.events()}


@app.get("/api/motor/{mid}")
def motor(mid: str):
    need(mid); fleet.last_poll = time.time()
    return fleet.detail(mid)


@app.post("/api/motor/{mid}/control")
def control(mid: str, c: Control):
    need(mid); fleet.control(mid, c.model_dump(exclude_none=True))
    return {"ok": True}


@app.post("/api/motor/{mid}/missed")
def missed(mid: str, b: Missed):
    store.add_missed(mid, b.note, [h["skor"] for h in need(mid).hist])
    return {"ok": True}


@app.post("/api/events/{eid}/ack")
def ack(eid: int):
    if not store.ack(eid):
        raise HTTPException(404, "açık olay yok")
    return {"ok": True}


@app.post("/api/events/{eid}/close")
def close(eid: int, b: Close):
    mid = store.close(eid, b.result, b.note)
    if mid is None:
        raise HTTPException(404, "açık olay yok")
    if b.result == "dogru":
        fleet.repair(mid)                                     # simülasyonda bakım arızayı giderir
    return {"ok": True}


@app.get("/api/parity/{mid}")
def parity(mid: str):
    """Motorun SON penceresini Python ve C ile yeniden hesapla, öznitelik öznitelik karşılaştır."""
    m = need(mid)
    with fleet.lock:
        if not m.raw:
            raise HTTPException(409, "henüz pencere yok")
        i, v, mode = m.raw
    t = time.perf_counter()
    py = extract(i.astype(np.float64), v.astype(np.float64), FS, CFG); t = time.perf_counter() - t
    c, meta = run_c(i, v, FS, CFG, repeat=3)
    bad = {b.split(":")[0] for b in compare(py, c)}
    out = {"mode": mode, "py_ms": t * 1e3, "c_ms": meta["sure_us"] / 1e3, "workspace": meta["workspace_bytes"], "code": footprint()["text"],
           "rows": [{"ad": k, "py": num(py[k]), "c": num(c[k]), "ok": k not in bad} for k in FEATURE_NAMES]}
    p = HERE / "ae_model.json"
    if mode == "3F" and p.exists():
        with _ae_lock:                                        # C modeli yalnız bir kez derlenir
            if not _ae:
                a = json.loads(p.read_text()); q = qmodel_from_dict(a["q"])
                _ae.update(a=a, q=q, fp=build_ae(q, np.array(a["mu"]), np.array(a["sd"]), a["feats"]))
        a = _ae["a"]; X = np.array([[py[n] for n in a["feats"]]])
        sp, sc = float(int8_score(_ae["q"], X, np.array(a["mu"]), np.array(a["sd"]))[0]), float(run_ae_c(X)[0])
        out["ae"] = {"py": sp, "c": sc, "ok": sp == sc, "thr": a["thr"], "bytes": _ae["fp"]["total_bytes"], "d": len(a["feats"])}
    return out


@app.get("/api/evidence")
def evidence():
    return json.loads((HERE / "evidence.json").read_text())


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
