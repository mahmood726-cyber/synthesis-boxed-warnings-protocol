"""Held-out precision of the openFDA boxed-warning detector against DailyMed SPL XML.

Reads the held-out ('test') names only. Checks (a) every label in eligible groups and
(b) a seeded sample of labels from groups rejected as "no boxed warning on either side".
Usage: python precision.py DATA_DIR OUT.json
"""
import collections
import json
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "code"))
import boxlib as B  # noqa: E402
import confirm as C  # noqa: E402
from load import load  # noqa: E402


def main(data_dir, out):
    groups, index, _ = load(data_dir, ("test",))
    spl = C.Live()
    eligible, negative = [], []
    for key, g in sorted(groups.items()):
        if not g["anda"]:
            continue
        reason, ref, gen = B.eligibility(key, g, index)
        if reason is None:
            eligible += [(key, x) for x in ref + gen]
        elif reason == "no boxed warning on either side":
            negative += [(key, x) for x in ref + gen]
    random.Random(66).shuffle(negative)
    table = collections.Counter()
    rows = []
    for stratum, items in (("eligible groups", eligible), ("no-box groups (sample of 150)", negative[:150])):
        for key, lab in items:
            state = C.current_state(spl, lab["set_id"])
            openfda = B.status(lab)
            table[(stratum, openfda, state)] += 1
            rows.append([stratum, list(key[0]), lab["set_id"], openfda, state])
    result = {"table": {" | ".join(k): v for k, v in sorted(table.items())}, "rows": rows,
              "n_groups_eligible": len({k for k, _ in eligible})}
    with open(out, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=1)
    print(json.dumps(result["table"], indent=1), result["n_groups_eligible"])


if __name__ == "__main__":
    main(*sys.argv[1:3])
