"""Private, durable procurement drafts and human decisions."""
from copy import deepcopy
from datetime import datetime, timezone

from domain import MIN_MARKUP
from finance import free_cash
from supply_chain import quote_routes
from .availability import online

OPEN = {"pending", "approved", "stale"}


def preserve_deadline(case):
    """Repair an uncommitted legacy revision without changing issued POs."""
    previous = case.get('previous_deadline_day')
    if previous is not None and case.get('deadline_day', previous) > previous:
        case['deadline_day'] = previous
        case['deadline_days'] = max(0, previous-case.get('planning_day', 0))


def refresh_expired(world):
    """Retire an unusable proposal, never its deadline or human authorization.

    A new RFQ repeats negotiation and Finance checks and needs a new human Yes.
    Committed POs and approved proposals still waiting for a safe turn are not
    touched here; their existing pre-commit rechecks remain authoritative.
    """
    refreshed = []
    for draft in world.get('procurement_drafts', {}).values():
        if draft['state'] in OPEN:
            preserve_deadline(draft['case'])
        if draft['state'] not in {'pending', 'stale'}:
            continue
        case = draft['case']
        lead = max((o.get('lead_days', 0) for o in case.get('orders', [])), default=0)
        expired = world['day'] + lead > case['deadline_day']
        if draft['state'] != 'stale' and not expired:
            continue
        reasons = problems(world, draft)
        if not reasons:
            # A formerly stale quote may become viable again; the human still
            # decides it, rather than carrying forward an earlier failed Yes.
            draft.update(state='pending', reasons=[], revision=draft['revision'] + 1)
            continue
        old_deadline = case['deadline_day']
        draft.update(state='revised', reasons=reasons, revision=draft['revision'] + 1)
        event = dict(actor='agent.pengadaan', action='auto_refresh', reason='; '.join(reasons),
                     issues=reasons, old_deadline_day=old_deadline, tick=world['tick'], day=world['day'],
                     at=datetime.now(timezone.utc).isoformat())
        draft.setdefault('audit', []).append(event)
        world.setdefault('approval_audit_outbox', []).append(dict(rfq=draft['rfq'], revision=draft['revision'], **event))
        world['restock_requests'][draft['product']] = dict(
            product=draft['product'], quantity=0, buy=False, restock=case['restock'],
            deadline_days=max(0, old_deadline-world['day']), deadline_day=old_deadline, planning_day=world['day'],
            revises=draft['rfq'], previous_deadline_day=old_deadline,
            refresh_reason='; '.join(reasons))
        refreshed.append(draft['rfq'])
    if refreshed:
        world['procurement_review'] = dict(start_tick=world['tick'], tick=world['tick'], state='refreshing')
    return refreshed


def open_product(world, product):
    return any(draft["product"] == product and draft["state"] in OPEN
               for draft in world.get("procurement_drafts", {}).values())


def submit(world, case):
    rfq = case["rfq_id"]
    case.setdefault("deadline_day", case.get("planning_day", world["day"]) + case.get("deadline_days", 12))
    world.setdefault("procurement_drafts", {})[rfq] = {
        "rfq": rfq, "product": case["product"], "state": "pending", "revision": 1,
        "run_id": world.get("run_id"), "case": deepcopy(case), "audit": [],
        "vendor_prices": {vendor["name"]: vendor["price"] for product in world["products"]
                          if product["name"] == case["product"] for vendor in product["vendors"]},
    }
    world["restock_requests"].pop(case["product"], None)
    world["procurement_review"] = {"start_tick": world["tick"], "tick": world["tick"], "state": "pending"}
    case["plan_trace"]["human_approval"] = {"state": "pending", "revision": 1}
    case["plan_trace"]["decision"]["state"] = "feasible"
    world["procurement_drafts"][rfq]["case"] = deepcopy(case)


