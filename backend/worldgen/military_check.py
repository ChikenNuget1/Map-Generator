"""Integrity checks for the military.

Hard constraints (``error``) are things that cannot be true in the world: equipment older than the age that made it,
installations in the sea or in another country's land, appointments outside a person's life, forces older than their
state, defence budgets that disagree with the economy. Plausibility checks (``warning`` or ``note``) flag what is unusual
but may be intended: very large or very small forces for the population, ageing equipment, navies with few harbours,
reforms whose effects have since been undone. Each issue explains itself with references.
"""
from __future__ import annotations

from .military_data import EQUIPMENT, PREMODERN
from .model import tok
from .settings import get_setting

LIFESPAN = {"ancient": 40, "medieval": 40, "early_modern": 45, "industrial": 30, "modern": 35, "future": 30, "post_collapse": 25}
SHARE_BAND = {"ancient": (0.002, 0.08), "medieval": (0.002, 0.08), "early_modern": (0.002, 0.06), "industrial": (0.002, 0.05),
              "modern": (0.001, 0.04), "future": (0.0005, 0.03), "post_collapse": (0.005, 0.12)}


def validate_military(world) -> list[dict]:
    mil = world.stages.get("military")
    if mil is None:
        return []
    hist, pres, geo = world.history, world.present, world.geography
    soc = world.stages.get("society")
    T = hist.present_year
    tech = mil.world.get("tech", "medieval")
    starts: dict[str, int] = {}
    for e in hist.eras or []:
        starts.setdefault(e["tech"], e["start"])
    issues: list[dict] = []

    def add(severity: str, code: str, text: str, **refs):
        issues.append({"severity": severity, "code": code, "text": text, **{k: v for k, v in refs.items() if v is not None}})

    # ------------------------------------------------------------ equipment
    for d in mil.equipment:
        if d["key"] in EQUIPMENT:
            etech = EQUIPMENT[d["key"]][3]
            begin = starts.get(etech)
            if begin is not None and d.get("line_since", d["introduced"]) < begin:
                add("error", "equipment_before_age", f"The {tok('equipment', d['id'])} entered service in {d.get('line_since', d['introduced'])}, "
                    f"before the age that made it possible began ({begin}).", equipment=d["id"])
            good = EQUIPMENT[d["key"]][5]
            industrialises = "industrialisation" in get_setting(world.config.setting).special
            if good in ("machinery", "vehicles", "electronics") and etech in ("industrial", "modern", "future") and not d["relic"] and industrialises:
                ind = hist.industrial.get(str(d["country"]))
                if not ind:
                    add("error", "equipment_without_industry", f"{tok('country', d['country'])} designed the {tok('equipment', d['id'])} without ever industrialising.",
                        equipment=d["id"])
                elif d.get("line_since", d["introduced"]) < ind[0]:
                    add("error", "equipment_before_industry", f"The {tok('equipment', d['id'])} predates the industrialisation of "
                        f"{tok('country', d['country'])} ({ind[0]}).", equipment=d["id"])
            ec = (pres.economy or {}).get("countries", {}).get(str(d["country"]), {})
            if not d["relic"] and ec and ec.get("goods", {}).get(good, {}).get("supply", 0) <= 0:
                add("error", "equipment_without_capacity", f"{tok('country', d['country'])} builds the {tok('equipment', d['id'])} but makes no "
                    f"{good} at all.", equipment=d["id"])
        if d["introduced"] > T:
            add("error", "equipment_in_future", f"The {tok('equipment', d['id'])} enters service after the present.", equipment=d["id"])
        for u in d["users"]:
            if u["since"] < d["introduced"]:
                add("error", "used_before_built", f"{tok('country', u['country'])} fielded the {tok('equipment', d['id'])} before it existed.",
                    equipment=d["id"])
            if T - d["introduced"] > LIFESPAN.get(tech, 35) * 1.2 and not u.get("reserve") and not d["relic"] and d["category"] != "war_beast":
                add("note", "ageing_equipment", f"{tok('country', u['country'])} still relies on the {tok('equipment', d['id'])}, "
                    f"in service since {d['introduced']}.", equipment=d["id"], country=u["country"])
    # ------------------------------------------------------------ installations
    n = geo.mesh.n
    for i in mil.installations:
        if not (0 <= i["cell"] < n) or geo.water[i["cell"]] != 0:
            add("error", "installation_in_water", f"{tok('installation', i['id'])} lies in the water.", installation=i["id"])
            continue
        if i["status"] == "active" and int(pres.territory[i["cell"]]) != i["country"]:
            add("error", "installation_abroad", f"{tok('installation', i['id'])} stands outside the land of {tok('country', i['country'])}.",
                installation=i["id"])
        if i["kind"] in ("naval_base", "shipyard", "coastal_battery") and not geo.coast[i["cell"]]:
            near = any(geo.coast[x] for x in geo.mesh.neighbors[i["cell"]])
            add("warning" if near else "error", "naval_inland", f"{tok('installation', i['id'])} is a naval site some way from the sea.",
                installation=i["id"])
        s = i["settlement"]
        if s >= 0 and i["built"] < hist.settlements[s].founded:
            add("error", "installation_before_town", f"{tok('installation', i['id'])} was built before {tok('settlement', s)} was founded.",
                installation=i["id"])
        if i["built"] > T:
            add("error", "installation_in_future", f"{tok('installation', i['id'])} is built after the present.", installation=i["id"])
    # ------------------------------------------------------------ institutions and appointments
    C = hist.countries
    for f in mil.forces:
        if f["founded"] < C[f["country"]].founded or f["founded"] > T:
            add("error", "force_founding", f"{tok('force', f['id'])} was founded in {f['founded']}, outside the life of {tok('country', f['country'])}.",
                force=f["id"])
        if f["leader"] >= 0 and soc is not None:
            p = soc.people[f["leader"]]
            if p["died"] is not None:
                add("error", "dead_leader", f"{tok('force', f['id'])} is led by {tok('person', p['id'])}, who is dead.", force=f["id"])
            if p["country"] != f["country"]:
                add("warning", "foreign_leader", f"{tok('force', f['id'])} is led by {tok('person', p['id'])}, who lives abroad.", force=f["id"])
    if soc is not None:
        for pid_s, car in mil.careers.items():
            p = soc.people[int(pid_s)]
            for e in car["entries"]:
                if e["year"] < p["born"] + 16 or (p["died"] is not None and e["year"] > p["died"]):
                    add("error", "career_outside_life", f"{tok('person', p['id'])} has a military post in {e['year']}, outside their life.",
                        person=p["id"])
    # ------------------------------------------------------------ people and money
    for cid_s, prof in mil.countries.items():
        cid = int(cid_s)
        st = pres.countries.get(cid_s, {})
        pop = st.get("population", 0) or 1
        share = prof["personnel"]["active"] / pop
        lo, hi = SHARE_BAND.get(tech, (0.001, 0.08))
        if st.get("military", {}).get("at_war"):
            hi *= 2
        if share > hi:
            add("warning", "large_force", f"{tok('country', cid)} keeps {share * 100:.1f}% of its people under arms, a heavy burden for any state.",
                country=cid)
        elif share < lo:
            add("note", "small_force", f"{tok('country', cid)} keeps only {share * 100:.2f}% of its people under arms.", country=cid)
        econ = (pres.economy or {}).get("countries", {}).get(cid_s, {})
        spend = econ.get("budget", {}).get("spending", {}).get("armed forces")
        if spend is not None and abs(prof["finance"]["budget"] - spend) > 0.01 * max(1.0, spend):
            add("error", "budget_mismatch", f"The defence budget of {tok('country', cid)} disagrees with its public accounts.", country=cid)
        navy = [mil.forces[i] for i in prof["forces"] if mil.forces[i]["service"] == "navy"]
        if navy and not st.get("ports"):
            add("error", "navy_without_ports", f"{tok('country', cid)} keeps a navy but has no harbour.", country=cid)
        elif navy and len(st.get("ports", [])) == 1 and prof["doctrine"]["primary"] == "naval_supremacy":
            add("warning", "naval_doctrine_one_port", f"{tok('country', cid)} stakes everything on the sea from a single harbour.", country=cid)
        pers = prof["personnel"]
        if pers["recruitment"] in ("conscription", "universal", "selective"):
            abolished = [e for e in mil.chronicle if e["country"] == cid and e["kind"] == "reform"
                         and ["conscription", "abolished"] in e.get("measures", [])]
            if abolished and abolished[-1]["year"] > max((e["year"] for e in mil.chronicle if e["country"] == cid and e["kind"] == "reform"
                                                         and ["conscription", "introduced"] in e.get("measures", [])), default=0):
                add("note", "reform_undone", f"{tok('country', cid)} abolished conscription in {abolished[-1]['year']}, yet conscripts serve today.",
                    country=cid)
        if tech not in PREMODERN and prof["finance"]["dependence"] > 0.85 and prof["finance"]["top_supplier"] >= 0:
            add("note", "arms_dependence", f"{tok('country', cid)} buys almost all of its arms from {tok('country', prof['finance']['top_supplier'])}.",
                country=cid)
    order = {"error": 0, "warning": 1, "note": 2}
    issues.sort(key=lambda x: (order[x["severity"]], x["code"]))
    return issues
