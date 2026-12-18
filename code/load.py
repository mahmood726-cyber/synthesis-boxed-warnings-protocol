"""Load the compact snapshot and build groups and the label index."""
import json
import os

import boxlib as B


def load(data_dir, keep_bucket=None):
    """Return (groups, index, as_of). keep_bucket=('dev',) drops all other groups and labels."""
    with open(os.path.join(data_dir, "manifest.json"), encoding="utf-8") as f:
        as_of = json.load(f)["ndc"]["export_date"].replace("-", "")
    groups = B.build_groups(B.read_jsonl(os.path.join(data_dir, "drugsfda.jsonl.gz")))
    if keep_bucket:
        groups = {k: v for k, v in groups.items() if B.bucket(k[0]) in keep_bucket}
    apps = set()
    for g in groups.values():
        apps |= g["ref"] | g["anda"]
    ndc = list(B.read_jsonl(os.path.join(data_dir, "ndc.jsonl.gz")))
    products = B.marketed_products(ndc, as_of)
    names = {}
    for r in ndc:
        names.setdefault(r.get("application_number"), set()).update(B.words(r.get("brand_name") or ""))
    for key, g in groups.items():
        g["names"] = set().union(*[names.get(a, set()) for a in g["ref"] | g["anda"]], *[B.words(i) for i in key[0]])
    labels = (x for x in B.read_jsonl(os.path.join(data_dir, "labels.jsonl.gz")) if apps & set(x["apps"]))
    return groups, B.index_labels(labels, products), as_of
