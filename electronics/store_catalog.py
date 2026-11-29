"""Offline showroom catalogue, with stable keys for existing transactions."""

from collections import defaultdict

from finance import SCALE, VAT_RATE, vat


CATALOG_VERSION = 1
MODELS = {
    "Laptop": ("Lenovo", (
        ("Laptop", "IdeaPad Slim 3i 14IRH10", 7_499_000),
        ("laptop-thinkbook-14-g7-iml", "ThinkBook 14 Gen 7 IML", 10_499_000),
        ("laptop-thinkpad-e14-gen6-intel", "ThinkPad E14 Gen 6 Intel", 12_499_000),
    )),
    "Monitor": ("Lenovo", (
        ("Monitor", "L24i-40", 1_699_000),
        ("monitor-l27i-40", "L27i-40", 2_149_000),
        ("monitor-thinkvision-e24-30", "ThinkVision E24-30", 2_499_000),
    )),
    "Printer": ("Epson", (
        ("Printer", "EcoTank L1250", 2_099_000),
        ("printer-ecotank-l3250", "EcoTank L3250", 2_599_000),
        ("printer-ecotank-l4260", "EcoTank L4260", 3_799_000),
    )),
}
OPENING_STOCK = {
    "healthy": {"Laptop": 19, "Monitor": 24, "Printer": 30},
    "default": {"Laptop": 0, "Monitor": 8, "Printer": 6},
}
# Relative catalogue offers for the existing eligible suppliers. These are
# district prices configured locally, expressed before PPN and shipping.
VENDOR_FACTORS = {
    "CloudSoft Corp.": 0.97,
    "FurniWorks Ltd.": 1.02,
    "QuickDeliver Ltd.": 1.00,
    "TechMart Inc.": 1.04,
}


def make_store_catalog(category_catalog):
    categories = {item["name"]: item for item in category_catalog}
    products = []
    for category, (brand, variants) in MODELS.items():
        suppliers = categories[category]["vendors"]
        buyer_model_anchor = round(categories[category]["reference"] * 1.55, 2)
        for key, model, gross_idr in variants:
            retail = round(gross_idr / SCALE / (1 + VAT_RATE), 4)
            reference = round(retail * 0.70, 4)
            vendors = [{"name": vendor["name"],
                        "price": round(reference * VENDOR_FACTORS.get(vendor["name"], 1), 4)}
                       for vendor in suppliers]
            products.append({"name": key, "category": category, "brand": brand, "model": model,
                             "display_name": f"{brand} {model}", "retail": retail, "retail_idr": gross_idr,
                             "reference": reference, "vendors": vendors,
                             "buyer_model_anchor": buyer_model_anchor})
    return products


def opening_products(catalog, opening):
    totals = OPENING_STOCK.get(opening, OPENING_STOCK["default"])
    positions = defaultdict(int)
    result = []
    for item in catalog:
        category = item["category"]
        quotient, remainder = divmod(totals[category], len(MODELS[category][1]))
        units = quotient + (positions[category] < remainder)
        positions[category] += 1
        result.append({**item, "units": units, "cost": item["reference"]})
    return result


def sale_unit_price(product):
    if "retail_idr" in product:
        return product["retail_idr"] / SCALE
    return round(product["retail"] + vat(product["retail"]), 4)


def price_snapshot(product):
    return {"quoted_retail": product["retail"],
            "quoted_retail_idr": round(sale_unit_price(product) * SCALE)}


def migrate_store_catalog(world, catalog):
    """Attach model metadata and add stock slots while preserving legacy stock/HPP."""
    if world.get("store_catalog_version") == CATALOG_VERSION:
        return False
    existing = {item["name"]: item for item in world["products"]}
    # Existing shoppers keep the price implied by their saved offer and budget.
    customers = list(world.get("queue", []))
    if world.get("phase") == "seller" and world.get("case"):
        customers.append(world["case"])
    for customer in customers:
        item = existing.get(customer.get("product"))
        if item and "quoted_retail" not in customer:
            customer.update(price_snapshot(item))
    if world.get("phase") in {"vendor_open", "counter", "vendor_reply", "vendor_result", "compare", "carrier_quote", "finance"}:
        case = world.get("case") or {}
        item = existing.get(case.get("product"))
        if item:
            case.setdefault("purchase_retail", item["retail"])

    products = []
    for item in catalog:
        product = existing.pop(item["name"], {"units": 0, "cost": item["reference"]})
        product.update(item)
        products.append(product)
    world["products"] = products + list(existing.values())
    world["store_catalog_version"] = CATALOG_VERSION
    return True
