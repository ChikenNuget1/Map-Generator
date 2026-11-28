"""Economy model: accounts that add up, trade that balances, prices and finances grounded in the world."""
import pytest

from worldgen.payload import build_payload


@pytest.fixture(params=["world", "modern_world"])
def any_world(request):
    return request.getfixturevalue(request.param)


def test_sectors_add_up_to_output(any_world):
    E, stats = any_world.present.economy, any_world.present.countries
    assert set(E["countries"]) == set(stats)
    for cid, ec in E["countries"].items():
        total = sum(s["value"] for s in ec["sectors"].values())
        assert total == pytest.approx(stats[cid]["gdp"], rel=0.01), "sector value added sums to the country's output"
        workers = sum(s["workers"] for s in ec["sectors"].values())
        assert workers == pytest.approx(ec["workforce"], rel=0.01)
        assert workers <= stats[cid]["population"]


def test_trade_balances_across_the_world(any_world):
    E = any_world.present.economy
    exports = sum(c["trade"]["exports"] for c in E["countries"].values())
    imports = sum(c["trade"]["imports"] for c in E["countries"].values())
    assert exports == pytest.approx(imports, rel=0.01), "every export is someone's import"
    assert sum(c["trade"]["balance"] for c in E["countries"].values()) == pytest.approx(0, abs=0.01 * exports + 10)
    for cid, ec in E["countries"].items():
        for g, v in ec["goods"].items():
            assert v["exports"] <= v["supply"] * 1.01 + 1, f"{cid} cannot export more {g} than it makes"


def test_no_trade_across_the_front_line(any_world):
    pres = any_world.present
    at_war = {(r["a"], r["b"]) for r in pres.relations if r["stance"] == "war"}
    for f in pres.economy["flows"]:
        assert (min(f["exporter"], f["importer"]), max(f["exporter"], f["importer"])) not in at_war


def test_prices_follow_supply_and_demand(any_world):
    E = any_world.present.economy
    assert E["goods"]
    for g, v in E["goods"].items():
        assert 0.25 <= v["price"] <= 4.0
        lo, hi = v["price_range"]
        assert 0 < lo <= hi
        if v["supply"] > 0 and v["price"] < 3.99 and v["price"] > 0.26:
            # elastic demand clears the market at the world price
            assert v["demand"] == pytest.approx(v["supply"], rel=0.02)
    for ec in E["countries"].values():
        for issue in ec["issues"]:
            if issue["type"] == "shortage":
                assert issue["good"] in ec["shortages"]


def test_finances_come_from_history(any_world):
    pres, hist = any_world.present, any_world.history
    for cid, ec in pres.economy["countries"].items():
        b = ec["budget"]
        gdp = pres.countries[cid]["gdp"]
        assert sum(b["revenue"].values()) == pytest.approx(b["tax_take"] * gdp, rel=0.01)
        assert b["balance"] == pytest.approx(sum(b["revenue"].values()) - sum(b["spending"].values()), rel=0.01, abs=10)
        for e in b["defaults"]:
            ev = hist.events[e]
            assert ev.type == "economic_crisis" and ev.data["kind"] == "bankruptcy"
            assert any(p["kind"] == "country" and p["id"] == int(cid) for p in ev.participants)
        for e in b["debt_events"]:
            assert hist.events[e].type in ("war", "economic_crisis")
        for e in ec["currency"]["debasements"]:
            assert hist.events[e].data.get("kind") == "debasement"
    ref = pres.economy["reference"]
    assert pres.economy["countries"][str(ref)]["currency"]["rate"] == 1.0
    assert pres.countries[str(ref)]["gdp"] == max(st["gdp"] for st in pres.countries.values())


def test_firms_are_rooted_in_the_world(any_world):
    pres, hist = any_world.present, any_world.history
    names = any_world.naming.data["firms"]
    firms = pres.economy["firms"]
    assert firms
    kinds = {f["kind"] for f in firms}
    assert kinds & {"mint", "treasury", "central_bank"}, "every state has an institution behind its money"
    for f in firms:
        assert str(f["country"]) in pres.countries
        s = hist.settlements[f["hq"]]
        assert s.ruined is None
        if f["kind"] == "trading_house":
            ev = hist.events[f["event"]]
            assert ev.type == "work" and ev.data["role"] == "merchant", "trading houses were founded in history"
        assert names[str(f["id"])]["name"]
    assert len({v["name"] for v in names.values()}) == len(names), "firm names are unique"


def test_payload_and_text_agree_with_the_model(modern_world):
    p = build_payload(modern_world)
    E = p["economy"]
    assert E and all(f["name"] for f in E["firms"])
    for c in p["entities"]["countries"]:
        if not c["stats"]:
            continue
        ec = E["countries"][str(c["id"])]
        assert f"{round(ec['budget']['debt_ratio'] * 100)}% of output" in c["text"]["finance"]
        exported = {g for g, v in ec["goods"].items() if v["exports"] > 0}
        assert set(c["stats"]["exports"]) <= exported, "profile exports match the trade model"
