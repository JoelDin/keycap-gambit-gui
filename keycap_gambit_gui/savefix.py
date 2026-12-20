"""Save hardening: the save file is shared with the terminal edition and edited by hand by some
players, so the GUI repairs it once on load instead of every scene guarding every read.

``sanitize(save)`` fixes types in place and returns a list of what it changed (for the log).
"""

from __future__ import annotations

import copy

from keycap_gambit.save import DEFAULTS

NUMERIC_FIELDS = ("wpm", "acc", "raw", "cons", "chars", "time", "words", "stars", "errors", "seconds")


def _num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and v == v   # no NaN


def _record_ok(r) -> bool:
    """A PB / history / lesson record: a dict with a numeric wpm and numeric known fields."""
    if not isinstance(r, dict) or not _num(r.get("wpm", 0)):
        return False
    return all(_num(r[k]) for k in NUMERIC_FIELDS if k in r)


def sanitize(save) -> list:
    d = save.data
    fixed: list = []

    def reset(key):
        d[key] = copy.deepcopy(DEFAULTS[key])
        fixed.append(key)

    # top-level types
    for key, default in DEFAULTS.items():
        v = d.get(key)
        if key not in d:
            reset(key)
        elif isinstance(default, dict) and not isinstance(v, dict):
            reset(key)
        elif isinstance(default, list) and not isinstance(v, list):
            reset(key)
        elif isinstance(default, bool) and not isinstance(v, bool):
            reset(key)
        elif _num(default) and not _num(v):
            reset(key)
    from .i18n import UI_LANGS
    for key in ("ui_lang", "typing_lang"):
        if d.get(key) is not None and d.get(key) not in UI_LANGS:
            d[key] = None
            fixed.append(key)
    for key in ("sfx_vol", "music_vol"):
        d[key] = min(1.0, max(0.0, float(d[key])))

    # stats: numbers only
    st = d["stats"]
    for k, v in DEFAULTS["stats"].items():
        if not _num(st.get(k, v)):
            st[k] = v
            fixed.append("stats." + k)
        st.setdefault(k, v)

    # unlocked keyboards: known ids, defaults always there
    try:
        from keycap_gambit import content as KC
        known = {k.id for k in KC.KEYBOARDS}
    except Exception:
        known = None
    unl = [k for k in d["unlocked"] if isinstance(k, str) and (known is None or k in known)]
    for k in DEFAULTS["unlocked"]:
        if k not in unl:
            unl.append(k)
    if unl != d["unlocked"]:
        d["unlocked"] = unl
        fixed.append("unlocked")

    # practice prefs: wrong types go back to the default
    pr = d["practice"]
    for k, v in DEFAULTS["practice"].items():
        cur = pr.get(k, v)
        if v is None:
            ok = cur is None or isinstance(cur, str)
        elif isinstance(v, bool):
            ok = isinstance(cur, bool)
        elif _num(v):
            ok = _num(cur)
        else:
            ok = isinstance(cur, type(v))
        if not ok:
            pr[k] = v
            fixed.append("practice." + k)

    # lessons, PBs, history: drop broken records
    les = {k: r for k, r in d["lessons"].items() if _record_ok(r)}
    for r in les.values():
        if "stars" in r:
            r["stars"] = int(min(3, max(0, r["stars"])))
    if les != d["lessons"]:
        fixed.append("lessons")
    d["lessons"] = les
    pbs = {k: r for k, r in d["pbs"].items() if _record_ok(r) and "wpm" in r}
    if len(pbs) != len(d["pbs"]):
        fixed.append("pbs")
        d["pbs"] = pbs
    hist = [r for r in d["history"] if _record_ok(r) and "wpm" in r]
    if len(hist) != len(d["history"]):
        fixed.append("history")
        d["history"] = hist

    # the saved run: the App validates it on load; here only the container type
    if "run" in d and d["run"] is not None and not isinstance(d["run"], dict):
        d["run"] = None
        fixed.append("run")
    if "gui" in d and not isinstance(d["gui"], dict):
        d["gui"] = {}
        fixed.append("gui")
    return fixed
