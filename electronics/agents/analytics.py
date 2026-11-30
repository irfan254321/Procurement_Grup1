from math import ceil, sqrt

from finance import VAT_RATE
from .availability import held_partner


def observe_demand(product, day, units, sold=None, *, substituted_in=0, substituted_out=0):
    """Keep intended-SKU demand separate from fulfilled-SKU sales.

    Per SKU: requested + substituted_in = sold + unfilled + substituted_out.
    A successful substitution therefore creates one request and one sale in total.
    """
    if units <= 0 and not sold and not substituted_in and not substituted_out:
        return
    days = product.setdefault("demand_observations", {})
    key = str(day)
    days[key] = days.get(key, 0) + units
    if sold is not None:
        dataset = product.setdefault("demand_dataset", {})
        row = dataset.setdefault(key, {"requested": 0, "sold": 0, "unfilled": 0})
        row["requested"] += units
        row["sold"] += sold
        row["unfilled"] += max(0, units + substituted_in - sold - substituted_out)
        for field, value in (("substituted_in", substituted_in), ("substituted_out", substituted_out)):
            if value:
                row[field] = row.get(field, 0) + value
    for key in list(days):
        if int(key) < day - 29:
            del days[key]


def forecast_demand(product, day, lead_days=1):
    rows = product.get("demand_observations", {})
    day = max(day, max(map(int, rows), default=day))
    average = variance = 0.0
    if rows:
        first = max(min(map(int, rows)), day - 29)
        average = rows.get(str(first), 0)
        for observed_day in range(first+1, day+1):
            delta = rows.get(str(observed_day), 0) - average
            average += .3 * delta
            variance = .7 * (variance + .3 * delta**2)
    lead_days = max(1, min(12, lead_days))
    safety = ceil(1.65 * sqrt(variance * lead_days))
    from predictive import demand_prediction, completed_demand_rows
    predicted=demand_prediction(product,day)
    use_model=predicted is not None
    demand=predicted if use_model else average
    return {"method":"Gradient Boosting Regressor" if use_model else "EWMA · riwayat belum cukup","source":"simulation", "product": product["name"], "daily_ewma": round(average, 3), "forecast_3_days": round(demand*3, 3),
            "safety_stock": safety, "dynamic_rop": max(3, ceil(demand*lead_days)+safety),
            "lead_days": lead_days, "observation_days": len(completed_demand_rows(product,day)) if "demand_dataset" in product else len(rows)}


def observe_delivery(supplier, ordered, damaged, actual_day, eta):
    if supplier is None or ordered <= 0:
        return
    data = supplier.setdefault("scorecard", {"shipments": 0, "on_time": 0, "units": 0, "defects": 0})
    data["shipments"] += 1
    data["on_time"] += int(actual_day <= eta)
    data["units"] += ordered
    data["defects"] += damaged


def vendor_scorecard(supplier, prior=.1, strength=10):
    data = supplier.get("scorecard", {})
    shipments = data.get("shipments", 0)
    on_time = data.get("on_time", 0)
    units = data.get("units", 0)
    defects = data.get("defects", 0)
    posterior = (prior*strength + shipments-on_time)/(strength+shipments)
    rate = defects/units if units else 0
    grade = "A" if posterior < .15 and rate <= .025 else "B" if posterior < .30 and rate <= .10 else "C"
    return {"shipments": shipments, "on_time": on_time, "otd": round(on_time/shipments, 4) if shipments else None,
            "units": units, "defects": defects, "defect_rate": round(rate, 4) if units else None,
            "posterior_risk": round(posterior, 6), "grade": grade if shipments else None}


def procurement_outputs(world, case, history):
    orders = case.get("orders", [])
    quantity = case.get("planned_quantity", case.get("restock", 0))
    day = case.get("planning_day", world["day"])
    deadline = day + case.get("deadline_days", 12)
    blocked = held_partner(world,world["phase"],case)
    lots = []
    for index, order in enumerate(orders, 1):
        route = order.get("route", {})
        dispatch = order.get("dispatch_day", day)
        eta = order.get("arrival_day", dispatch + order.get("lead_days", 1))
        status = order.get("status", "planned")
        carrier = route.get("carrier")
        lots.append({"order_key": order.get("id", f"lot-{index}"), "vendor": order["vendor"],
                     "product": case.get("product"), "product_label": case.get("product_label"),
                     "carrier": carrier, "service": route.get("name"), "units": order["quantity"],
                     "dispatch_day": dispatch, "eta_day": eta, "deadline_day": order.get("deadline_day", deadline),
                     "distance": route.get("distance"), "delivery_route": [name for name in
                         (carrier, order["vendor"], "Gudang BIZ") if name],
                     "gps_iot_status": f"Menunggu {blocked} online" if blocked and status in {"reserved","packing"} else
                         "Dalam perjalanan" if status=="shipping" else
                         "Tiba di Gudang BIZ" if status in {"inspected","invoice_hold","corrected","paid"} else
                         "Estimasi sebelum persetujuan" if not case.get("batch_id") else "Menunggu armada",
                     "invoice_status": status})
    total = lambda key: round(sum(order.get(key, 0) for order in orders), 4)
    cost = case.get("planned_money") or {key: total(key) for key in ("goods_cost","freight","vat","invoice")}
    eta = max((lot["eta_day"] for lot in lots), default=None)
    allocated = sum(order["quantity"] for order in orders)
    accepted = sum(order.get("received_quantity", 0) for order in orders)
    damaged = sum(order.get("damaged_quantity", 0) for order in orders)
    paid = sum(order.get("status") == "paid" for order in orders)
    return {
        "purchase_plan": {"product": case.get("product"), "product_label": case.get("product_label"),
                          "requested_units": quantity, "allocated_units": allocated,
                          **cost, "vat_rate": VAT_RATE, "currency": "IDR", "rupiah_multiplier": 10000,
                          "formula": "C = Σ(q × harga satuan); faktur PO = C + ongkir + PPN"},
        "supplier_allocation": {"source_system": "Oracle SCM · Vendor (simulasi)",
                                "split": len(orders)>1, "lots": [
                                    {"vendor": o["vendor"], "units": o["quantity"], "carrier": o.get("route",{}).get("carrier")}
                                    for o in orders]},
        "negotiation_history": {"rounds": [r for r in history if r["kind"]=="negotiation"],
                                "carrier_quotes": [r for r in history if r["kind"]=="carrier_quote"]},
        "delivery_schedule": {"tracking_source": "GPS/IoT Fleet (simulasi)", "lots": lots},
        "projected_completion": {"completion_day": eta, "margin_days": deadline-eta if eta is not None else None,
                                 "fulfillment_percent": round(100*allocated/quantity, 2) if quantity else 0,
                                 "accepted_units": accepted, "damaged_units": damaged,
                                 "realized_percent": round(100*accepted/quantity, 2) if quantity else 0,
                                 "paid_invoices": paid, "total_invoices": len(orders),
                                 "invoice_status": "paid" if orders and paid==len(orders) else
                                     "invoice_hold" if any(o.get("status")=="invoice_hold" for o in orders) else "pending"},
    }
