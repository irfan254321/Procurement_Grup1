"""Business phases owned by the finance agent."""

from domain import MIN_MARKUP
from finance import vat, free_cash, record_cash_flow
from supply_chain import active_order, activate_order, summarize_purchase
from .base import hold_restock, record_receipt, restock_funds, rupiah
from .procurement_agent import mark_review, plan_amounts
from . import approval


def finance(ctx, w, c, p, q, rng, mode, opening):
    draft = w.get("procurement_drafts", {}).get(c.get("rfq_id"))
    if c.get("human_authorized"):
        issues = approval.problems(w, draft) if draft and draft["state"] == "approved" else ["Persetujuan tidak aktif."]
        if issues:
            if draft:
                draft.update(state="stale", reasons=issues, revision=draft["revision"] + 1)
            mark_review(w, "stale")
            ctx.record(w, "finance", "Rencana perlu revisi", " ".join(issues))
            w["phase"] = "buyer"
            return
    if not c.get("orders"):
        # A saved pre-upgrade quote can still complete without inventing freight.
        goods = round(c["agreed"] * c["restock"], 2)
        c["orders"] = [{"vendor": c["vendor"], "quantity": c["restock"],
                         "unit_cost": c["agreed"], "goods_cost": goods,
                         "freight": 0, "cost": goods, "vat": vat(goods),
                         "invoice": round(goods + vat(goods), 4), "lead_days": 1,
                         "route": {"name":"Penawaran tersimpan", "path":[c["vendor"],"Gudang BIZ"]}}]
    quantity = c.get("planned_quantity", c["restock"])
    amounts = plan_amounts(c["orders"])
    cost = c["total"] = amounts["cost"]
    cash_free = free_cash(w)
    invoice = amounts["invoice"]
    available = restock_funds(w)
    retail = c.get("purchase_retail", p["retail"])
    revenue = round(retail * quantity, 4)
    features = [cost,available,revenue]
    profit = round(revenue-cost,2)
    enough_cash = invoice <= cash_free - w["reserved"]
    enough_fund = invoice <= w["fund"]
    enough_profit = revenue >= round(cost*MIN_MARKUP,2)
    approved = enough_cash and enough_fund and enough_profit
    reasons = []
    if not enough_cash:
        reasons.append(f"Kas kurang {rupiah(invoice-cash_free+w['reserved'])} setelah kewajiban.")
    if not enough_fund:
        reasons.append(f"Anggaran kurang {rupiah(invoice-w['fund'])}.")
    if not enough_profit:
        reasons.append("Proyeksi laba kotor di bawah target 15% dari biaya beli.")
    model_agrees = ctx.predict("finance", features) == approved
    if not model_agrees:
        reasons.append("Prediksi model berbeda. Keputusan memakai perhitungan kas, anggaran, dan margin.")
    trace = c.setdefault("plan_trace", {})
    trace["finance"] = {
        **amounts, "fund": w["fund"], "available": available,
        "cash_after_reservations": round(cash_free - w["reserved"], 4),
        "shortfall": max(0, round(invoice - available, 4)), "revenue": revenue, "profit": profit,
        "minimum_markup": MIN_MARKUP - 1, "source": "finance",
        "checks": {"cash": enough_cash, "budget": enough_fund, "profit": enough_profit},
    }
    decision = trace["decision"] = {"state": "approved" if approved else "held", "tick": w["tick"],
                                    "reasons": (["Kas, anggaran, dan target laba terpenuhi."] if approved else []) + reasons}
    mark_review(w, decision["state"])
    if approved and c.get("rfq_id") and not c.get("human_authorized"):
        approval.submit(w, c)
        ctx.record(w, "finance", "Menunggu persetujuan Direktur BIZ",
                   "Rencana lolos pemeriksaan Keuangan dan menunggu keputusan manusia.", vector=features)
        w["phase"] = "buyer"
        return
    w["last_purchase"] = {"product":p["name"],"product_label":p.get("display_name", p["name"]),
                          "vendor":c["vendor"],"quantity":quantity,
                          "unit_cost":c["agreed"],"retail":retail,"cost":cost,
                          "revenue":revenue,"profit":profit,"available":available,"vat":vat(cost),"invoice":invoice,
                          "free_cash":cash_free,"fund":w["fund"],
                          "profit_per_unit":round(retail-c["agreed"],4),
                          "status":"Dana dicadangkan" if approved else "Ditahan"}
    detail = (f"{len(c['orders'])} pesanan pemasok · {quantity} unit · biaya barang dan ongkir {rupiah(cost)}. "
              f"Harga jual {rupiah(retail)}/unit · omzet jika semua laku {rupiah(revenue)} · laba kotor proyeksi {rupiah(profit)}. ")
    ctx.record(w,"finance","Pembelian disetujui" if approved else "Pembelian ditahan",
           detail + " ".join(reasons),vector=features)
    if approved:
        w["purchase_count"] += 1
        batch_id = f"PO-{w['purchase_count']:05d}"
        decision["po"] = batch_id
        c.update(batch_id=batch_id, planned_quantity=quantity)
        for index, order in enumerate(c["orders"]):
            order.update(id=f"{batch_id}-{index+1}", product=p["name"], product_label=p.get("display_name", p["name"]),
                         invoice_original=order["invoice"], dispatch_day=w["day"],
                         arrival_day=w["day"] + order["lead_days"],
                         deadline_day=c.get("deadline_day", w["day"] + c.get("deadline_days", 12)), status="reserved")
            supplier = w["suppliers"][order["vendor"]]
            supplier["stock"][p["name"]] -= order["quantity"]
            supplier["capacity_remaining"] -= order["quantity"]
        c["orders"].sort(key=lambda order: (order["arrival_day"], order["id"]))
        w["last_purchase"].update(batch_id=batch_id, orders=c["orders"])
        w["reserved"] = round(w["reserved"] + invoice, 4)
        w["fund"] = round(w["fund"]-invoice,4)
        activate_order(c, c["orders"][0])
        summarize_purchase(w)
        if draft := w.get("procurement_drafts", {}).get(c.get("rfq_id")):
            draft.update(state="committed", revision=draft["revision"] + 1, po=batch_id)
    elif not enough_cash or not enough_fund:
        hold_restock(w, p["name"], quantity, invoice, c.get("deadline_days", 12))
    else:
        p["retry_after"] = w["tick"]+18
        p["retry_reason"] = "margin"
    w["phase"] = "packing" if approved else "buyer"


