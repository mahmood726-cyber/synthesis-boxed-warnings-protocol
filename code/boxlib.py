"""Linkage, eligibility, boxed-warning detection and comparison for study 66.

A group is (sorted ingredient names, dosage form, route) as written in Drugs@FDA.
Its reference labels are marketed labels of NDA applications holding a product
flagged "reference drug" in that group. Its generic labels are marketed labels
of ANDA applications with a product in that group.
"""
import difflib
import gzip
import hashlib
import json
import math
import re
from collections import defaultdict

SALT = "c66-split-v1"


def read_jsonl(path):
    with gzip.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            yield json.loads(line)


# ---------- split -----------------------------------------------------------
def moiety(name):
    """First word of an ingredient name: coarse, so salts stay together."""
    words = re.findall(r"[A-Z0-9\-]+", name.upper())
    return words[0] if words else ""


def bucket(ingredients):
    """'dev', 'test' or 'main'. Any dev or test moiety pulls a combination out of main."""
    digits = {int(hashlib.sha256(f"{SALT}|{moiety(i)}".encode()).hexdigest(), 16) % 10
              for i in ingredients}
    if 0 in digits:
        return "dev"
    if 1 in digits:
        return "test"
    return "main"


# ---------- linkage ---------------------------------------------------------
def group_key(product):
    ing = tuple(sorted({i.strip().upper() for i in product.get("ingredients", []) if i}))
    form = (product.get("dosage_form") or "").strip().upper()
    route = (product.get("route") or "").strip().upper()
    return (ing, form, route) if ing and form and route else None


def build_groups(drugsfda):
    """{key: {"ref": set of NDA numbers, "anda": set of ANDA numbers}}"""
    groups = defaultdict(lambda: {"ref": set(), "anda": set()})
    for app in drugsfda:
        num = app.get("application_number") or ""
        for p in app.get("products", []):
            key = group_key(p)
            if not key:
                continue
            if num.startswith("ANDA"):
                groups[key]["anda"].add(num)
            elif num.startswith("NDA") and p.get("reference_drug") == "Yes":
                groups[key]["ref"].add(num)
    return dict(groups)


def marketed_products(ndc, as_of):
    """{product_ndc: (category, application, routes)} for finished, current NDA/ANDA listings."""
    out = {}
    for r in ndc:
        if r.get("marketing_category") not in ("NDA", "ANDA") or not r.get("finished"):
            continue
        end, exp = r.get("marketing_end_date"), r.get("listing_expiration_date")
        if (end and end < as_of) or (exp and exp < as_of):
            continue
        out[r["product_ndc"]] = (r["marketing_category"], r.get("application_number"),
                                 tuple(x.upper() for x in (r.get("route") or [])))
    return out


def index_labels(labels, products):
    """{(category, application): [label]}; latest version per set_id, marketed only."""
    latest = {}
    for lab in labels:
        old = latest.get(lab["set_id"])
        if old is None or int(lab.get("version") or 0) > int(old.get("version") or 0):
            latest[lab["set_id"]] = lab
    out = defaultdict(list)
    for lab in latest.values():
        if not lab.get("has_pi"):
            continue
        links = defaultdict(set)
        for code in lab.get("product_ndc", []):
            hit = products.get(code)
            if hit and hit[1] in lab.get("apps", []):
                links[(hit[0], hit[1])].update(hit[2])
        for k, routes in links.items():
            out[k].append(dict(lab, routes=sorted(routes)))
    return out


PARENTERAL = ("INTRA", "SUBCUTANEOUS", "EPIDURAL", "INFILTRATION", "SUBMUCOSAL", "PARENTERAL",
              "PERINEURAL", "SUBCONJUNCTIVAL", "IV (INFUSION)")


def route_words(label_routes):
    """NDC route terms translated to also carry the Drugs@FDA vocabulary."""
    words = set()
    for r in label_routes:
        words.add(r)
        if "INHALATION" in r:
            words.add("INHALATION")
        if r.startswith(PARENTERAL):
            words.add("INJECTION")
    return words


