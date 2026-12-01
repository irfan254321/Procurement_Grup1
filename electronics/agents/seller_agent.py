"""Business phases owned by the seller agent."""

from finance import SCALE, VAT_RATE, record_cash_flow
from store_catalog import price_snapshot
from .analytics import observe_demand
from . import calendar
from .base import refresh_restock_holds, rupiah


def _substitute_product(world, case, product, quantity, intent):
    """Select the same affordable in-stock substitute within the category."""
    if "calendar" in world and intent == "buy" and case.get("substitution_allowed") and case.get("buy") and product["units"]<quantity:
        alternatives=[item for item in world["products"] if item.get("category")==product.get("category") and item["name"]!=product["name"] and item["units"]>=quantity and item["retail_idr"]/SCALE*quantity<=case.get("total_budget",0)]
        if alternatives:
            replacement=min(alternatives,key=lambda item:item["retail_idr"])
            case.update(requested_product=product["name"],substituted_from=product["name"],product=replacement["name"],**price_snapshot(replacement))
            case["budget"]=case["total_budget"]/quantity
            product=replacement
    return product


def _observe_purchase_demand(world, case, product, requested_product, quantity, sold, stock_shortage):
    """Record requested, substituted, sold, and unfilled demand once."""
    if sold or stock_shortage:
        substituted = sold if requested_product is not product else 0
        if substituted:
            observe_demand(requested_product,world["day"],quantity,sold=0,substituted_out=substituted)
            calendar.record(world,requested_product,"requested",quantity,case.get("id"))
            calendar.record(world,requested_product,"substituted_out",substituted,case.get("id"))
            calendar.record(world,product,"substituted_in",substituted,case.get("id"))
        observe_demand(product, world["day"], 0 if substituted else quantity, sold=sold, substituted_in=substituted)
        if not substituted:
            calendar.record(world,product,"requested",quantity,case.get("id"))
        calendar.record(world,product,"sold",sold,case.get("id"))
        calendar.record(world,product,"unfilled",quantity-sold,case.get("id"))


def seller(ctx, w, c, p, q, rng, mode, opening):
    requested_product = p
    intent = c.get("visit_intent", "buy")
    p = _substitute_product(w, c, p, q, intent)
    quote = c if "quoted_retail_idr" in c else price_snapshot(p)
    retail = quote["quoted_retail"]
    unit_gross = quote["quoted_retail_idr"] / SCALE
    features = [p["units"],q,retail]
    can_sell = p["units"] >= q if "calendar" in w else ctx.predict("seller",features)
    wants_to_buy = intent == "buy" and c["buy"] and round(c.get("budget", unit_gross), 4) >= unit_gross
    # A model prediction can miss the equality boundary. Exact shelf stock
    # can fill the entire order, including the last unit of a particular SKU.
    stock_exact = p["units"] == q
    sold = q if wants_to_buy and p["units"] >= q and (can_sell or stock_exact) else 0
    stock_shortage = wants_to_buy and p["units"] < q
    _observe_purchase_demand(w, c, p, requested_product, q, sold, stock_shortage)
    customer = "Pelanggan "+str(c["id"]) if "id" in c else "Pelanggan"
    if sold:
        title, status = "Penjualan berhasil", "Terlayani"
    elif stock_shortage:
        title, status = ("STOK KOSONG", "Stok kosong") if not p["units"] else ("Stok tidak cukup", "Stok tidak cukup")
        c["stock_shortage"] = True
    elif intent == "browse":
        title, status = "Selesai melihat produk", "Selesai lihat-lihat"
    elif intent == "consult":
        title, status = "Konsultasi selesai", "Konsultasi selesai"
    elif not wants_to_buy:
        title, status = "Pelanggan batal", "Tidak jadi beli"
    else:
        title, status = "Penjual menunda pesanan", "Tidak dilayani"
    if "id" in c:
        previous_results = [result for result in w["customer_results"] if result["id"] != c["id"]]
        w["customer_results"] = [{"id":c["id"],"product":p["name"],"requested_product":requested_product["name"],"status":status,"visit_intent":intent},
                                 *previous_results[:19]]
    ctx.record(w,"seller",title,
           f"{customer} · {p.get('display_name', p['name'])} · pesan {q} · tersedia {p['units']} · {status}.",
           vector=features)
    if stock_shortage:
        w["history"][0]["detail"] += " Transaksi ditutup."
    if "id" in c:
        w["history"][0]["customer"] = dict(c)
    if sold:
        total = quote["quoted_retail_idr"] * sold / SCALE
        revenue = round(total / (1 + VAT_RATE), 4)
        cost = round(sold*p["cost"], 4)
        sale = {"customer":c.get("id"), "product":p["name"], "product_label": p.get("display_name", p["name"]),
                "quantity":sold, "retail":retail, "requested_product":requested_product["name"],
                "retail_idr": quote["quoted_retail_idr"], "unit_cost": p["cost"], "revenue": revenue,
                "cost": cost, "profit": round(revenue - cost, 4), "vat": round(total - revenue, 4), "total": total}
        sale["reinvested"] = round(max(0, sale["profit"]) * .5, 4)
        working_capital = min(revenue, cost)
        w["fund"] = round(w["fund"] + working_capital + sale["reinvested"], 4)
        w["reinvested"] = round(w["reinvested"] + sale["reinvested"], 4)
        w["tax"]["output_vat"] = round(w["tax"]["output_vat"] + sale["vat"], 4)
        w["last_sale"] = sale
        if not can_sell and stock_exact:
            w["history"][0]["detail"] += " Stok fisik pas dengan jumlah yang dipesan."
        w["history"][0]["detail"] += (
            f" Total pelanggan {rupiah(sale['total'])} termasuk PPN {rupiah(sale['vat'])} · Omzet {rupiah(revenue)} · HPP {rupiah(cost)} · laba kotor {rupiah(sale['profit'])}."
            f" Modal {rupiah(working_capital)} dan laba {rupiah(sale['reinvested'])} dialokasikan ke dana restok."
        )
        p["units"] -= sold
        calendar.record(w,p,"sale",0,c.get("id"),revenue=revenue)
        previous_cash = w["cash"]
        w["cash"] = round(w["cash"]+sale["total"],4)
        record_cash_flow(w,previous_cash,"customer_receipts")
        w["sales"] = round(w["sales"]+revenue,4)
        w["cogs"] = round(w["cogs"]+cost,4)
        refresh_restock_holds(w)
        c["quantity"] = 0
    # Only purchase attempts reach inventory checks. Browsing and consultation
    # have no effect on demand, reservations, or reordering.
    w["phase"] = "buyer" if intent in {"browse", "consult"} else "stock"