def invoice_check(ctx, w, c, p, q, rng, mode, opening):
    accepted = c["received_quantity"]
    invoice = c.get("invoice", c["invoice_original"])
    if c["invoice_quantity"] != accepted or invoice != c["expected_invoice"]:
        order = active_order(w)
        if order:
            order["status"] = "invoice_hold"
            summarize_purchase(w)
        elif w.get("last_purchase"):
            w["last_purchase"].update(status="Pembayaran ditahan · menunggu koreksi faktur",
                                      invoice_original=c["invoice_original"])
        record_receipt(ctx, w, "finance", "Faktur ditahan",
                       f"Tagihan {c['invoice_quantity']} unit senilai {rupiah(invoice)}. Hasil pemeriksaan "
                       f"gudang dan harga pesanan hanya mendukung {accepted} unit senilai "
                       f"{rupiah(c['expected_invoice'])}. Keuangan meminta faktur pengganti.", "invoice_hold")
        w["phase"] = "invoice_correction"
        return
    w["fund"] = round(w["fund"] + c["invoice_original"] - invoice, 4)
    cost = c["accepted_cost"]
    w["tax"]["input_vat"] = round(w["tax"]["input_vat"] + invoice - cost, 4)
    previous_cash = w["cash"]
    w["cash"] = round(w["cash"] - invoice, 4)
    record_cash_flow(w,previous_cash,"supplier_payments")
    w["reserved"] = round(w["reserved"] - c["invoice_original"], 4)
    order = active_order(w)
    if order:
        order.update(status="paid", paid_invoice=invoice, paid_day=w["day"])
        summarize_purchase(w)
    elif w.get("last_purchase"):
        w["last_purchase"]["status"] = "Faktur dibayar · stok diterima"
    record_receipt(ctx, w, "finance", "Faktur dibayar",
                   f"Pesanan, hasil pemeriksaan gudang, dan faktur cocok untuk {accepted} unit yang dapat "
                   f"ditagihkan. Keuangan membayar {rupiah(invoice)} kepada {c['vendor']}.", "paid")
    pending = [candidate for candidate in c.get("orders", []) if candidate["status"] != "paid"]
    if pending:
        activate_order(c, min(pending,key=lambda order:(order['arrival_day'],order['id'])))
        w["phase"] = "receive"
    else:
        if c.get("orders"):
            w["purchase_orders"] = [*w.get("purchase_orders", [])[-49:], w["last_purchase"]]
        w["phase"] = "buyer"
