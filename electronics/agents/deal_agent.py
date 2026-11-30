"""Business phases owned by the deal agent."""

from supply_chain import quote_routes
from .base import NEGOTIATION_ROUNDS, meeting, rupiah


def predicted_counter(case, baseline):
    """Choose a feasible offer using predicted acceptance and failed-round cost."""
    from predictive import probabilities
    lower, upper = case["floor"], min(case["ask"],case["ceiling"])
    if lower > upper or case["cap"] <= 0:
        return baseline, None
    quantity = case.get("quote_quantity",case["restock"])
    prices = {round(lower+(upper-lower)*i/8,2) for i in range(9)}
    prices.add(round(min(upper,max(lower,baseline)),2))
    # Missing/corrupt artifacts use the established offer formula, never invented predictions.
    prices = sorted(price for price in prices if lower <= price <= upper)
    if not prices:
        return baseline, None
    vectors = [[price/max(.01,lower),quantity/case["cap"],case["round"]] for price in prices]
    chances = probabilities("response",vectors,None)
    if any(chance is None for chance in chances):
        return baseline, None
    options = []
    penalty = max(.01,case["ceiling"]-lower)*(1+.5*case["round"])
    for price,features,chance in zip(prices,vectors,chances):
        expected_cost = price + (1-chance)*penalty
        options.append((expected_cost,price,chance,features))
    if not options:
        return baseline, None
    expected_cost,price,chance,features = min(options)
    return price, dict(model="KNN",probability=round(chance,6),features=features,
        offer=price,expected_cost=round(expected_cost,4),candidates=len(options),
        method="Harga tawaran + risiko putaran gagal")


def counter(ctx, w, c, p, q, rng, mode, opening):
    c["round"] += 1
    c["counter"] = round(min(c["ceiling"],c["ask"]*(.86+.045*c["round"])),2)
    if "calendar" in w:
        c["counter"],c["response_prediction"] = predicted_counter(c,c["counter"])
    ctx.record(w, "deal", f"Putaran {c['round']} · tawar balik",
           f"PT. Biz Indonesia Market menawarkan {rupiah(c['counter'])} per unit kepada {c['vendor']}.",
           vector=[c["counter"], c["ceiling"], c["floor"]])
    if "calendar" in w:
        w["history"][0]["response_prediction"] = c["response_prediction"]
    meeting(w, "buyer", "counter", c["counter"])
    w["phase"] = "vendor_reply"


def vendor_result(ctx, w, c, p, q, rng, mode, opening):
    price = c.get("agreed", c["ask"])
    terms = [price, c["ceiling"], c["floor"]]
    accepted = ("agreed" in c and c["floor"] <= price <= c["ceiling"]
                and ("calendar" in w or c["round"] >= NEGOTIATION_ROUNDS or ctx.predict("deal", terms)))
    routes = quote_routes(w, c["vendor"], c.get("quote_quantity", c["restock"]), price) if accepted else []
    c["offers"].append({"vendor":c["vendor"], "price":price, "accepted":accepted,
                        "capacity":c["cap"], "routes":routes})
    ctx.record(w, "deal", "Vendor sepakat" if accepted else "Negosiasi vendor berakhir",
           f"{c['vendor']} · {rupiah(price)} per unit. " + ("Harga yang disepakati masuk daftar penawaran final." if accepted else "Tidak tercapai kesepakatan."),
           vector=terms)
    meeting(w, "buyer", "accept" if accepted else "reject", price)
    c["vendor_index"] += 1
    w["phase"] = "vendor_open" if c["vendor_index"] < len(c["candidates"]) else "compare"
