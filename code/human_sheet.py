"""Build the human-check sheet from a result file. Seeded; at most 40 rows.

Order: every direction-A discordant group, every direction-B group, then random concordant groups.
Usage: python human_sheet.py RESULT.json OUT.md
"""
import json
import random
import sys

URL = "https://dailymed.nlm.nih.gov/dailymed/lookup.cfm?setid="


def main(result, out, cap=40, seed=66):
    rows = json.load(open(result, encoding="utf-8"))["rows"]
    a = [r for r in rows if r["result"] == "generic lacks"]
    b = [r for r in rows if r["result"] == "generic adds"]
    c = [r for r in rows if r["result"] == "concordant" and r.get("ref_state") == "box"]
    random.Random(seed).shuffle(c)
    picked = (a + b + c)[:cap]
    lines = ["# Human check sheet", "", "For each row open the reference and the listed generic label on DailyMed.",
             "Record: (1) does the reference carry a real boxed warning (a safety warning, not a package or",
             "use note)? (2) does the generic label carry it? Answer yes/no/unsure. Write nothing else.", "",
             "| # | group | type | reference label | generic label | ref has real box | generic has it |",
             "|---|---|---|---|---|---|---|"]
    for i, r in enumerate(picked, 1):
        ref = next(iter(r.get("ref", {})), "")
        gen = (r.get("discordant") or [g[0] for g in r["generic_openfda"]])[0]
        lines.append(f"| {i} | {' + '.join(r['group'][0])} {r['group'][1]} {r['group'][2]} | {r['result']} | "
                     f"{URL}{ref} | {URL}{gen} |  |  |")
    open(out, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print(len(picked), "rows")


if __name__ == "__main__":
    main(*sys.argv[1:3])
