"""Business phases owned by the buyer agent."""

from store_catalog import price_snapshot, sale_unit_price
from .base import restock_funds, rupiah
from .approval import resume, open_product
from . import calendar


def arrive(ctx, w, rng, mode, count=None):
    products = w["products"]
    first = next((p for p in products if not p["units"]), products[0])
    queue = w["queue"]
    for index in range(count if count is not None else rng.randint(2,4)):
        p = first if index == 0 and mode in ("stock","cash") else rng.choice(products)
        if "calendar" in w:
            from datasets.behavior import preference
            p=rng.choices(products,weights=[preference(item.get("category",item["name"]),w["day"]%7) for item in products])[0]
        persona=rng.choice(["Pribadi","Kantor","Usaha kecil"]) if "calendar" in w else "Pribadi"
        q = rng.randint(1,2) if "calendar" in w and persona=="Pribadi" else rng.randint(2,6) if "calendar" in w and persona=="Usaha kecil" else rng.randint(1,4)
        premium = 1.35 if mode in ("stock","cash") else rng.uniform(.94,1.32)
        budget = round(p["retail"]*premium,2)
        price_to_customer = sale_unit_price(p)
        # Both monetary features share the legacy category price scale learned
        # by the buyer model. Customer budgets and payment use the SKU prices.
        model_scale = p.get("buyer_model_anchor", p["retail"]) / p["retail"]
        prediction = (budget >= price_to_customer) if "calendar" in w else ctx.predict("buyer", [price_to_customer * model_scale, budget * model_scale, q])
        w["customer_count"] += 1
        buys = budget >= price_to_customer and prediction
        visit_intent = "buy" if buys and rng.random() < .75 else "browse" if w["customer_count"] % 2 else "consult"
        queue.append({"id":w["customer_count"],"product":p["name"],"quantity":q,"mode":mode, **price_snapshot(p),
                      "budget":budget,"total_budget":round(budget*q,4),"prediction":prediction,"buy":buys,"visit_intent":visit_intent,
                      "persona":persona,"substitution_allowed":rng.random()<.4,"arrival_day":w["day"],"arrival_minute":w.get("calendar",{}).get("minute",480),"patience_minutes":rng.choice([60,120,180])})
        calendar.record(w,p,"visitors",1,w["customer_count"])
    product_names = {product["name"]: product.get("display_name", product["name"]) for product in products}
    if ctx is None:return
    ctx.record(w,"buyer",f"{len(queue)} pelanggan datang",
           " · ".join(f"Pelanggan {c['id']} mencari {c['quantity']} × {product_names[c['product']]}" for c in queue))
    w["history"][0]["customers"] = [dict(customer) for customer in queue]


def buyer(ctx, w, c, p, q, rng, mode, opening):
    if resume(w):
        return
    if w["queue"]:
        w["case"] = w["queue"].pop(0)
        w["phase"] = "seller"
        return
    available = restock_funds(w)
    for product, hold in w["restock_holds"].items():
        if open_product(w, product):
            continue
        if available >= hold["required"]:
            w["case"] = {"product": product, "quantity": 0, "restock": hold["quantity"], "buy": False,
                         "deadline_days": hold.get("deadline_days", 12)}
            del w["restock_holds"][product]
            ctx.record(w, "finance", "Dana restok tersedia",
                   f"{product} · Dana tersedia {rupiah(available)}. Pengadaan {hold['quantity']} unit dilanjutkan.")
            w["phase"] = "procurement"
            return
    # Preserve the cash-opening recovery: retail from available stock funds the
    # first held laptop buy before other newly introduced SKUs spend the budget.
    recovering_opening = opening == "cash" and not w.get("purchase_count") and "Laptop" in w["restock_holds"]
    eligible = [name for name in w["restock_requests"] if not open_product(w, name)]
    if eligible and not recovering_opening:
        product = eligible[0]
        w["case"] = w["restock_requests"].pop(product)
        w["phase"] = "procurement"
    else:
        if "calendar" not in w:
            w["day"] += 1
            arrive(ctx, w,rng,opening)
        else:
            ctx.record(w,"buyer","Toko buka" if w["calendar"]["store_open"] else "Toko tutup", "Jam pelayanan BIZ Store 08.00–17.00.")
    return
