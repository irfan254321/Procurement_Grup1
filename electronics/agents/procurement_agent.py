"""Business phases owned by the procurement agent."""

from domain import MIN_MARKUP
from finance import free_cash
from supply_chain import allocate_orders, carrier_quote_options, quote_routes
from predictive import completed_demand_rows, probability
from .availability import online
from .base import hold_restock, restock_funds, rupiah
from .analytics import forecast_demand
from math import ceil
from .fulfillment import purchases


def mark_review(world, state):
    """Publish a visual cue without exposing the contents of the RFQ."""
    prior = world.get("procurement_review") or {}
    start = prior["start_tick"] if state != "review" and prior.get("state") == "review" else world["tick"]
    world["procurement_review"] = {"start_tick": start, "tick": world["tick"], "state": state}


def plan_amounts(orders):
    return {key: round(sum(order[key] for order in orders), 4)
            for key in ("goods_cost", "freight", "cost", "vat", "invoice")}


def _plan_restock(world, case, product, opening):
    """Prepare the quantity recommendation and its recorded dataset evidence."""
    demand = case.get("demand", 0)
    lead = min((supplier["lead_days"] for name, supplier in world["suppliers"].items()
                if supplier.get("lead_days") and online(world, name)), default=1)
    forecast = forecast_demand(product, world["day"], lead)
    # Legacy saves have day-sized turns and no partially completed business day.
    observations = completed_demand_rows(product,world["day"] + int("calendar" not in world))
    observed = len(observations)
    forecast["observation_days"] = observed
    incoming_orders = {order['id']:order for batch in [*purchases(world),world.get('last_purchase') or {}]
                       for order in batch.get('orders',[]) if order.get('id')}
    incoming = sum(order['quantity'] for order in incoming_orders.values()
                   if order.get('product') == product['name'] and 'received_quantity' not in order)
    recommendation = max(6, 12-product["units"], demand-product["units"])
    method = "Target stok awal"
    if observed >= 7:
        target = max(forecast["dynamic_rop"] + ceil(forecast["forecast_3_days"]), demand)
        recommendation = max(1, target-product["units"]-incoming)
        method = "ROP dinamis + prakiraan 3 hari"
    explicit_quantity = "restock" in case
    case.setdefault("restock", min(40 if opening == "supply" else 14,
                                recommendation))
    case.setdefault("deadline_days", 12)
    case.setdefault("deadline_day", case["planning_day"] + case["deadline_days"])
    case["plan_trace"] = {"need": {
        "rfq_tick": world["tick"], "day": case["planning_day"],
        "stock_at_request": case.get("stock_snapshot"), "stock_at_rfq": product["units"],
        "requested_units": case["restock"], "deadline_days": case["deadline_days"],
        "revises": case.get('revises'), "previous_deadline_day": case.get('previous_deadline_day'),
        "refresh_reason": case.get('refresh_reason'),
        "reason": (f"Usulan {case['restock']} unit; stok {product['units']} unit, PO belum diterima {incoming} unit, "
                   f"prakiraan 3 hari {forecast['forecast_3_days']:.1f} unit, ROP {forecast['dynamic_rop']} unit. "
                   f"Dasar: {method}, {observed} hari pengamatan lengkap."
                   + (" Jumlah mengikuti kebutuhan eksplisit atau rencana sebelumnya." if explicit_quantity else "")),
        "dataset": {"source": product.get("history_source","Riwayat permintaan BIZ"), "observation_days": observed,
                    "forecast": forecast, "stock": product["units"], "incoming": incoming,
                    "requested": sum(row["requested"] for row in observations.values()),
                    "sold": sum(row.get("sold",0) for row in observations.values()),
                    "unfilled": sum(row.get("unfilled",0) for row in observations.values()),
                    "quantity_override": explicit_quantity,
                    "method": method, "recommended_units": min(40 if opening == "supply" else 14, recommendation)},
    }}


def _vendor_priority(world, case, product, vendor):
    """Score and annotate a candidate without changing the sorting policy."""
    quantity = min(case["restock"],vendor["capacity"])
    routes = quote_routes(world,vendor["name"],quantity,vendor["price"]) if quantity > 0 else []
    feasible = [route for route in routes if route["online"] and route["capacity"] >= quantity
                and route["lead_days"] <= case["deadline_days"]]
    if not feasible:
        vendor["priority_prediction"] = {"eligible":False,"reason":"Tidak ada rute layak atau kapasitas tersedia."}
        return (True,True,vendor["price"],vendor["name"])
    route = min(feasible,key=lambda route:(route["lead_days"],route["late_probability"],
                route["fixed_freight"]+route["unit_freight"]*quantity))
    features = [vendor["price"]/max(.01,product["reference"]),vendor["capacity"]/max(1,case["restock"]),
                route["late_probability"],route["lead_days"]/max(1,case["deadline_days"])]
    priority = probability("priority",features,.5) >= .5
    vendor["priority_prediction"] = dict(model="SVM",eligible=True,preferred=priority,features=features,
        late_probability=route["late_probability"],lead_days=route["lead_days"])
    return (False,not priority,vendor["price"],vendor["name"])


