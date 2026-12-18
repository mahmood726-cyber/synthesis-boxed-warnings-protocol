"""Pilot: linkage and detection diagnostics on the dev or test names only.

Usage: python pilot.py DATA_DIR dev|test OUT.json
"""
import collections
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "code"))
import boxlib as B  # noqa: E402
from load import load  # noqa: E402


def main(data_dir, which, out):
    assert which in ("dev", "test"), "the pilot never reads main-sample names"
    groups, index, as_of = load(data_dir, (which,))
    reasons, verdicts, cases = collections.Counter(), collections.Counter(), []
    flags = collections.Counter()
    for key, g in sorted(groups.items()):
        if not g["anda"]:
            reasons["no ANDA in Drugs@FDA (not a candidate)"] += 1
            continue
        reason, ref, gen = B.eligibility(key, g, index)
        reasons[reason or "eligible"] += 1
        allref, allgen = B.group_labels(key, g, index)
        for x in allref + allgen:
            flags["labels"] += 1
            flags["original_packager"] += x.get("original_packager", False)
            flags["status_" + B.status(x)] += 1
            flags["phrase_without_section"] += (not B.has_section(x)) and "boxed_phrase" in x["signals"]
        if reason:
            continue
        v, bad = B.candidate_discordance(ref, gen)
        verdicts[v] += 1
        cases.append({"group": [list(key[0]), key[1], key[2]], "result": v,
                      "ref": [[x["set_id"], x["version"], x["effective_time"], B.status(x)] for x in ref],
                      "n_generic": len(gen),
                      "flagged": [[x["set_id"], x["version"], x["effective_time"], B.status(x)]
                                  for x in gen if x["set_id"] in bad]})
    result = {"bucket": which, "as_of": as_of, "groups": len(groups), "reasons": reasons,
              "label_flags": flags, "verdicts": verdicts, "cases": cases}
    with open(out, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=1)
    print(json.dumps({k: result[k] for k in ("groups", "reasons", "label_flags", "verdicts")}, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:4])