def group_labels(key, group, index):
    wanted = {w.strip() for w in re.split(r"[,;]", key[2]) if w.strip()}

    def pick(category, apps):
        found = {}
        for a in sorted(apps):
            for lab in index.get((category, a), []):
                if not lab["routes"] or wanted & route_words(lab["routes"]):
                    found[lab["set_id"]] = lab
        return list(found.values())

    return pick("NDA", group["ref"]), pick("ANDA", group["anda"])


def original_only(labels):
    return [x for x in labels if x.get("original_packager")]


# ---------- detection -------------------------------------------------------
def has_section(lab):
    return any(s.strip() for s in lab.get("boxed_warning", []))


def has_text_signal(lab):
    """The label cites its own boxed warning, or shows a WARNING: CAPS heading."""
    return bool({"see_boxed", "caps_heading"} & set(lab.get("signals", {})))


def status(lab):
    """'box' (section present), 'signal' (no section, text suggests one), 'none'."""
    if has_section(lab):
        return "box"
    return "signal" if has_text_signal(lab) else "none"


def reference_status(ref_labels):
    """'box', 'none', or 'ambiguous' when reference labels disagree or carry only a signal."""
    seen = {status(x) for x in ref_labels}
    if seen == {"box"}:
        return "box"
    if seen == {"none"}:
        return "none"
    return "ambiguous"


def eligibility(key, group, index, originals=True):
    """(reason, ref_labels, generic_labels). reason is None when eligible."""
    ref, gen = group_labels(key, group, index)
    if originals:
        ref = original_only(ref) or ref
        gen = original_only(gen)
    if not group["ref"]:
        return "no NDA reference product", ref, gen
    if not ref:
        return "no marketed reference label", ref, gen
    if not gen:
        return "no marketed generic label", ref, gen
    if not any(has_section(x) for x in ref + gen):
        return "no boxed warning on either side", ref, gen
    return None, ref, gen


def candidate_discordance(ref_labels, gen_labels):
    """Direction and generic set_ids that need confirmation on the SPL XML."""
    ref = reference_status(ref_labels)
    if ref == "ambiguous":
        return "reference ambiguous", []
    if ref == "box":
        bad = [x["set_id"] for x in gen_labels if status(x) != "box"]
        return ("generic lacks" if bad else "concordant"), bad
    bad = [x["set_id"] for x in gen_labels if status(x) == "box"]
    return ("generic adds" if bad else "concordant"), bad


# ---------- text comparison (secondary) ------------------------------------
def words(text):
    return re.findall(r"[a-z]{3,}", text.lower())


def normalise(text, names=()):
    """Lower-case, drop section numbers and cross-references, mask product names, and
    remove spaces so that a word split by line breaking ("you ng") still matches."""
    t = text.lower()
    t = re.sub(r"\[[^\]]*\]", " ", t)
    t = re.sub(r"\(\s*\d+(?:\.\d+)*(?:\s*,\s*\d+(?:\.\d+)*)*\s*\)", " ", t)
    t = re.sub(r"\bsee\s+full\s+prescribing\s+information\b[^.]*\.", " ", t)
    t = re.sub(r"[^a-z0-9%]+", " ", t)
    drop = set(names) - STOP
    return "".join(w if w not in drop else "x" for w in t.split())


STOP = {"tablets", "tablet", "injection", "capsules", "oral", "and", "for", "the", "usp", "with", "warning",
        "risk", "use", "not", "can", "may", "death", "patients", "than", "are", "was", "that", "this"}


def box_text(lab):
    return " ".join(lab.get("boxed_warning", []))


def similarity(a, b, names=()):
    """(exact, equal after normalisation, character-level ratio after normalisation)"""
    na, nb = normalise(a, names), normalise(b, names)
    ratio = difflib.SequenceMatcher(None, na, nb, autojunk=False).ratio()
    return a == b, na == nb, ratio


# ---------- estimation ------------------------------------------------------
def wilson(k, n, z=1.959963984540054):
    if n <= 0 or k < 0 or k > n:
        raise ValueError("need 0 <= k <= n and n > 0")
    p = k / n
    d = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / d
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, centre - half), min(1.0, centre + half)


def verdict(k, n, common=0.05, rare=0.02):
    lo, hi = wilson(k, n)
    if lo > common:
        return "common"
    if hi < rare:
        return "rare"
    return "intermediate"
