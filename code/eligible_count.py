"""Structural counts for a sample. Never reads a generic label's boxed-warning status.

Usage: python eligible_count.py DATA_DIR main|dev|test
"""
import collections
import json
import sys

import boxlib as B
from load import load


def count(groups, index):
    reasons = collections.Counter()
    for key, g in sorted(groups.items()):
        if not g["anda"]:
            reasons["no ANDA product in Drugs@FDA"] += 1
            continue
        if not g["ref"]:
            reasons["no NDA reference product"] += 1
            continue
        ref, gen = B.group_labels(key, g, index)
        ref = B.original_only(ref) or ref
        gen = B.original_only(gen)
        if not ref:
            reasons["no marketed reference label"] += 1
        elif not gen:
            reasons["no marketed generic label"] += 1
        elif B.reference_status(ref) == "box":
            reasons["eligible: reference carries a boxed-warning section"] += 1
        elif B.reference_status(ref) == "ambiguous":
            reasons["reference labels disagree or carry a text signal only"] += 1
        else:
            reasons["reference has no boxed-warning section"] += 1
    return reasons


if __name__ == "__main__":
    groups, index, as_of = load(sys.argv[1], (sys.argv[2],))
    r = count(groups, index)
    print(json.dumps({"sample": sys.argv[2], "as_of": as_of, "groups": len(groups), **r}, indent=1))
