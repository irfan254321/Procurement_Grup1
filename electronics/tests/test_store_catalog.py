from approval_fixture import legacy_world
"""Static SKU prices, real agent turnover, and migration of reserved orders."""

from collections import Counter
import json
from pathlib import Path
from random import Random
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import agent
from agents.base import DecisionContext
from agents.buyer_agent import arrive
from approval_fixture import approve_pending
from finance import SCALE


def products_by_key(world):
    return {product["name"]: product for product in world["products"]}


def inventory(world):
    return {product["name"]: product["units"] for product in world["products"]}


def until_phase(world, phase, limit=85):
    for _ in range(limit):
        if world["phase"] == phase:
            return
        approve_pending(world)
        agent.step(world, world["mode"])
    raise AssertionError(f"Phase {phase!r} not reached")


class StoreCatalogTests(unittest.TestCase):
    def test_browsing_and_consultation_leave_inventory_and_cash_untouched(self):
        world = legacy_world('healthy')
        context = DecisionContext(lambda _role, _features: False, lambda _role: 'test', {})
        arrive(context, world, Random(3), 'healthy')
        self.assertEqual({order['visit_intent'] for order in world['queue']}, {'browse', 'consult'})
        before = inventory(world), world['cash'], world['sales'], world['cogs']
        while world['queue']:
            approve_pending(world)
            agent.step(world, 'healthy')
            self.assertIn(world['case']['visit_intent'], {'browse','consult'})
            approve_pending(world)
            agent.step(world, 'healthy')
            self.assertEqual(world['phase'], 'buyer')
        self.assertEqual((inventory(world), world['cash'], world['sales'], world['cogs']), before)
        self.assertEqual({row['status'] for row in world['customer_results']}, {'Selesai lihat-lihat', 'Konsultasi selesai'})

    def test_opening_totals_and_vendor_catalogue_are_per_sku(self):
        world = legacy_world("healthy")
        self.assertEqual(len(world["products"]), 9)
        self.assertEqual(len(products_by_key(world)), 9)
        counts = Counter()
        for product in world["products"]:
            counts[product["category"]] += product["units"]
            self.assertEqual(product["brand"], "Epson" if product["category"] == "Printer" else "Lenovo")
            self.assertAlmostEqual(product["reference"], product["retail"] * .70, places=4)
            self.assertGreater(len({offer["price"] for offer in product["vendors"]}), 1)
            for offer in product["vendors"]:
                self.assertGreater(world["suppliers"][offer["name"]]["stock"][product["name"]], 0)
        self.assertEqual(counts, {"Laptop": 19, "Monitor": 24, "Printer": 30})

    def test_customer_checkout_uses_exact_display_price_with_real_models(self):
        class CustomerChoices(Random):
            def __init__(self, product):
                super().__init__(123)
                self.product = product

            def choice(self, _):
                return self.product

            def uniform(self, _lower, upper):
                return upper

            def randint(self, lower, upper):
                return 1 if lower == 1 else super().randint(lower, upper)

        for item in agent.CATALOG:
            with self.subTest(model=item["display_name"]):
                world = legacy_world("healthy")
                product = products_by_key(world)[item["name"]]
                product["units"] = 1
                before = inventory(world)
                context = DecisionContext(agent.predict, lambda role: agent.REPORT["agents"][role]["main"], {})
                arrive(context, world, CustomerChoices(product), "healthy")
                customer = world["queue"][0]
                self.assertTrue(customer["buy"])
                self.assertEqual(customer["product"], item["name"])
                self.assertEqual(customer["quoted_retail_idr"], item["retail_idr"])
                approve_pending(world)
                agent.step(world, "healthy")  # Agent takes the customer from the queue.
                approve_pending(world)
                agent.step(world, "healthy")  # Agent sells the selected SKU.
                sale = world["last_sale"]
                self.assertEqual(sale["product"], item["name"])
                self.assertEqual(round(sale["total"] * SCALE), item["retail_idr"] * sale["quantity"])
                self.assertAlmostEqual(sale["revenue"] + sale["vat"], sale["total"], places=4)
                before[item["name"]] -= sale["quantity"]
                self.assertEqual(inventory(world), before)

    def test_stock_out_and_restock_are_isolated_by_sku(self):
        keys = ("laptop-thinkbook-14-g7-iml", "monitor-l27i-40", "printer-ecotank-l3250")
        for sku in keys:
            with self.subTest(sku=sku):
                world = legacy_world("healthy")
                products_by_key(world)[sku]["units"] = 0
                before = inventory(world)
                world.update(phase="seller", case={"id": 1, "product": sku, "quantity": 1, "buy": True})
                approve_pending(world)
                agent.step(world, "healthy")
                self.assertEqual(world["customer_results"][0]["status"], "Stok kosong")
                self.assertEqual(inventory(world), before)
                until_phase(world, "packing")
                reserved_quantity = world["last_purchase"]["quantity"]
                self.assertEqual(world["last_purchase"]["product"], sku)
                until_phase(world, "buyer")
                self.assertEqual(world["last_purchase"]["orders"][0]["status"], "paid")
                before[sku] += reserved_quantity
                self.assertEqual(inventory(world), before)

    def test_legacy_snapshot_keeps_reserved_order_and_price(self):
        world = legacy_world("healthy")
        world.update(phase="procurement", case={"product": "Laptop", "quantity": 0, "buy": False, "restock": 5})
        until_phase(world, "packing")
        world.pop("store_catalog_version")
        world["products"] = [product for product in world["products"] if product["name"] == product["category"]]
        existing_stock = products_by_key(world)["Laptop"]
        existing_stock["cost"] = 920.0
        for product in world["products"]:
            for field in ("category", "model", "brand", "display_name", "retail_idr"):
                product.pop(field)
        for supplier in world["suppliers"].values():
            supplier["stock"] = {product["name"]: supplier["stock"][product["name"]] for product in world["products"]}
        world = json.loads(json.dumps(world))
        old_laptop_units = products_by_key(world)["Laptop"]["units"]
        original = json.loads(json.dumps(world["case"]["orders"]))
        reserved, cash = world["reserved"], world["cash"]
        limits = {name: supplier["capacity_remaining"] for name, supplier in world["suppliers"].items()}
        self.assertTrue(agent.migrate_supplier_catalog(world))
        self.assertFalse(agent.migrate_supplier_catalog(world))
        self.assertEqual(world["case"]["orders"], original)
        self.assertEqual(world["reserved"], reserved)
        self.assertEqual(products_by_key(world)["Laptop"]["cost"], 920.0)
        self.assertEqual(len(world["products"]), 9)
        self.assertTrue(all(product["units"] == 0 for product in world["products"] if product["name"] != product["category"]))
        self.assertEqual({name: supplier["capacity_remaining"] for name, supplier in world["suppliers"].items()}, limits)
        until_phase(world, "buyer")
        self.assertEqual(products_by_key(world)["Laptop"]["units"], old_laptop_units + 5)
        self.assertEqual(world["reserved"], 0)
        self.assertAlmostEqual(cash - world["cash"], sum(order["invoice"] for order in original), places=4)
