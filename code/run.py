"""Frozen analysis. Run on the main sample only after the protocol is timestamped.

Usage: python run.py DATA_DIR main|dev|test OUT.json
The main sample also needs the flag --protocol-frozen.
"""
import collections
import datetime as dt
import json
import os
import random
import sys

import boxlib as B
import confirm as C
from load import load


def analyse(groups, index, as_of, spl):
    rows, excluded = [], collections.Counter()
    for key, g in sorted(groups.items()):
        if not g["anda"]:
            continue
        reason, ref, gen = B.eligibility(key, g, index)
        if reason:
            excluded[reason] += 1
            continue
        ref_openfda = B.reference_status(ref)
        if ref_openfda == "ambiguous":
            out = {"result": "reference ambiguous", "n_generic": len(gen), "discordant": []}
        else:
            out = C.confirm_group(spl, ref, gen, as_of)
        out.update(group=[list(key[0]), key[1], key[2]],
                   generic_openfda=[[x["set_id"], B.status(x), x.get("effective_time")] for x in gen])
        texts = [B.box_text(x) for x in ref if B.has_section(x)]
        if texts and ref_openfda == "box":
            out["similarity"] = [[x["set_id"]] + list(max((B.similarity(t, B.box_text(x), groups[key]["names"]) for t in texts),
                                                         key=lambda s: s[2]))
                                 for x in gen if B.has_section(x)]
        rows.append(out)
    return rows, excluded


def cluster_bootstrap(rows, flag, reps=5000, seed=66):
    """Percentile interval for a proportion of groups, resampling ingredient sets."""
    by = collections.defaultdict(list)
    for r in rows:
        by[tuple(r["group"][0])].append(flag(r))
    clusters = [by[k] for k in sorted(by)]
    rng = random.Random(seed)
    stats = []
    for _ in range(reps):
        draw = [v for c in rng.choices(clusters, k=len(clusters)) for v in c]
        stats.append(sum(draw) / len(draw))
    stats.sort()
    return stats[int(0.025 * reps)], stats[int(0.975 * reps) - 1]


def summarise(rows):
    """Primary: groups whose reference label carries a boxed warning (direction A).

    Direction B (generic carries a box-coded section, reference does not) cannot be a proportion,
    because eligibility already requires a box-coded section on some side. It is counted for
    adjudication only.
    """
    in_a = [r for r in rows if r.get("ref_state") == "box" and r["result"] in ("concordant", "generic lacks")]
    adds = [r for r in rows if r["result"] == "generic adds"]
    n = len(in_a)
    out = {"groups_in_direction_A": n, "direction_B_for_adjudication": len(adds),
           "set_aside": collections.Counter(r["result"] for r in rows
                                            if r not in in_a and r["result"] != "generic adds")}
    if not n:
        return out
    for window in C.WINDOWS:
        def persistent(r, window=window):
            return r["result"] == "generic lacks" and r["ref_days_stable"] >= window
        k = sum(map(persistent, in_a))
        block = {"k": k, "n": n, "p": k / n, "wilson": B.wilson(k, n),
                 "cluster_bootstrap": cluster_bootstrap(in_a, persistent)}
        if window == 365:
            block["verdict"] = B.verdict(k, n)
        out[f"stable_{window}_days"] = block
    out["label_level"] = {"lacking": sum(len(r["discordant"]) for r in in_a if r["result"] == "generic lacks"),
                          "generic_labels": sum(r["n_generic"] for r in in_a)}
    sims = [s for r in in_a for s in r.get("similarity", [])]
    if sims:
        ratios = sorted(s[3] for s in sims)
        out["text"] = {"pairs": len(sims), "exact": sum(s[1] for s in sims),
                       "normalised_equal": sum(s[2] for s in sims),
                       "median_ratio": ratios[len(ratios) // 2],
                       "ratio_below_0.9": sum(r < 0.9 for r in ratios)}
    return out


def main(argv):
    data, which, out = argv[1], argv[2], argv[3]
    if which == "main" and "--protocol-frozen" not in argv:
        raise SystemExit("the main sample is run only after the protocol is frozen (--protocol-frozen)")
    groups, index, as_of = load(data, (which,))
    day = dt.datetime.strptime(as_of, "%Y%m%d").date()
    rows, excluded = analyse(groups, index, day, C.Live())
    result = {"sample": which, "as_of": as_of, "excluded": excluded,
              "summary": summarise(rows), "rows": rows}
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=1)
    print(json.dumps({"excluded": excluded, "summary": result["summary"]}, indent=1))


if __name__ == "__main__":
    main(sys.argv)
