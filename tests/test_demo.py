"""Demo sunucusu: internetsiz arayüz, arıza → olay → bakım akışı, C doğrulaması."""
import os
import re
from pathlib import Path

os.environ["STATORIS_NO_WORKER"] = "1"
os.environ.setdefault("STATORIS_DB", ":memory:")

import pytest  # noqa: E402

pytest.importorskip("fastapi"); pytest.importorskip("httpx")
from fastapi.testclient import TestClient  # noqa: E402

from edge_server.app import app, fleet  # noqa: E402

C = TestClient(app)


def test_ui_has_no_external_address():
    for p in (Path(__file__).parents[1] / "dashboard").rglob("*.*"):
        t = p.read_text().replace("http://www.w3.org/2000/svg", "")      # SVG ad alanı; ağa çıkmaz
        assert not re.search(r"https?://|[\"'(]//|@import", t), p
    assert C.get("/").status_code == 200 and C.get("/static/app.js").status_code == 200 and C.get("/docs").status_code == 404


def test_fault_to_event_to_repair():
    m = fleet.motors["P-101"]
    fleet.step(m); assert m.level == "normal"
    assert C.post("/api/motor/P-101/control", json={"fault": "broken_bar", "severity": .5}).json()["ok"]
    fleet.step(m); assert m.level == "izle"                              # tek pencere olay açmaz
    fleet.step(m); fleet.step(m)
    ev = [e for e in C.get("/api/state").json()["events"] if e["motor"] == "P-101"]
    assert len(ev) == 1 and ev[0]["buckets"] == [3]
    assert C.post(f"/api/events/{ev[0]['id']}/ack", json={}).status_code == 200
    assert C.post(f"/api/events/{ev[0]['id']}/close", json={"result": "dogru", "note": "motor değişti"}).status_code == 200
    fleet.step(m); assert m.level == "normal"
    assert C.post(f"/api/events/{ev[0]['id']}/close", json={"result": "dogru"}).status_code == 404


def test_modes_vfd_and_validation():
    m = fleet.motors["P-102"]; C.post("/api/motor/P-102/control", json={"mode": "1F"}); fleet.step(m)
    d = C.get("/api/motor/P-102").json(); assert d["f"]["VUF"] is None and "Sınırlı Teşhis" in d["d"]["not"]
    v = fleet.motors["F-203"]; fleet.step(v); assert v.level == "deneysel"
    assert C.post("/api/motor/P-102/control", json={"fault": "yok"}).status_code == 422
    assert C.get("/api/motor/olmayan").status_code == 404


def test_parity_endpoint_and_evidence():
    fleet.step(fleet.motors["P-103"]); p = C.get("/api/parity/P-103").json()
    assert all(r["ok"] for r in p["rows"]) and p.get("ae", {"ok": True})["ok"]
    assert C.get("/api/evidence").json()["srp"]["n"] > 800


def test_clogging_friction_and_demand_are_separated():
    """Santrifüj yük: tıkanma gücü düşürür (2), sürtünme yavaş artırır (4), ani artış belirsiz kalır (2+4)."""
    m = fleet.motors["F-202"]

    def run(n, **c):
        fleet.repair(m.id); m.ramp = 0.0
        for _ in range(3):
            fleet.step(m)
        fleet.control(m.id, c)
        for _ in range(n):
            fleet.step(m)
        return m.last["d"]["kovalar"]
    assert run(3, fault="clogging", severity=.8) == [2]
    assert run(14, fault="friction_creep", severity=.9) == [4]
    assert run(14, load=.95) == [2, 4]                       # 14 pencere sonra da "yavaş" sanılmamalı


def test_duty_range_is_learned():
    m = fleet.motors["F-201"]; before = m.duty; fleet.control(m.id, {"timeline": "friction_creep"})
    fleet.step(m); assert m.level == "ogreniyor"
    while m.day is not None:
        fleet.step(m)
    assert m.duty != before and m.duty[0] < m.load0 < m.duty[1] and m.last["d"]["kovalar"] == [4]


def test_faint_loose_contact_is_not_called_motor_failure():
    m = fleet.motors["P-103"]; fleet.repair(m.id); fleet.control(m.id, {"fault": "loose_contact", "severity": .1})
    for _ in range(6):
        fleet.step(m); assert m.last["d"]["kovalar"] != [3]
