import datetime as dt
import os
import sys
import urllib.error

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "code"))
import confirm as C  # noqa: E402
import run  # noqa: E402

TODAY = dt.date(2026, 12, 16)


def xml(box, pi=True, heading=False):
    parts = []
    if pi:
        parts.append('<section><code code="34067-9"/><title>1 INDICATIONS</title></section>')
    if box:
        parts.append('<section><code code="34066-1"/><title>WARNING: LIVER INJURY</title>'
                     '<text><paragraph>Severe liver injury has been reported with this product.</paragraph></text></section>')
    if heading:
        parts.append('<section><code code="42229-5"/><title>WARNING: FETAL TOXICITY</title></section>')
    return ('<document xmlns="urn:hl7-org:v3">' + "".join(parts) + "</document>").encode()


class Fake:
    def __init__(self, current, history=None):
        self.cur, self.hist = current, history or {}

    def current(self, s):
        if s not in self.cur:
            raise urllib.error.HTTPError("u", 404, "nf", {}, None)
        return self.cur[s]

    def history(self, s):
        return [(n, d) for n, d, _ in self.hist[s]]

    def version(self, s, n):
        return next(x for v, _, x in self.hist[s] if v == n)


def lab(s, box):
    return {"set_id": s, "boxed_warning": ["W"] if box else [], "signals": {}}


def test_read_section_heading_and_stub():
    assert C.read(xml(True)) == (True, True)
    assert C.read(xml(False, heading=True)) == (True, True)
    assert C.read(xml(False, pi=False)) == (False, False)


def test_days_stable_stops_at_change():
    spl = Fake({}, {"r": [(3, "Nov 16, 2026", xml(True)), (2, "Oct 17, 2026", xml(True)),
                          (1, "Jan 01, 2020", xml(False))]})
    assert C.days_stable(spl, "r", "box", TODAY) == 60
    assert C.days_stable(spl, "r", "none", TODAY) == 0


def test_confirm_drops_stubs_and_missing_labels():
    spl = Fake({"r": xml(True), "stub": xml(False, pi=False), "ok": xml(True), "bad": xml(False)},
               {"r": [(1, "Jan 01, 2020", xml(True))]})
    out = C.confirm_group(spl, [lab("r", True)],
                          [lab("stub", False), lab("gone", False), lab("ok", False), lab("bad", False)], TODAY)
    assert out["result"] == "generic lacks" and out["discordant"] == ["bad"]
    assert out["n_generic"] == 2 and out["ref_days_stable"] == 730
    assert C.confirm_group(spl, [lab("r", True)], [lab("stub", False)], TODAY)["result"] == "no generic label"
    assert C.confirm_group(spl, [lab("gone", True)], [lab("bad", False)], TODAY)["result"] == "no reference label"


def test_summary_counts_by_window_and_direction():
    def row(i, result, days=None, n=2, ref="box"):
        r = {"group": [[f"D{i}"], "TABLET", "ORAL"], "result": result, "n_generic": n, "ref_state": ref,
             "discordant": [] if result == "concordant" else ["x"]}
        if days is not None:
            r["ref_days_stable"] = days
        return r
    rows = [row(i, "concordant") for i in range(8)] + [row(8, "generic lacks", 100), row(9, "generic lacks", 730),
                                                      row(10, "generic adds", 400, ref="none"),
                                                      row(11, "reference ambiguous", ref=None)]
    s = run.summarise(rows)
    assert s["groups_in_direction_A"] == 10 and s["direction_B_for_adjudication"] == 1
    assert s["stable_0_days"]["k"] == 2 and s["stable_365_days"]["k"] == 1
    assert s["stable_365_days"]["verdict"] == "intermediate"
    assert s["label_level"] == {"lacking": 2, "generic_labels": 20}


def test_main_refuses_without_freeze_flag():
    with pytest.raises(SystemExit):
        run.main(["run.py", "x", "main", "y"])
