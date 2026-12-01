"""Run a single business phase under the orchestrator's turn context."""

from random import Random

from finance import initialize_finance, record_cash_flow, record_trade_result
from supply_chain import refresh_supply
from . import buyer_agent, seller_agent, stock_agent, procurement_agent, vendor_agent, deal_agent, finance_agent
from .base import DecisionContext, customer_state
from .availability import held_partner
from .approval import refresh_expired
from .turn_memory import TurnMemory
from . import calendar
from .fulfillment import schedule


PHASES = {
    "buyer": ("buyer", buyer_agent.buyer),
    "seller": ("seller", seller_agent.seller),
    "stock": ("stock", stock_agent.stock),
    "receive": ("stock", stock_agent.receive),
    "procurement": ("procurement", procurement_agent.procurement),
    "compare": ("procurement", procurement_agent.compare),
    "carrier_quote": ("procurement", procurement_agent.carrier_quote),
    "vendor_open": ("vendor", vendor_agent.vendor_open),
    "vendor_reply": ("vendor", vendor_agent.vendor_reply),
    "packing": ("vendor", vendor_agent.packing),
    "shipping": ("vendor", vendor_agent.shipping),
    "invoice_correction": ("vendor", vendor_agent.invoice_correction),
    "counter": ("deal", deal_agent.counter),
    "vendor_result": ("deal", deal_agent.vendor_result),
    "finance": ("finance", finance_agent.finance),
    "invoice_check": ("finance", finance_agent.invoice_check),
}


def run_turn(w, mode, *, predict, model_name, migrate, memory=None):
    initialize_finance(w)
    previous_sales, previous_cogs, previous_cash = w["sales"], w["cogs"], w["cash"]
    customer_state(w)
    migrate(w)
    case, purchase = w.get("case") or {}, w.get("last_purchase") or {}
    if case.get("batch_id") and case["batch_id"] == purchase.get("batch_id"):
        case["orders"] = purchase["orders"]
    w["tick"] += 1
    if "calendar" in w:
        calendar.advance(w)
        calendar.arrivals(w,w.get("opening",mode))
    refresh_supply(w)
    schedule(w)
    rng = Random(9821 + w["tick"])
    mode = w.get("mode", mode)
    opening = w.get("opening", mode)
    phase = w["phase"]
    case = w["case"]
    if phase=="deal" or phase in ("vendor_open", "counter", "vendor_reply", "vendor_result", "compare") and not (case or {}).get("planned_quantity"):
        phase = "procurement"
    role, execute = PHASES[phase]
    product = next((p for p in w["products"] if p["name"] == (case or {}).get("product")), None)
    quantity = (case or {}).get("quantity", 0)
    clock=w.get("calendar")
    retail_active = clock and clock["store_open"] and phase not in {"buyer","seller","stock"} and w["queue"]
    recorder = TurnMemory(memory,w,[role,"orchestrator",*(["seller","stock"] if retail_active else [])])
    context = DecisionContext(predict, model_name, recorder.recalled)
    # Retail remains independent while a procurement/shipment occupies the main phase.
    if retail_active:
        saved_case,saved_phase=w["case"],w["phase"]
        customer=w["queue"].pop(0)
        item=next(p for p in w["products"] if p["name"]==customer["product"])
        w["case"]=customer
        retail_quantity = customer["quantity"]
        seller_agent.seller(context,w,customer,item,retail_quantity,rng,mode,opening)
        recorder.capture("seller",customer,retail_quantity)
        stock_agent.stock(context,w,customer,item,0,rng,mode,opening)
        recorder.capture("stock",customer)
        w["case"],w["phase"]=saved_case,saved_phase
    partner = held_partner(w, phase, case)
    if partner:
        context.record(w, role, "Menunggu perusahaan online", f"{partner} sedang tutup. PO tetap dicadangkan.")
        w["history"][0]["offline_hold"] = partner
        if "calendar" not in w:w["day"] += 1
        if phase in {"packing","shipping"}:
            for order in case.get("orders", []):
                if "arrival_day" in order:
                    order.setdefault("promised_day",order["arrival_day"])
                    if "calendar" not in w:order["arrival_day"] += 1
                    order["dispatch_day"] = w["day"]
    else:
        clock=w.get("calendar")
        waiting_delivery=clock and phase=="receive" and case.get("orders") and w["day"] < next((o["arrival_day"] for o in case["orders"] if o["id"]==case.get("active_order_id")),w["day"])
        closed=clock and ((phase=="seller" and not clock["store_open"]) or (phase in {"vendor_open","vendor_reply","packing","invoice_correction","receive"} and not 480<=clock["minute"]<1020))
        if waiting_delivery or closed:
            context.record(w,role,"Menunggu kedatangan barang" if waiting_delivery else "Di luar jam operasional","Menunggu waktu dunia; jadwal dan persetujuan tetap tersimpan.")
        else:
            execute(context, w, case, product, quantity, rng, mode, opening)

    memory_case = (w['case'] if w['phase'] != 'buyer' else None) if phase == 'buyer' else case
    recorder.capture(role,memory_case,quantity)
    refresh_expired(w)
    record_trade_result(w, previous_sales, previous_cogs)
    record_cash_flow(w, previous_cash)
    recorder.capture("orchestrator",memory_case,quantity,event_role=role,decision=f"{phase} → {w['phase']}")
    recorder.flush()
