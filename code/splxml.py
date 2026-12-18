"""Read DailyMed SPL XML: a second, independent boxed-warning detector and version history.

The XML is read from the DailyMed web services, not from openFDA.
"""
import io
import json
import re
import time
import urllib.request
import xml.etree.ElementTree as ET
import zipfile

BASE = "https://dailymed.nlm.nih.gov/dailymed"
UA = {"User-Agent": "label-research/1.0"}
NS = "{urn:hl7-org:v3}"
BOX_CODE = "34066-1"
HEADING = re.compile(r"\bWARNINGS?\s*:\s*[A-Z][A-Z\-]{2,}[\s,;]+(?:[A-Z][A-Z\-]+|AND|OF)\b|\bBOXED\s+WARNING\b")


def get(url, tries=3):
    for attempt in range(tries):
        time.sleep(0.25)  # courtesy delay between requests
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code in (401, 403, 404):
                raise
            if attempt == tries - 1:
                raise
        except urllib.error.URLError:
            if attempt == tries - 1:
                raise
        time.sleep(3 * (attempt + 1))


def current_xml(set_id):
    return get(f"{BASE}/services/v2/spls/{set_id}.xml")


def history(set_id):
    """[(version:int, published_date:str)] newest first."""
    d = json.loads(get(f"{BASE}/services/v2/spls/{set_id}/history.json"))
    return sorted(((int(h["spl_version"]), h["published_date"]) for h in d["data"]["history"]), reverse=True)


def version_xml(set_id, version):
    blob = get(f"{BASE}/getFile.cfm?setid={set_id}&type=zip&version={version}")
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        name = next(n for n in z.namelist() if n.lower().endswith(".xml"))
        return z.read(name)


def detect(xml_bytes):
    """{"section": LOINC boxed-warning section with text, "heading": box-like heading elsewhere}."""
    root = ET.fromstring(xml_bytes)
    section, heading = False, None
    boxed_nodes = set()
    for sec in root.iter(NS + "section"):
        code = sec.find(NS + "code")
        if code is not None and code.get("code") == BOX_CODE:
            text = " ".join("".join(sec.itertext()).split())
            section = section or len(text) > 40
            boxed_nodes.update(sec.iter())
    for node in root.iter():
        if node in boxed_nodes or node.tag not in (NS + "title", NS + "paragraph", NS + "content",
                                                   NS + "caption", NS + "td"):
            continue
        text = " ".join("".join(node.itertext()).split())
        m = HEADING.search(text)
        if m and m.start() < 20 and "see" not in text[:m.start()].lower():
            heading = text[:200]
            break
    return {"section": section, "heading": heading}
