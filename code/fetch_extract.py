"""Snapshot openFDA label, NDC and Drugs@FDA bulk files into compact extracts.

One zip part is on disk at a time and is deleted after reading. No manufacturer
names or contact fields are kept. This script makes no comparison of any kind.

Usage: python fetch_extract.py WORKDIR OUTDIR
"""
import gzip
import hashlib
import io
import json
import os
import re
import sys
import urllib.request
import zipfile

INDEX = "https://api.fda.gov/download.json"
UA = {"User-Agent": "label-research/1.0"}

# Text signals of a boxed warning outside the LOINC 34066-1 section.
SIGNALS = (
    ("see_boxed", re.compile(r"see\s+(?:the\s+)?boxed\s+warnings?", re.I)),
    ("boxed_phrase", re.compile(r"\bboxed\s+warnings?\b|\bbox(?:ed)?\s+warning\b|\bblack[\s-]box", re.I)),
    ("caps_heading", re.compile(r"\bWARNINGS?:\s+(?:[A-Z][A-Z\-]{2,}[,;]?\s+(?:AND\s+|OR\s+|OF\s+|IN\s+|WITH\s+|TO\s+|FOR\s+)?){2,}")),
)


def download(url, path):
    req = urllib.request.Request(url, headers=UA)
    h = hashlib.sha256()
    with urllib.request.urlopen(req, timeout=300) as r, open(path, "wb") as f:
        while True:
            b = r.read(1 << 20)
            if not b:
                break
            h.update(b)
            f.write(b)
    return h.hexdigest()


def iter_results(zip_path, chunk=1 << 22):
    """Yield the objects of the top-level "results" array without loading the file."""
    dec = json.JSONDecoder()
    with zipfile.ZipFile(zip_path) as z:
        name = z.namelist()[0]
        with z.open(name) as raw:
            t = io.TextIOWrapper(raw, encoding="utf-8")
            buf = ""
            while True:
                m = re.search(r'"results"\s*:\s*\[', buf)
                if m:
                    buf = buf[m.end():]
                    break
                more = t.read(chunk)
                if not more:
                    raise ValueError("no results array in " + name)
                buf += more
            pos, eof = 0, False
            while True:
                while pos < len(buf) and buf[pos] in " \r\n\t,":
                    pos += 1
                if pos < len(buf) and buf[pos] == "]":
                    return
                try:
                    obj, pos = dec.raw_decode(buf, pos)
                except json.JSONDecodeError:
                    if eof:
                        raise
                    more = t.read(chunk)
                    eof = not more
                    buf, pos = buf[pos:] + more, 0
                    continue
                yield obj
                if pos > chunk:
                    buf, pos = buf[pos:], 0


def signals(rec):
    """Return {signal: [field, snippet]} from all text fields except boxed_warning."""
    out = {}
    for key, val in rec.items():
        if key in ("openfda", "boxed_warning", "boxed_warning_table") or not isinstance(val, list):
            continue
        text = " ".join(v for v in val if isinstance(v, str))
        for label, rx in SIGNALS:
            if label not in out:
                m = rx.search(text)
                if m:
                    out[label] = [key, text[max(0, m.start() - 80): m.end() + 160]]
    return out


def compact_label(rec):
    of = rec.get("openfda") or {}
    apps = [a for a in of.get("application_number", []) if a.startswith(("NDA", "ANDA"))]
    if not apps:
        return None
    return {
        "set_id": rec.get("set_id"),
        "id": rec.get("id"),
        "version": rec.get("version"),
        "effective_time": rec.get("effective_time"),
        "apps": apps,
        "product_type": of.get("product_type", []),
        "product_ndc": of.get("product_ndc", []),
        "original_packager": bool(of.get("is_original_packager")),
        "boxed_warning": rec.get("boxed_warning", []),
        # A listing without indications is a carton or package label, not prescribing information.
        "has_pi": bool(rec.get("indications_and_usage")),
        "n_chars": sum(len(v) for k, x in rec.items() if isinstance(x, list)
                       for v in x if isinstance(v, str)),
        "signals": signals(rec),
    }


def compact_ndc(rec):
    keep = ("product_ndc", "spl_id", "application_number", "marketing_category", "dosage_form",
            "route", "product_type", "marketing_end_date", "listing_expiration_date", "finished", "brand_name")
    out = {k: rec.get(k) for k in keep}
    out["ingredients"] = [i.get("name") for i in rec.get("active_ingredients", [])]
    out["set_ids"] = (rec.get("openfda") or {}).get("spl_set_id", [])
    return out


def compact_drugsfda(rec):
    keep = ("product_number", "reference_drug", "reference_standard", "dosage_form", "route",
            "marketing_status", "te_code")
    prods = []
    for p in rec.get("products", []):
        q = {k: p.get(k) for k in keep}
        q["ingredients"] = [i.get("name") for i in p.get("active_ingredients", [])]
        prods.append(q)
    return {"application_number": rec.get("application_number"), "products": prods}


def main(work, out, only=None):
    os.makedirs(work, exist_ok=True)
    os.makedirs(out, exist_ok=True)
    with urllib.request.urlopen(urllib.request.Request(INDEX, headers=UA), timeout=60) as r:
        index = json.load(r)["results"]["drug"]
    mpath = os.path.join(out, "manifest.json")
    manifest = json.load(open(mpath, encoding="utf-8")) if only and os.path.exists(mpath) else {}
    jobs = (("drugsfda", compact_drugsfda, "drugsfda"), ("ndc", compact_ndc, "ndc"),
            ("label", compact_label, "labels"))
    for key, fn, stem in jobs:
        if only and key not in only:
            continue
        info = index[key]
        entry = {"export_date": info["export_date"], "total_records": info["total_records"], "parts": []}
        n_read = n_kept = 0
        with gzip.open(os.path.join(out, stem + ".jsonl.gz"), "wt", encoding="utf-8") as sink:
            for part in info["partitions"]:
                path = os.path.join(work, "part.zip")
                digest = download(part["file"], path)
                entry["parts"].append({"url": part["file"], "sha256": digest})
                try:
                    for rec in iter_results(path):
                        n_read += 1
                        c = fn(rec)
                        if c is not None:
                            n_kept += 1
                            sink.write(json.dumps(c, separators=(",", ":")) + "\n")
                finally:
                    os.remove(path)
                print(key, len(entry["parts"]), "/", len(info["partitions"]), "read", n_read, flush=True)
        if n_read != info["total_records"]:
            raise ValueError(f"{key}: read {n_read}, index says {info['total_records']}")
        entry.update(records_read=n_read, records_kept=n_kept)
        manifest[key] = entry
        with open(os.path.join(out, "manifest.json"), "w", encoding="utf-8") as f:
            json.dump(manifest, f, indent=1)
    print("done")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3].split(",") if len(sys.argv) > 3 else None)