def problems(world, draft):
    case = draft["case"]
    deadline = min(case['deadline_day'], case.get('previous_deadline_day') or case['deadline_day'])
    product = next(p for p in world["products"] if p["name"] == case["product"])
    reasons = []
    amounts = {key: round(sum(order[key] for order in case["orders"]), 4) for key in ("cost", "invoice")}
    if amounts["invoice"] > min(free_cash(world) - world["reserved"], world["fund"]):
        reasons.append("Kas atau anggaran pengadaan sudah tidak cukup.")
    if product["retail"] != case.get("purchase_retail", product["retail"]):
        reasons.append("Harga jual berubah.")
    if product["retail"] * case["planned_quantity"] < round(amounts["cost"] * MIN_MARKUP, 2):
        reasons.append("Target margin tidak terpenuhi.")
    for order in case["orders"]:
        vendor, route = order["vendor"], order["route"]
        supplier = world["suppliers"].get(vendor)
        current_price = next((item["price"] for item in product["vendors"] if item["name"] == vendor), None)
        if draft.get("vendor_prices", {}).get(vendor) != current_price:
            reasons.append("Harga katalog pemasok berubah.")
        if not supplier or not online(world, vendor) or not online(world, route.get("carrier")):
            reasons.append("Pemasok atau ekspedisi sedang offline.")
            continue
        if min(supplier["stock"].get(product["name"], 0), supplier["capacity_remaining"]) < order["quantity"]:
            reasons.append("Stok atau kapasitas pemasok berkurang.")
        current = next((r for r in quote_routes(world, vendor, order["quantity"], order["unit_cost"])
                        if r["name"] == route["name"] and r.get("carrier") == route.get("carrier")), None)
        if not current:
            reasons.append("Rute tidak tersedia.")
            continue
        freight = round(current["fixed_freight"] + current["unit_freight"] * order["quantity"], 4)
        if freight != order["freight"] or current["lead_days"] != order["lead_days"]:
            reasons.append("Biaya atau waktu pengiriman berubah.")
        if order["quantity"] > current["capacity"]:
            reasons.append("Kapasitas ekspedisi tidak cukup.")
        if world["day"] + current["lead_days"] > deadline:
            reasons.append("ETA melewati tenggat awal.")
    return list(dict.fromkeys(reasons))


def decision(world, payload, actor):
    if not isinstance(payload, dict):
        raise ValueError("Keputusan tidak valid.")
    if not isinstance(payload.get("rfq"), str):
        raise ValueError("Pilih RFQ yang valid.")
    draft = world.get("procurement_drafts", {}).get(payload["rfq"])
    if not draft or payload.get("run_id") != world.get("run_id"):
        raise ValueError("Rencana bukan bagian sesi aktif.")
    if type(payload.get("revision")) is not int or payload["revision"] != draft["revision"]:
        raise RuntimeError("Rencana sudah berubah. Muat ulang papan.")
    action, reason = payload.get("action"), payload.get("reason", "")
    if not isinstance(action, str) or not isinstance(reason, str) or len(reason) > 2000:
        raise ValueError("Aksi atau alasan tidak valid.")
    if action not in {"approve", "revise", "reject"} or draft["state"] not in {"pending", "stale"}:
        raise RuntimeError("Rencana sudah diputuskan.")
    if action != "approve" and (not isinstance(reason, str) or not 5 <= len(reason.strip()) <= 2000):
        raise ValueError("Isi alasan revisi atau penolakan (5–2000 karakter).")
    issues = problems(world, draft) if action == "approve" else []
    draft["state"] = "stale" if issues else {"approve": "approved", "revise": "revised", "reject": "rejected"}[action]
    draft["reasons"] = issues
    draft["revision"] += 1
    draft["audit"].append({"actor": actor, "action": action, "reason": reason, "issues": issues,
                            "tick": world["tick"], "day": world["day"],
                            "at": datetime.now(timezone.utc).isoformat()})
    if action == "revise":
        old = draft["case"]
        world["restock_requests"][draft["product"]] = {
            "product": draft["product"], "quantity": 0, "buy": False, "restock": old["restock"],
            "deadline_days": max(0, old['deadline_day']-world['day']), "deadline_day": old['deadline_day'],
            "previous_deadline_day": old['deadline_day'],
            "planning_day": world["day"], "revises": draft["rfq"],
        }
    if action == "reject":
        product = next(p for p in world["products"] if p["name"] == draft["product"])
        product.update(retry_after=world["tick"] + 18,retry_reason="human_rejection")
        world["restock_requests"].pop(draft["product"], None)
    world["procurement_review"] = {"start_tick": world["tick"], "tick": world["tick"],
                                   "state": "queued" if draft["state"] == "approved" else draft["state"]}
    return draft


def resume(world):
    for draft in world.get("procurement_drafts", {}).values():
        if draft["state"] != "approved":
            continue
        issues = problems(world, draft)
        if issues:
            draft.update(state="stale", reasons=issues, revision=draft["revision"] + 1)
            world["procurement_review"] = {"start_tick": world["tick"], "tick": world["tick"], "state": "stale"}
            continue
        world["case"] = deepcopy(draft["case"])
        preserve_deadline(world['case'])
        world["case"]["human_authorized"] = True
        world["phase"] = "finance"
        return True
    return False
