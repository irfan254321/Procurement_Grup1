from approval_fixture import legacy_world
from contextlib import closing
import json
from pathlib import Path
from random import Random
import sqlite3
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch


sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import agent as server
from finance import vat
from database import accounts
import simulation_clock
from approval_fixture import approve_pending


class ReceivingTests(unittest.TestCase):
    def single_shipment_world(self, mode):
        # Receipt assertions inspect one invoice. Restrict the fixture to one
        # supplier, since the expanded store normally splits some restocks.
        world = legacy_world(mode)
        world.update(phase="procurement", case={"product": "Laptop", "quantity": 0, "buy": False, "restock": 4})
        world["company_availability"].update({name: False for name in world["suppliers"] if name != "CloudSoft Corp."})
        return world

    def simulator_session(self):
        credential = next(row for row in reversed(server.INITIAL_CREDENTIALS) if row["username"] == "simulator")
        with server.connect() as db, db:
            status, body = accounts.authenticate(db, "simulator", credential["password"])
            self.assertEqual(status, 200)
            token = body["token"]
            status, _ = accounts.change_password(db, "Bearer " + token, credential["password"], "fixture-secret-123")
            self.assertEqual(status, 200)
            simulation_clock.configure(db, running=False)
        return token

    def advance_to_receipt(self, world):
        for _ in range(300):
            if world["phase"] == "receive":
                return
            approve_pending(world)
            server.step(world, world["mode"])
        self.fail("Simulation did not reach an incoming shipment.")

    def inspection(self, world, state):
        event = world["history"][0]["inspection"]
        self.assertEqual(event["state"], state)
        return event

    def product_for_shipment(self, world):
        return next(product for product in world["products"]
                    if product["name"] == world["case"]["product"])

    def balances(self, world):
        return (world["cash"], world["tax"]["input_vat"],
                world["reserved"], world["fund"])

    def finish_purchase(self, world):
        while world["phase"] in {"receive", "invoice_check", "invoice_correction"}:
            approve_pending(world)
            server.step(world, world["mode"])

    def test_damage_excludes_stock_and_holds_payment_until_invoice_is_corrected(self):
        world = self.single_shipment_world("damage")
        self.advance_to_receipt(world)
        shipment = world["case"]
        product = self.product_for_shipment(world)
        stock_before, cost_before = product["units"], product["cost"]
        ordered = shipment["restock"]
        accepted = ordered - 2
        corrected_cost = round(round(shipment["agreed"] * accepted, 2) + shipment["freight"], 4)
        corrected_vat = vat(corrected_cost)
        corrected_invoice = round(corrected_cost + corrected_vat, 4)
        cash, input_vat, reserved, fund = self.balances(world)
        original_invoice = shipment["invoice"]
        order_id = shipment["active_order_id"]
        self.assertGreaterEqual(reserved, original_invoice)
        self.assertGreater(original_invoice, corrected_invoice)

        approve_pending(world)
        server.step(world, "damage")
        inspected = self.inspection(world, "inspected")
        self.assertEqual((inspected["ordered"], inspected["accepted"], inspected["damaged"]),
                         (ordered, accepted, 2))
        self.assertEqual((inspected["product"], inspected["vendor"]),
                         (product["name"], shipment["vendor"]))
        self.assertEqual(product["units"], stock_before + accepted)
        self.assertEqual(product["cost"], round(
            (stock_before * cost_before + corrected_cost) / product["units"], 2))
        self.assertEqual(self.balances(world), (cash, input_vat, reserved, fund))

        # An interrupted simulation retains the inspection and outstanding invoice.
        world = json.loads(json.dumps(world))
        approve_pending(world)
        server.step(world, "damage")
        self.inspection(world, "invoice_hold")
        self.assertEqual(self.balances(world), (cash, input_vat, reserved, fund))

        approve_pending(world)
        server.step(world, "damage")
        self.inspection(world, "invoice_corrected")
        self.assertEqual(self.balances(world), (cash, input_vat, reserved, fund))

        approve_pending(world)
        server.step(world, "damage")
        self.inspection(world, "paid")
        paid_balances = (round(cash - corrected_invoice, 4), round(input_vat + corrected_vat, 4),
                         round(reserved - original_invoice, 4), round(fund + original_invoice - corrected_invoice, 4))
        self.assertEqual(self.balances(world), paid_balances)
        self.assertEqual(self.product_for_shipment(world)["units"], stock_before + accepted)
        order = next(order for order in world["case"]["orders"] if order["id"] == order_id)
        self.assertEqual(order["quantity"], ordered)
        self.assertEqual(order["received_quantity"], accepted)
        self.assertEqual(order["damaged_quantity"], 2)
        self.assertEqual(order["invoice_original"], original_invoice)
        self.assertEqual(order["cost"], corrected_cost)
        self.assertEqual(order["vat"], corrected_vat)
        self.assertEqual(order["invoice"], corrected_invoice)

        approve_pending(world)
        server.step(world, "damage")
        self.assertEqual(self.balances(world), paid_balances)
        world["company_availability"].clear()
        world.update(phase="procurement", case={"product": "Laptop", "quantity": 0, "buy": False, "restock": 4})
        self.advance_to_receipt(world)
        approve_pending(world)
        server.step(world, "damage")
        self.assertEqual(self.inspection(world, "inspected")["damaged"], 0)
        approve_pending(world)
        server.step(world, "damage")
        self.inspection(world, "paid")

    def test_healthy_shipment_pays_original_invoice_after_inspection(self):
        world = self.single_shipment_world("healthy")
        self.advance_to_receipt(world)
        product = self.product_for_shipment(world)
        stock_before = product["units"]
        ordered = world["case"]["restock"]
        cost = world["case"]["total"]
        cash, input_vat, invoice, fund = self.balances(world)

        approve_pending(world)
        server.step(world, "healthy")
        inspected = self.inspection(world, "inspected")
        self.assertEqual((inspected["accepted"], inspected["damaged"]), (ordered, 0))
        self.assertEqual(product["units"], stock_before + ordered)
        self.assertEqual(self.balances(world), (cash, input_vat, invoice, fund))

        approve_pending(world)
        server.step(world, "healthy")
        self.inspection(world, "paid")
        self.assertEqual(self.balances(world), (round(cash - invoice, 4),
                                               round(input_vat + vat(cost), 4), 0, fund))
        self.assertEqual(product["units"], stock_before + ordered)
        self.assertEqual(world["last_purchase"]["invoice"], invoice)

    def test_automatic_cash_opening_recovers_through_sales_and_restocks(self):
        # A seeded automatic session starts with little cash and other products on the shelf.
        seed = next(seed for seed in range(100) if Random(seed).choice(server.OPENINGS) == "cash")
        world = legacy_world("auto", rng=Random(seed))
        self.assertEqual(world["opening"], "cash")
        transitions = []
        for _ in range(200):
            # A step from an old client cannot override the stored opening.
            approve_pending(world)
            server.step(world, "healthy")
            self.assertEqual(world["mode"], "auto")
            event = world["history"][0]
            if event["tick"] != world["tick"]:
                continue
            if event["title"] == "Pembelian ditahan" and "Laptop" in world["restock_holds"]:
                if not transitions:
                    hold = world["restock_holds"]["Laptop"]
                    self.assertGreater(hold["required"], hold["available"])
                    self.assertEqual(world["reserved"], 0)
                    held_fund = world["fund"]
                    world = json.loads(json.dumps(world))
                    transitions.append("held")
            elif event["title"] == "Penjualan berhasil" and transitions == ["held"]:
                self.assertGreater(world["last_sale"]["profit"], 0)
                self.assertGreater(world["reinvested"], 0)
                self.assertGreater(world["fund"], held_fund)
                transitions.append("sold")
            elif event["title"] == "Dana restok tersedia" and world["case"]["product"] == "Laptop":
                self.assertNotIn("Laptop", world["restock_holds"])
                transitions.append("released")
            elif event.get("inspection", {}).get("state") == "paid" and event["inspection"]["product"] == "Laptop":
                self.assertGreater(event["inspection"]["accepted"], 0)
                self.assertGreater(self.product_for_shipment(world)["units"], 0)
                transitions.append("paid")
                break
        self.assertEqual(transitions, ["held", "sold", "released", "paid"])

    def test_automatic_mode_can_start_in_all_openings(self):
        openings = {legacy_world("auto", rng=Random(seed))["opening"] for seed in range(100)}
        self.assertEqual(openings, set(server.OPENINGS))

    def test_stockout_closes_sale_and_delivery_allows_new_purchase(self):
        world = legacy_world("stock")
        laptop = world["products"][0]
        customer = {"id": 1, "product": laptop["name"], "quantity": 3, "buy": True}
        world.update(phase="seller", case=customer.copy(), customer_count=1)
        cash_before = world["cash"]

        approve_pending(world)
        server.step(world, "stock")
        self.assertEqual(world["customer_results"][0]["status"], "Stok kosong")
        self.assertEqual(world["cash"], cash_before)
        self.assertEqual(world["sales"], 0)
        self.assertNotIn("waiting", world)
        self.assertFalse(world["queue"])

        self.advance_to_receipt(world)
        self.assertEqual(laptop["units"], 0)
        approve_pending(world)
        server.step(world, "stock")
        self.inspection(world, "inspected")
        approve_pending(world)
        server.step(world, "stock")
        paid = self.inspection(world, "paid")
        self.assertEqual(laptop["units"], paid["accepted"])
        self.finish_purchase(world)
        stock_before_next_sale = laptop["units"]
        self.assertFalse(world["queue"])
        self.assertEqual(world["customer_results"][0]["status"], "Stok kosong")

        world["queue"].append({**customer, "id": 2, "quantity": 1})
        approve_pending(world)
        server.step(world, "stock")
        approve_pending(world)
        server.step(world, "stock")
        self.assertEqual(world["last_sale"]["customer"], 2)
        self.assertEqual(laptop["units"], stock_before_next_sale - 1)
        self.assertEqual([result["status"] for result in world["customer_results"]], ["Terlayani", "Stok kosong"])

    def test_insufficient_stock_rejects_full_transaction(self):
        world = legacy_world("stock")
        laptop = world["products"][0]
        laptop["units"] = 2
        world.update(phase="seller", case={"id": 1, "product": laptop["name"], "quantity": 3, "buy": True})

        approve_pending(world)
        server.step(world, "stock")
        self.assertEqual(laptop["units"], 2)
        self.assertIsNone(world["last_sale"])
        self.assertEqual(world["customer_results"][0]["status"], "Stok tidak cukup")
        self.assertNotIn("waiting", world)

    def test_saved_backorders_are_closed_without_discarding_normal_queue(self):
        world = legacy_world("stock")
        order = {"product": "Laptop", "quantity": 1, "buy": True}
        world.update(waiting=[{**order, "id": 1}],
                     queue=[{**order, "id": 2, "restocked": True}, {**order, "id": 3}],
                     phase="seller", case={**order, "id": 4, "restocked": True})
        with closing(sqlite3.connect(":memory:")) as db:
            db.execute("CREATE TABLE world (id INTEGER PRIMARY KEY, state TEXT)")
            db.execute("INSERT INTO world VALUES (1,?)", (json.dumps(world),))
            saved = server.load_world(db)

        self.assertEqual([entry["id"] for entry in saved["queue"]], [3])
        self.assertEqual([result["id"] for result in saved["customer_results"]], [1, 2, 4])
        self.assertTrue(all(result["status"] == "Stok tidak cukup" for result in saved["customer_results"]))
        self.assertNotIn("waiting", saved)
        self.assertEqual(saved["phase"], "buyer")

    def test_automatic_reset_and_step_are_advertised_and_available(self):
        def request(path, method):
            handler = object.__new__(server.Handler)
            handler.path = path
            handler.headers = {"Authorization": "Bearer " + simulator_token}
            response = []
            handler.send_data = lambda body, status=200: response.append((status, body))
            getattr(handler, f"do_{method}")()
            status, body = response[0]
            self.assertEqual(status, 200)
            return body

        with TemporaryDirectory() as folder, patch.object(server, "DB", Path(folder) / "world.sqlite3"):
            server.initialize()
            simulator_token = self.simulator_session()
            self.assertIn("auto", request("/api/models", "GET")["scenarios"])
            reset = request("/api/reset/auto", "POST")
            self.assertEqual(reset["mode"], "auto")
            world = request("/api/step/auto", "POST")
            # A new presentation preset may prepare real turns during reset.
            self.assertEqual(world["tick"], reset["tick"] + 1)
            self.assertEqual(world["opening"], reset["opening"])

    def test_company_websites_follow_offline_and_reopening(self):
        from web_views import COMPANY_PROFILES

        def request(path, *, method="GET"):
            handler = object.__new__(server.Handler)
            handler.path = path
            handler.headers = {"Content-Type": "application/json"}
            handler.read_json_body = lambda message: {"password": "example-password", "setup": True}
            replies = []
            handler.send_data = lambda body, mime="application/json", status=200: replies.append((status, body))
            getattr(handler, "do_" + method)()
            return replies[0]

        with TemporaryDirectory() as folder, patch.object(server, "DB", Path(folder) / "world.sqlite3"):
            server.initialize()
            simulator_token = self.simulator_session()
            with server.connect() as db, db:
                world = server.load_world(db)
                world["company_availability"] = {server.COMPANY_NAMES[slug]: False for slug in COMPANY_PROFILES}
                server.storage.save_world(db, world)
            for slug in COMPANY_PROFILES:
                with self.subTest(company=slug):
                    for route in (f"/{slug}", f"/{slug}/", f"/{slug}/dashboard/?view=profile"):
                        status, body = request(route)
                        self.assertEqual(status, 503)
                        self.assertIn('data-company-offline="true"', body.decode())
                        self.assertIn(f"profile-{slug}", body.decode())
                        self.assertIn("company-status.js", body.decode())
                        self.assertNotIn('id="company-unlock"', body.decode())
                        self.assertNotIn("company-profile.js", body.decode())
                    status, body = request(f"/api/companies/{slug}/status")
                    self.assertEqual((status, body["online"]), (200, False))
                    for command in ("access", "negotiations"):
                        self.assertEqual(request(f"/api/companies/{slug}/{command}")[0], 401)
                    self.assertEqual(request(f"/api/companies/{slug}/access", method="POST")[0], 403)
                    with server.connect() as db:
                        self.assertFalse(server.company_access.configured(db, slug))
            self.assertEqual(request("/biz/")[0], 200)

            # District availability controls remain usable while a site is closed.
            slug = "cloudsoft"
            credential=next(row for row in reversed(server.INITIAL_CREDENTIALS) if row['username']=='admin.cloudsoft')
            with server.connect() as db,db:
                _,body=accounts.authenticate(db,'admin.cloudsoft',credential['password'])
                simulator_token=body['token']
                accounts.change_password(db,'Bearer '+simulator_token,credential['password'],'fixture-company-secret')
            handler = object.__new__(server.Handler)
            handler.path = f"/api/companies/{slug}/availability"
            handler.headers = {"Content-Type": "application/json", "Authorization": "Bearer " + simulator_token}
            handler.read_json_body = lambda message: {"online": True}
            replies = []
            handler.send_data = lambda body, status=200: replies.append(status)
            handler.do_POST()
            self.assertEqual(replies, [200])
            status, body = request(f"/{slug}/dashboard/")
            self.assertEqual(status, 200)
            self.assertIn('data-company-offline="false"', body.decode())
            self.assertIn("landing.js", body.decode())
            self.assertEqual(request(f"/api/companies/{slug}/status")[1]["online"], True)
            self.assertEqual(request(f"/api/companies/{slug}/access")[0], 401)

    def test_local_domain_setup_preserves_other_hosts_and_is_repeatable(self):
        from local_domains import hosts_with_domains, BEGIN, LOCAL_HOSTS, hostname

        original = "# Existing settings\r\n192.0.2.1 intranet.example\r\n"
        configured = hosts_with_domains(original)
        self.assertEqual(hosts_with_domains(configured), configured)
        self.assertEqual(configured.count(BEGIN), 1)
        self.assertEqual(hosts_with_domains(configured, remove=True), original)
        self.assertEqual(hostname("WWW.BizDistrik.COM:80"), "www.bizdistrik.com")
        for name in LOCAL_HOSTS:
            self.assertIn("127.0.0.1 " + name, configured)
        with self.assertRaises(ValueError):
            hosts_with_domains("192.0.2.1 www.toweragent.com\n")

    def test_legacy_addresses_redirect_to_local_domains(self):
        from local_domains import COMPANY_DOMAINS, TOWER_DOMAIN
        routes = [("/", TOWER_DOMAIN)]
        routes.extend(("/" + slug + "/", domain) for slug, domain in COMPANY_DOMAINS.items())
        routes.extend(("/" + slug + "/dashboard/?view=profile", domain) for slug, domain in COMPANY_DOMAINS.items())
        with patch.object(server, "configured", return_value=True):
            for path, domain in routes:
                handler = object.__new__(server.Handler)
                handler.path = path
                handler.headers = {"Host": "127.0.0.1:8081"}
                locations = []
                handler.redirect_site = locations.append
                handler.do_GET()
                query = "?view=profile" if "?" in path else ""
                self.assertEqual(locations, ["http://" + domain + "/" + query])
            handler = object.__new__(server.Handler)
            handler.path = "/api/models"
            handler.headers = {"Host": "127.0.0.1:8081"}
            replies = []
            handler.send_data = lambda body: replies.append(body)
            handler.do_GET()
            sites = replies[0]["company_policy"]["sites"]
            self.assertEqual(sites["PT. Biz Indonesia Market"], "http://www.bizdistrik.com/")

    def test_local_domain_roots_and_company_links(self):
        from local_domains import COMPANY_DOMAINS, TOWER_DOMAIN
        from html import escape

        def get(path, host):
            handler = object.__new__(server.Handler)
            handler.path = path
            handler.headers = {"Host": host}
            replies = []
            handler.send_data = lambda body, mime="application/json", status=200: replies.append((body, mime, status))
            handler.do_GET()
            return replies[0]

        with TemporaryDirectory() as folder, patch.object(server, "DB", Path(folder) / "world.sqlite3"):
            server.initialize()
            body, mime, status = get("/", TOWER_DOMAIN)
            self.assertEqual((mime, status), ("text/html", 200))
            self.assertIn('id="map"', body.decode())
            metadata, _, _ = get("/api/models", TOWER_DOMAIN)
            for slug, domain in COMPANY_DOMAINS.items():
                self.assertEqual(metadata["company_policy"]["sites"][server.COMPANY_NAMES[slug]], "http://" + domain + "/")
                for host in (domain, domain.removeprefix("www."), domain.upper() + ":80"):
                    body, mime, status = get("/", host)
                    self.assertEqual((mime, status), ("text/html", 200))
                    self.assertIn(f'data-company="{escape(server.COMPANY_NAMES[slug])}"', body.decode())
                    self.assertIn('data-site-root="/"', body.decode())
                    self.assertIn("http://" + TOWER_DOMAIN + "/", body.decode())
                self.assertEqual(get("/company-status.js", domain)[2], 200)
                self.assertEqual(get(f"/api/companies/{slug}/status", domain)[0]["online"], True)
            with server.connect() as db, db:
                world = server.load_world(db)
                world["company_availability"]["CloudSoft Corp."] = False
                server.storage.save_world(db, world)
            self.assertEqual(get("/", COMPANY_DOMAINS["cloudsoft"])[2], 503)
            self.assertIn('data-company-offline="true"', get("/", COMPANY_DOMAINS["cloudsoft"])[0].decode())
            with patch.object(server, "configured", return_value=False):
                legacy, _, _ = get("/api/models", "127.0.0.1:8081")
            self.assertEqual(legacy["company_policy"]["sites"], legacy["company_policy"]["pages"])

    def test_company_sites_have_direct_urls_for_all_companies(self):
        with TemporaryDirectory() as folder, patch.object(server, "DB", Path(folder) / "world.sqlite3"):
            server.initialize()
            from html import escape

            def get(path):
                handler = object.__new__(server.Handler)
                handler.path = path
                responses = []
                handler.send_data = lambda body, mime="application/json", status=200: responses.append((body, mime, status))
                handler.do_GET()
                return responses[0]

            metadata, _, _ = get("/api/models")
            policy = metadata["company_policy"]
            pages = policy["pages"]
            self.assertEqual(set(pages), {"PT. Biz Indonesia Market", *policy["suppliers"], *policy["carriers"]})
            self.assertEqual(pages["TechMart Inc."], "/techmart/")
            for name, path in pages.items():
                with self.subTest(company=name):
                    body, mime, status = get(path.rstrip("/") + "?view=profile")
                    self.assertEqual((mime, status), ("text/html", 200))
                    profile = body.decode("utf-8")
                    self.assertIn(f'data-company="{escape(name)}"', profile)
                    self.assertIn(f'data-company-path="{path}"', profile)
                    self.assertIn('id="site-login"', profile)
                    self.assertNotIn('data-company-view', profile)
                    self.assertIn('data-login-open', profile)
                    self.assertNotIn('dashboard/#', profile)
                    alias, mime, status = get(f"{path}dashboard/")
                    self.assertEqual((mime, status), ("text/html", 200))
                    self.assertEqual(alias, body)
            self.assertEqual(get("/biz/profil/"), get(pages["PT. Biz Indonesia Market"]))
            self.assertEqual(get("/officesupplies/")[2], 404)
            self.assertEqual(get("/company.html")[2], 404)
            self.assertEqual(get("/perusahaan-tidak-ada/")[2], 404)

    def test_migration_archives_retired_supplier_and_settles_committed_invoice(self):
        world = legacy_world("healthy")
        self.advance_to_receipt(world)
        order = server.active_order(world)
        order_id, invoice = order["id"], order["invoice"]
        retired = server.RETIRED_SUPPLIER
        original_vendor = order["vendor"]
        supplier = world["suppliers"][original_vendor]
        supplier["stock"]["Laptop"] = 2
        for product in world["products"]:
            product["vendors"] = [*product["vendors"], {"name": retired, "price": 123.45}]
        world.update(supply_version=1, purchase_orders=[{"invoice": 80, "vendor": retired}])
        world["suppliers"][retired] = {"name": retired}
        world["case"]["vendor"] = retired
        order.update(vendor=retired, route={**order["route"],
                     "path": [retired, *order["route"]["path"][1:]]})
        world["history"][0]["detail"] = f"Kiriman lama dari {retired}."
        cash, input_vat, reserved, fund = self.balances(world)
        with TemporaryDirectory() as folder, patch.object(server, "DB", Path(folder) / "world.sqlite3"):
            with server.connect() as db, db:
                db.execute("CREATE TABLE world (id INTEGER PRIMARY KEY, state TEXT)")
                db.execute("INSERT INTO world VALUES (1,?)", (json.dumps(world),))
            server.initialize()
            with server.connect() as db:
                persisted = db.execute("SELECT state FROM world WHERE id=1").fetchone()[0]
                migrated = server.load_world(db)
            server.initialize()
            with server.connect() as db:
                self.assertEqual(db.execute("SELECT state FROM world WHERE id=1").fetchone()[0], persisted)
        self.assertNotIn(retired, persisted)
        self.assertEqual(migrated["purchase_orders"], [{"invoice": 80, "vendor": server.ARCHIVED_SUPPLIER}])
        self.assertEqual(migrated["suppliers"][original_vendor]["stock"]["Laptop"], 2)
        self.assertEqual(self.balances(migrated), (cash, input_vat, reserved, fund))
        self.assertEqual(server.active_order(migrated)["invoice"], invoice)
        self.finish_purchase(migrated)
        settled = next(item for item in migrated["last_purchase"]["orders"] if item["id"] == order_id)
        self.assertEqual((settled["status"], settled["paid_invoice"], settled["vendor"]),
                         ("paid", invoice, server.ARCHIVED_SUPPLIER))

    def test_migration_requotes_uncommitted_retired_supplier(self):
        world = legacy_world("healthy")
        case = {"product": "Laptop", "quantity": 0, "restock": 6, "buy": False, "deadline_days": 4}
        world.update(supply_version=1, phase="finance",
                     case={**case, "orders": [{"vendor": server.RETIRED_SUPPLIER}], "agreed": 123.45})
        self.assertTrue(server.migrate_supplier_catalog(world))
        self.assertEqual(world["phase"], "procurement")
        self.assertEqual(world["case"], case)
        self.assertFalse(server.migrate_supplier_catalog(world))
