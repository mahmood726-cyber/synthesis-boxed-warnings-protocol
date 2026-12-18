import io
import json
import os
import sys
import zipfile

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "code"))
import boxlib as B  # noqa: E402
import fetch_extract as F  # noqa: E402

KEY = (("DRUGX",), "TABLET", "ORAL")


def app(num, ref="No", ing="Drugx", form="TABLET", route="ORAL"):
    return {"application_number": num, "products": [
        {"reference_drug": ref, "dosage_form": form, "route": route, "ingredients": [ing]}]}


def lab(set_id, box="", code="1-1", apps=("ANDA1",), version="1", signals=None, original=True):
    return {"set_id": set_id, "version": version, "apps": list(apps), "product_ndc": [code],
            "boxed_warning": [box] if box else [], "signals": signals or {}, "original_packager": original, "has_pi": True}


def ndc(code, cat, num, **kw):
    r = {"product_ndc": code, "marketing_category": cat, "application_number": num, "finished": True,
         "route": ["ORAL"], "marketing_end_date": None, "listing_expiration_date": "20271231"}
    r.update(kw)
    return r


def test_groups_need_reference_flag_for_nda():
    g = B.build_groups([app("NDA1", "Yes"), app("NDA2", "No"), app("ANDA1"), app("BLA1", "Yes")])
    assert g == {KEY: {"ref": {"NDA1"}, "anda": {"ANDA1"}}}


def test_marketed_filter():
    rows = [ndc("a", "ANDA", "ANDA1"), ndc("b", "ANDA", "ANDA1", marketing_end_date="20200101"),
            ndc("c", "NDA AUTHORIZED GENERIC", "NDA1"), ndc("d", "ANDA", "ANDA1", finished=False),
            ndc("e", "NDA", "NDA1", listing_expiration_date="20250101")]
    assert set(B.marketed_products(rows, "20261216")) == {"a"}


def test_latest_version_and_category_join():
    products = B.marketed_products([ndc("1-1", "ANDA", "ANDA1")], "20261216")
    idx = B.index_labels([lab("s", "old", version="2"), lab("s", "new", version="10")], products)
    assert [x["boxed_warning"] for x in idx[("ANDA", "ANDA1")]] == [["new"]]
    assert ("NDA", "ANDA1") not in idx


def build(ref_box, gen_boxes, **kw):
    rows = [ndc("n", "NDA", "NDA1")] + [ndc(f"g{i}", "ANDA", "ANDA1") for i in range(len(gen_boxes))]
    labels = [lab("ref", ref_box, "n", ("NDA1",))]
    labels += [lab(f"g{i}", b, f"g{i}", **kw) for i, b in enumerate(gen_boxes)]
    idx = B.index_labels(labels, B.marketed_products(rows, "20261216"))
    group = B.build_groups([app("NDA1", "Yes"), app("ANDA1")])[KEY]
    return B.eligibility(KEY, group, idx)


@pytest.mark.parametrize("ref,gens,expected,bad", [
    ("W", ["W", "W"], "concordant", []),
    ("W", ["W", ""], "generic lacks", ["g1"]),
    ("", ["", "W"], "generic adds", ["g1"]),
])
def test_directions(ref, gens, expected, bad):
    reason, r, g = build(ref, gens)
    assert reason is None
    assert B.candidate_discordance(r, g) == (expected, bad)


def test_not_eligible_without_any_box_or_generic():
    assert build("", [""])[0] == "no boxed warning on either side"
    assert build("W", [])[0] == "no marketed generic label"
    assert build("W", ["W"], original=False)[0] == "no marketed generic label"


def test_signal_is_not_a_section_and_reference_signal_is_ambiguous():
    s = lab("x", signals={"see_boxed": ["warnings", "..."]})
    assert B.status(s) == "signal"
    assert B.reference_status([s]) == "ambiguous"
    assert B.status(lab("y", signals={"boxed_phrase": ["a", "b"]})) == "none"


def test_route_mismatch_excluded():
    rows = [ndc("n", "NDA", "NDA1", route=["INTRAVENOUS"])]
    idx = B.index_labels([lab("ref", "W", "n", ("NDA1",))], B.marketed_products(rows, "20261216"))
    assert B.group_labels(KEY, {"ref": {"NDA1"}, "anda": set()}, idx)[0] == []


def test_split_is_stable_and_salt_blind():
    assert B.bucket(["METFORMIN HYDROCHLORIDE"]) == B.bucket(["METFORMIN"])
    names = [f"DRUG{i}" for i in range(400)]
    buckets = [B.bucket([n]) for n in names]
    assert 20 < buckets.count("dev") < 65 and 20 < buckets.count("test") < 65
    dev = names[buckets.index("dev")]
    main = names[buckets.index("main")]
    assert B.bucket([main, dev]) == "dev"


def test_normalise_ignores_numbering_cross_references_and_names():
    a = "WARNING: RISK. Deaths occurred in Tegretol users [see Warnings (5.1)]."
    b = "WARNING:   RISK\nDeaths occurred in carbamazepine users (5.1, 5.2)."
    assert B.similarity(a, b)[1] is False
    exact, same, ratio = B.similarity(a, b, ["tegretol", "carbamazepine"])
    assert (exact, same, ratio) == (False, True, 1.0)
    assert B.similarity("you ng people", "young people")[1] is True


def test_wilson_and_verdict():
    lo, hi = B.wilson(0, 200)
    assert lo == pytest.approx(0.0, abs=1e-12) and hi < 0.02
    assert B.wilson(10, 100) == pytest.approx((0.05523, 0.17436), abs=1e-4)
    assert B.verdict(0, 200) == "rare"
    assert B.verdict(30, 200) == "common"
    assert B.verdict(8, 200) == "intermediate"
    with pytest.raises(ValueError):
        B.wilson(1, 0)


def test_signals_regex():
    s = F.signals({"warnings": ["See BOXED WARNING. WARNING: SERIOUS LIVER INJURY"], "boxed_warning": ["x"]})
    assert {"see_boxed", "boxed_phrase", "caps_heading"} <= set(s)
    assert F.signals({"warnings": ["Warning: take care"]}) == {}


def test_streaming_reader(tmp_path):
    rows = [{"i": i, "t": "]},{ \"results\" " * 3} for i in range(50)]
    p = tmp_path / "x.zip"
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("x.json", json.dumps({"meta": {"a": 1}, "results": rows}, indent=1))
    assert list(F.iter_results(str(p), chunk=64)) == rows


def test_route_vocabularies():
    assert "INJECTION" in B.route_words(["INTRAVENOUS"])
    assert "INHALATION" in B.route_words(["RESPIRATORY (INHALATION)"])
    assert "INJECTION" not in B.route_words(["ORAL"])


def test_package_label_without_prescribing_information_is_ignored():
    products = B.marketed_products([ndc("1-1", "ANDA", "ANDA1")], "20261216")
    assert B.index_labels([dict(lab("s", "W"), has_pi=False)], products) == {}
