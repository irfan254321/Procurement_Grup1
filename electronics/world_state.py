"""Create, restore, and migrate simulation worlds without owning a server.

Catalogs and migration callbacks are supplied by the application entry point.
Persisted field names and legacy migration behavior are intentionally unchanged.
"""
import re
from random import SystemRandom

from agents.base import customer_state, rupiah
from database import storage
from domain import RETIRED_SUPPLIER
from finance import initialize_finance
from store_catalog import CATALOG_VERSION, migrate_store_catalog, opening_products
from supply_chain import SUPPLY_VERSION, ensure_supplier_stock, init_supply

ARCHIVED_SUPPLIER = "Pemasok arsip"


def create_world(mode="auto", *, catalog, reference_catalog, openings, rng=None, calendar_enabled=True):
    opening = (rng or SystemRandom()).choice(openings) if mode == "auto" else mode
    # The constrained opening needs to cover less than a first laptop restock
    # under the lower static SKU prices, while other openings keep their budgets.
    cash_multiplier = {"healthy": 250, "supply": 250, "cash": 9.5}.get(opening, 50)
    cash = round(sum(item["reference"] for item in reference_catalog) * cash_multiplier, 2)
    world = {"director_approval_version": 1, "tick": 0, "cash": cash, "payroll": round(cash*.20,2), "operations": round(cash*.10,2),
            "reserve": round(cash*.10,2), "fund": round(cash*.45,2), "sales": 0, "reinvested": 0,
            "cogs": 0, "reserved": 0, "mode": mode, "opening": opening, "last_sale": None, "last_purchase": None,
            "products": opening_products(catalog, opening), "store_catalog_version": CATALOG_VERSION,
            "scene": "stock", "phase": "buyer", "case": None, "history": [],
            "queue": [], "restock_requests": {}, "restock_holds": {}, "customer_count": 0,
            "customer_results": [], "company_availability": {}}
    init_supply(world, catalog)
    if opening == "supply":
        world["restock_requests"]["Laptop"] = {
            "product": "Laptop", "quantity": 0, "buy": False,
            "demand": 30, "deadline_days": 4,
        }
    initialize_finance(world)
    from agents.calendar import initialize
    if calendar_enabled:initialize(world)
    else:world["calendar_mode"]="legacy"
    return world


def restore_world(db, *, migrate):
    world = storage.read_world(db)
    from agents.fulfillment import reconnect
    reconnect(world)
    customer_state(world)
    initialize_finance(world)
    migrate(world)
    world.setdefault("company_availability", {})
    # JSON stores equal objects independently. Reconnect the active batch by ID.
    case, purchase = world.get("case") or {}, world.get("last_purchase") or {}
    if case.get("batch_id") and case["batch_id"] == purchase.get("batch_id"):
        case["orders"] = purchase["orders"]
    for event in world["history"] if "supplier_history_format" not in world else []:
        for target, key in [(event, "detail"), (event.get("meeting", {}).get("event", {}), "reason")]:
            if key in target:
                message = target[key].replace("Â·", "·").replace("Ã—", "×").replace("â†’", "→")
                target[key] = re.sub(
                    r"(?<![\w.,])(-?\d+\.\d{2})(?![\d,])",
                    lambda match: rupiah(float(match[1])), message
                )
    world["supplier_history_format"] = 1
    return world


def migrate_supplier_catalog(world, catalog):
    catalog_migrated = migrate_store_catalog(world, catalog)
    if catalog_migrated and world.get("suppliers"):
        ensure_supplier_stock(world, catalog)
    case = world.get("case") or {}
    candidates = case.get("candidates", [])
    offers = case.get("offers", [])
    orders = case.get("orders", [])
    removed_vendor = case.get("vendor") == RETIRED_SUPPLIER
    removed_candidate = any(item.get("name") == RETIRED_SUPPLIER for item in candidates)
    removed_offer = any(item.get("vendor") == RETIRED_SUPPLIER for item in offers)
    removed_order = any(item.get("vendor") == RETIRED_SUPPLIER for item in orders)
    retired_in_catalog = any(v.get("name")==RETIRED_SUPPLIER for p in world["products"] for v in p["vendors"])
    retired_in_history = any(RETIRED_SUPPLIER in str(world.get(key)) for key in ("history","purchase_orders","last_purchase"))
    if world.get("supply_version") == SUPPLY_VERSION and not (
            removed_vendor or removed_candidate or removed_offer or removed_order or retired_in_catalog or retired_in_history
            or RETIRED_SUPPLIER in world.get("suppliers",{})):
        return catalog_migrated

    catalog_by_name = {product["name"]: product for product in catalog}
    for product in world["products"]:
        current = catalog_by_name.get(product["name"])
        if current:
            product.update(reference=current["reference"], vendors=current["vendors"])
        else:
            product["vendors"] = [item for item in product["vendors"] if item["name"] != RETIRED_SUPPLIER]

    # Keep reservations and invoice history. Only uncommitted plans can be requoted.
    phase = world["phase"]
    negotiating = phase in ("vendor_open", "counter", "vendor_reply", "vendor_result", "compare", "deal")
    if (negotiating and (removed_candidate or removed_offer or removed_vendor) or
            phase in ("carrier_quote", "finance") and (removed_vendor or removed_order)):
        world["case"] = {key: case[key] for key in
                         ("product", "quantity", "buy", "restock", "demand", "deadline_days") if key in case}
        world["phase"] = "procurement"
    elif case:
        if "candidates" in case:
            case["candidates"] = [item for item in case["candidates"] if item["name"] != RETIRED_SUPPLIER]
        if "offers" in case:
            case["offers"] = [item for item in case["offers"] if item["vendor"] != RETIRED_SUPPLIER]

    init_supply(world, catalog)
    world["suppliers"].pop(RETIRED_SUPPLIER,None)
    world.get("company_availability",{}).pop(RETIRED_SUPPLIER,None)
    archive_supplier_labels(world)
    return True


def archive_supplier_labels(value):
    if isinstance(value, str):
        return value.replace(RETIRED_SUPPLIER, ARCHIVED_SUPPLIER)
    if isinstance(value, dict):
        for key, item in value.items():
            value[key] = archive_supplier_labels(item)
    elif isinstance(value, list):
        for index, item in enumerate(value):
            value[index] = archive_supplier_labels(item)
    return value


