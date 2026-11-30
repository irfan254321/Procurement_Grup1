"""Business phases owned by the seller agent."""

from finance import SCALE, VAT_RATE, record_cash_flow
from store_catalog import price_snapshot
from .analytics import observe_demand
from . import calendar
from .base import refresh_restock_holds, rupiah


def seller(ctx, w, c, p, q, rng, mode, opening):
    requested_product = p
    intent = c.get("visit_intent", "buy")
    if "calendar" in w and intent == "buy" and c.get("substitution_allowed") and c.get("buy") and p["units"]<q:
        alternatives=[item for item in w["products"] if item.get("category")==p.get("category") and item["name"]!=p["name"] and item["units"]>=q and item["retail_idr"]/SCALE*q<=c.get("total_budget",0)]
        if alternatives:
            replacement=min(alternatives,key=lambda item:item["retail_idr"])
            c.update(requested_product=p["name"],substituted_from=p["name"],product=replacement["name"],**price_snapshot(replacement))
            c["budget"]=c["total_budget"]/q
            p=replacement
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
    if sold or stock_shortage:
        substituted = sold if requested_product is not p else 0
        if substituted:
            observe_demand(requested_product,w["day"],q,sold=0,substituted_out=substituted)
            calendar.record(w,requested_product,"requested",q,c.get("id"))
            calendar.record(w,requested_product,"substituted_out",substituted,c.get("id"))
            calendar.record(w,p,"substituted_in",substituted,c.get("id"))
        observe_demand(p, w["day"], 0 if substituted else q, sold=sold, substituted_in=substituted)
        if not substituted:
            calendar.record(w,p,"requested",q,c.get("id"))
        calendar.record(w,p,"sold",sold,c.get("id"))
        calendar.record(w,p,"unfilled",q-sold,c.get("id"))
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
