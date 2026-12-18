"""Confirm openFDA candidates on DailyMed SPL XML and date the reference label's state.

Every step takes a `spl` object with current(set_id), history(set_id), version(set_id, n),
so that tests can run without the network.
"""
import datetime as dt
import urllib.error
import xml.etree.ElementTree as ET

import boxlib as B
import splxml as X

PI_CODE = "34067-9"  # indications and usage section
WINDOWS = (0, 182, 365, 730)


class Live:
    def current(self, set_id):
        return X.current_xml(set_id)

    def history(self, set_id):
        return X.history(set_id)

    def version(self, set_id, n):
        return X.version_xml(set_id, n)


def read(xml_bytes):
    """(has prescribing information, carries a boxed warning)"""
    root = ET.fromstring(xml_bytes)
    has_pi = any(c.get("code") == PI_CODE for c in root.iter(X.NS + "code"))
    d = X.detect(xml_bytes)
    return has_pi, bool(d["section"] or d["heading"])


def current_state(spl, set_id):
    """'box', 'none', 'not on DailyMed' or 'no prescribing information'."""
    try:
        has_pi, box = read(spl.current(set_id))
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return "not on DailyMed"
        raise
    if not has_pi:
        return "no prescribing information"
    return "box" if box else "none"


def parse_date(text):
    return dt.datetime.strptime(text.strip(), "%b %d, %Y").date()


def days_stable(spl, set_id, state, as_of, horizon=max(WINDOWS)):
    """Days (capped at horizon) for which the label's published versions have shown `state`."""
    versions = spl.history(set_id)  # newest first
    since = as_of
    for number, published in versions:
        day = parse_date(published)
        if day > as_of:
            continue
        _, box = read(spl.version(set_id, number))
        if ("box" if box else "none") != state:
            break
        since = day
        if (as_of - since).days >= horizon:
            break
    return min((as_of - since).days, horizon)


def confirm_group(spl, ref_labels, gen_labels, as_of):
    """Re-read every reference label and every flagged generic label.

    Returns a dict with result in {concordant, generic lacks, generic adds,
    reference ambiguous, no reference label, no generic label}.
    """
    ref_states = {x["set_id"]: current_state(spl, x["set_id"]) for x in ref_labels}
    usable = {k: v for k, v in ref_states.items() if v in ("box", "none")}
    if not usable:
        return {"result": "no reference label", "ref": ref_states}
    if len(set(usable.values())) != 1:
        return {"result": "reference ambiguous", "ref": ref_states}
    ref_state = next(iter(usable.values()))
    wanted = "box" if ref_state == "box" else "none"
    checked, discordant, dropped = {}, [], 0
    for lab in gen_labels:
        openfda = "box" if B.status(lab) == "box" else "none"
        if openfda == wanted and B.status(lab) != "signal":
            continue
        state = current_state(spl, lab["set_id"])
        checked[lab["set_id"]] = state
        if state not in ("box", "none"):
            dropped += 1
        elif state != wanted:
            discordant.append(lab["set_id"])
    n_generic = len(gen_labels) - dropped
    out = {"ref": ref_states, "ref_state": ref_state, "checked": checked, "n_generic": n_generic, "discordant": discordant}
    if n_generic == 0:
        out["result"] = "no generic label"
    elif not discordant:
        out["result"] = "concordant"
    else:
        out["result"] = "generic lacks" if wanted == "box" else "generic adds"
        # The longest-stable reference label governs: any one of them sets the standard.
        out["ref_days_stable"] = max(days_stable(spl, k, ref_state, as_of) for k in usable)
    if ref_state == "none" and out["result"] == "concordant" and not any(
            B.has_section(x) for x in gen_labels):
        out["result"] = "no boxed warning on either side"
    return out
