"""Names for traditions. A tradition is named in the language of the people who created it; peoples who adopt it either
borrow the word (respelt in their own sounds) or translate it into their own words. Works keep their titles, festivals
born from a people's old traditions keep the names they already had, and legends and folk heroes are named after the
places, events and people they remember."""
from __future__ import annotations

from .culture.language import GLOSS
from .model import tok
from .rng import Rng, derive_seed


def _native(L, concepts: list[str]) -> str:
    return L.compound(concepts) if concepts else ""


def heritage_names(her, out: dict, lang, hist, seed: int) -> None:
    cult = out["cultures"]
    elements_out = out["heritage"]
    for e in her.elements:
        cid = e["culture"]
        L = lang(cid)
        rng = Rng(derive_seed(seed, "heritage", e["id"]))
        concepts = list(e.get("concepts") or [])
        native = _native(L, concepts)
        gloss = " ".join(GLOSS.get(c, c) for c in concepts) if concepts else None
        k = e["kind"]
        title = None
        if e["category"] in ("literature", "arts") and k == "work" and e.get("event", -1) >= 0:
            title = tok("event", e["event"])
            native, gloss = None, None
        elif e["category"] == "festivals" and e.get("tradition") is not None:
            trad = (cult.get(str(cid), {}).get("traditions") or [])
            i = e["tradition"]
            if i < len(trad) and trad[i]:
                native = trad[i]
        elif k == "epic" and e.get("figure", -1) >= 0:
            title = f"the Song of {tok('figure', e['figure'])}"
        elif k == "legend":
            what = e.get("what")
            if what == "founding":
                title = f"the Legend of {tok('figure', e['figure'])}"
            elif what == "lost_city":
                title = f"the Lost City of {tok('settlement', e['settlement'])}"
            elif e.get("event", -1) >= 0:
                title = f"the Tale of {tok('event', e['event'])}"
        elif k == "folk_hero" and e.get("figure", -1) >= 0:
            title = tok("figure", e["figure"])
        elif k in ("trickster", "monster", "motif") and e.get("species"):
            title = {"trickster": "tales of {s}", "monster": "the {s} of the old stories", "motif": "the {s} motif"}[k] \
                .format(s=tok("species", e["species"][0]))
        elif k == "landmark_style" and e.get("landmark", -1) >= 0:
            title = f"the style of {tok('landmark', e['landmark'])}"
        elif k == "commemoration" and e.get("event", -1) >= 0 and not native:
            title = tok("event", e["event"])
        entry = {"name": title or (native[:1].upper() + native[1:] if native else None), "native": native, "gloss": gloss,
                 "local": {}}
        # what each adopting people calls it
        for dst, year, via, src, ev in e.get("spread", []):
            if title or not native:
                continue
            Ld = lang(dst)
            if rng.random() < 0.6:
                word = Ld._spell(native.lower()) or native.lower()
                entry["local"][str(dst)] = {"name": word[:1].upper() + word[1:], "loan": True}
            else:
                calque = _native(Ld, concepts)
                entry["local"][str(dst)] = {"name": calque[:1].upper() + calque[1:], "loan": False}
        elements_out[str(e["id"])] = entry