def procurement(ctx, w, c, p, q, rng, mode, opening):
    c.setdefault("product_label", p.get("display_name", p["name"]))
    if c.get('revises') and not c.get('rfq_id'):
        c['planning_day'] = w['day']
        if c.get('deadline_day') is not None:
            c['deadline_days'] = max(0, c['deadline_day']-w['day'])
    c.setdefault("rfq_id", f"RFQ-{w['tick']:06d}")
    c.setdefault("planning_day", w["day"])
    _plan_restock(w, c, p, opening)
    candidates = [{**v, "capacity": min(w["suppliers"][v["name"]]["capacity_remaining"],
                                        w["suppliers"][v["name"]]["stock"][p["name"]], c["restock"])}
                  for v in p["vendors"] if v["name"] in w["suppliers"] and online(w,v["name"])]
    c.update(candidates=sorted(candidates, key=lambda vendor: _vendor_priority(w, c, p, vendor)), vendor_index=0, offers=[],
             ceiling=round(min(p["reference"]*1.08, p["retail"]/MIN_MARKUP), 2),
             planned_quantity=c["restock"])
    if not candidates:
        mark_review(w, "no_offer")
        c["plan_trace"]["decision"] = {"state": "no_offer", "tick": w["tick"],
                                        "reasons": ["Tidak ada pemasok yang tersedia saat permintaan dibuat."]}
        ctx.record(w, "procurement", "Pemasok sedang tutup", f"{p.get('display_name', p['name'])} menunggu pemasok kembali online.")
        p["retry_after"] = w["tick"] + 8
        p["retry_reason"] = "supplier_unavailable"
        w["phase"] = "buyer"
        return
    v = c["candidates"][0]
    ctx.record(w, "procurement", "Permintaan penawaran",
           f"{c['restock']} × {p.get('display_name', p['name'])} · {len(candidates)} vendor diundang.",
           vector=[v["price"], p["reference"], v["capacity"], min(c["restock"], v["capacity"])])
    w["phase"] = "vendor_open"


def compare(ctx, w, c, p, q, rng, mode, opening):
    c.setdefault("deadline_days", 12)
    quantity = c.get("planned_quantity", c["restock"])
    available = restock_funds(w)
    cost_limit = round(c.get("purchase_retail", p["retail"]) * quantity, 4) / MIN_MARKUP
    plan = allocate_orders(c["offers"], quantity, available, c["deadline_days"],
                           cost_limit=cost_limit)
    if plan:
        c.update(orders=plan, vendor=plan[0]["vendor"],
                 agreed=round(sum(order["goods_cost"] for order in plan)/quantity, 4))
        amounts = plan_amounts(plan)
        c["planned_money"] = {key: amounts[key] for key in ("goods_cost","freight","vat","invoice")}
        mark_review(w, "review")
        def route_label(order):
            route = order["route"]
            return " ".join(part for part in (route.get("carrier"), route["name"]) if part)

        ctx.record(w, "procurement", "Vendor terpilih",
               " · ".join(f"{order['vendor']}: {order['quantity']} unit via {route_label(order)} ({order['lead_days']} hari simulasi)" for order in plan)
               + f". Alokasi memenuhi {quantity} unit dengan biaya termasuk ongkir/PPN dan prior risiko; tenggat {c['deadline_days']} hari.")
        w["history"][0].update(vendor=plan[0]["vendor"], allocations=plan)
        w["phase"] = "carrier_quote"
    else:
        cheapest = allocate_orders(c["offers"], quantity, float("inf"), c["deadline_days"],
                                   risk_weight=0, cost_limit=cost_limit)
        if cheapest:
            required = round(sum(order["invoice"] for order in cheapest), 4)
            hold_restock(w, p["name"], quantity, required, c["deadline_days"])
            amounts = plan_amounts(cheapest)
            revenue = round(c.get("purchase_retail", p["retail"]) * quantity, 4)
            trace = c.setdefault("plan_trace", {})
            trace["funding_option"] = cheapest
            trace["finance"] = {**amounts, "available": available, "fund": w["fund"],
                                 "cash_after_reservations": round(free_cash(w) - w["reserved"], 4),
                                 "shortfall": round(required - available, 4), "revenue": revenue,
                                 "profit": round(revenue - amounts["cost"], 2),
                                 "minimum_markup": MIN_MARKUP - 1, "source": "allocation"}
            trace["decision"] = {"state": "held", "tick": w["tick"],
                                 "reasons": [f"Dana kurang {rupiah(required - available)} untuk rencana termurah yang layak."]}
            mark_review(w, "held")
            ctx.record(w, "finance", "Pembelian ditahan",
                   f"{p.get('display_name', p['name'])} · {quantity} unit. Rencana termurah memerlukan {rupiah(required)} termasuk ongkir dan PPN. Dana tersedia {rupiah(available)}.")
        else:
            c.setdefault("plan_trace", {})["decision"] = {
                "state": "no_offer", "tick": w["tick"],
                "reasons": ["Tidak ada kombinasi yang memenuhi jumlah, tenggat, dan target laba."],
            }
            mark_review(w, "no_offer")
            ctx.record(w, "procurement", "Tidak tercapai kesepakatan",
                   f"Tidak ada kombinasi lengkap {quantity} unit yang memenuhi kapasitas, tenggat, dan target laba. Restok ditunda 18 giliran.")
            p["retry_after"] = w["tick"]+18
            p["retry_reason"] = "no_feasible_offer"
        w["phase"] = "buyer"


def carrier_quote(ctx, w, c, p, q, rng, mode, opening):
    lots = carrier_quote_options(c["orders"], c["offers"], c["deadline_days"])
    detail = " · ".join(f"{lot['vendor']}: {lot['selected_carrier']} {lot['selected_service']}" for lot in lots)
    ctx.record(w, "procurement", "Bandingkan penawaran logistik",
           f"{detail}. Jarak, ongkir, kapasitas, tenggat, dan risiko menentukan rute sebelum diajukan ke Keuangan.")
    w["history"][0].update(
        vendor=lots[0]["vendor"], carrier=lots[0]["selected_carrier"],
        carrier_quote={"product": p["name"], "product_label": p.get("display_name", p["name"]), "quantity": c["planned_quantity"],
                       "deadline_days": c["deadline_days"], "orders": lots},
    )
    w["phase"] = "finance"
