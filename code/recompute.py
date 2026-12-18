"""Second, independent implementation of (a) the eligible-group count and (b) the interval.

(a) uses plain dictionaries and set arithmetic and none of boxlib. It reads only the
    reference side's boxed-warning section, as eligible_count.py does.
(b) uses scipy's Wilson interval.
Usage: python recompute.py DATA_DIR main|dev|test [RESULT.json]
"""
import gzip
import hashlib
import json
import sys
from collections import defaultdict

from scipy.stats import binomtest


def rows(path):
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return [json.loads(x) for x in f]


def in_sample(ingredients, which):
    import re
    d = {int(hashlib.sha256(("c66-split-v1|" + re.findall(r"[A-Z0-9\-]+", i.upper())[0]).encode()).hexdigest(), 16) % 10
         for i in ingredients if re.findall(r"[A-Z0-9\-]+", i.upper())}
    return ("dev" if 0 in d else "test" if 1 in d else "main") == which


def eligible(data, which):
    as_of = json.load(open(data + "/manifest.json"))["ndc"]["export_date"].replace("-", "")
    refapps, gens = defaultdict(set), defaultdict(set)
    for a in rows(data + "/drugsfda.jsonl.gz"):
        for p in a["products"]:
            ing = tuple(sorted({i.strip().upper() for i in p["ingredients"] if i}))
            if not (ing and p["dosage_form"] and p["route"] and in_sample(ing, which)):
                continue
            k = (ing, p["dosage_form"].strip().upper(), p["route"].strip().upper())
            if a["application_number"].startswith("ANDA"):
                gens[k].add(a["application_number"])
            elif a["application_number"].startswith("NDA") and p["reference_drug"] == "Yes":
                refapps[k].add(a["application_number"])
    live = {}
    for r in rows(data + "/ndc.jsonl.gz"):
        if r["marketing_category"] in ("NDA", "ANDA") and r["finished"] \
                and not (r["marketing_end_date"] and r["marketing_end_date"] < as_of) \
                and not (r["listing_expiration_date"] and r["listing_expiration_date"] < as_of):
            live[r["product_ndc"]] = (r["marketing_category"], r["application_number"], set(r["route"] or []))
    lab = defaultdict(dict)  # (cat, app) -> set_id -> label (latest version)
    for x in rows(data + "/labels.jsonl.gz"):
        if not x["has_pi"]:
            continue
        for code in x["product_ndc"]:
            hit = live.get(code)
            if hit and hit[1] in x["apps"]:
                cur = lab[(hit[0], hit[1])].get(x["set_id"])
                if cur is None or int(x["version"]) > int(cur[0]["version"]):
                    lab[(hit[0], hit[1])][x["set_id"]] = (x, hit[2])
    def routes_ok(key, rts):
        want = {w.strip() for w in key[2].replace(";", ",").split(",")}
        have = set(rts)
        if any("INHALATION" in r for r in rts):
            have.add("INHALATION")
        if any(r.startswith(("INTRA", "SUBCUTANEOUS", "EPIDURAL", "INFILTRATION", "SUBMUCOSAL", "PARENTERAL",
                             "PERINEURAL", "SUBCONJUNCTIVAL", "IV (INFUSION)")) for r in rts):
            have.add("INJECTION")
        return not rts or bool(want & have)
    n = 0
    for k in set(gens) & set(refapps):
        ref = {sid: v[0] for a in refapps[k] for sid, v in lab[("NDA", a)].items() if routes_ok(k, v[1])}
        gen = {sid: v[0] for a in gens[k] for sid, v in lab[("ANDA", a)].items() if routes_ok(k, v[1])}
        ref = {s: x for s, x in ref.items() if x["original_packager"]} or ref
        gen = {s: x for s, x in gen.items() if x["original_packager"]}
        if ref and gen and all(any(t.strip() for t in x["boxed_warning"]) for x in ref.values()):
            n += 1
    return n


if __name__ == "__main__":
    print("eligible (second implementation):", eligible(sys.argv[1], sys.argv[2]))
    if len(sys.argv) > 3:
        s = json.load(open(sys.argv[3]))["summary"]["stable_365_days"]
        ci = binomtest(s["k"], s["n"]).proportion_ci(0.95, method="wilson")
        print("k, n:", s["k"], s["n"], "scipy Wilson:", (ci.low, ci.high), "run.py Wilson:", tuple(s["wilson"]))
