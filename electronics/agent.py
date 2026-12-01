import json
import os
import re
import socket
import sys
from contextlib import ExitStack
from threading import Thread
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from random import SystemRandom
from urllib.parse import urlsplit

from agents.base import (NEGOTIATION_ROUNDS, OFFER_FLOOR_MULTIPLIER, OFFER_OPENING_MULTIPLIER,
                         RESTOCK_THRESHOLD, customer_state, refresh_restock_holds, rupiah)
from agents.orchestrator import run_turn
from agents.availability import change_availability, online
from database import company_access, operations, storage, accounts, sessions, director, floors
import simulation_clock
import auth_api
auth_api.server = sys.modules[__name__]
from database.agent_memory import AgentMemory
from finance import (VAT_RATE, apply_tax_action, company_finance, initialize_finance,
                     record_operating_expense, track_finance)
from domain import AGENTS, MIN_MARKUP, RETIRED_SUPPLIER, load_models, make_catalog, read_purchases
from paths import WEB, WORLD_DATABASE, DATA, account_document
from store_catalog import CATALOG_VERSION, make_store_catalog, migrate_store_catalog, opening_products
from supplier_data import load_supplier_models
from supply_chain import (SUPPLY_VERSION, SUPPLIER_REPLENISH_TICKS, active_order, init_supply,
                          carrier_catalog, ensure_supplier_stock, supplier_freight_catalog)
from web_views import ASSETS, COMPANY_NAMES, COMPANY_PAGES, company_site, public_memory, public_world

from local_domains import COMPANY_DOMAINS, LOCAL_HOSTS, TOWER_DOMAIN, configured, hostname, enabled as local_domains_enabled

ARCHIVED_SUPPLIER = "Pemasok arsip"
REFERENCE_CATALOG = make_catalog(read_purchases())
CATALOG = make_store_catalog(REFERENCE_CATALOG)
trained = load_models()
if trained is None:
    raise SystemExit("Model perlu disiapkan ulang. Jalankan installer BIZ District.")
REPORT, MODELS = trained
supplier_bundle = load_supplier_models()
if supplier_bundle is None:
    raise SystemExit("Model pemasok belum tersedia. Jalankan installer BIZ District.")
SUPPLIER_REPORT = supplier_bundle["report"]
DB = WORLD_DATABASE
OPENINGS = ("healthy", "normal", "stock", "cash", "damage", "supply")
SCENARIOS = ("auto", *OPENINGS)
SCENARIO_ENDPOINTS = {
    "/api/reset": ("reset", "auto"),
    **{f"/api/{action}/{scenario}": (action, scenario)
       for action in ("step", "reset") for scenario in SCENARIOS},
}
MAX_JSON_BODY_BYTES = 4096
COMPANY_POLICY = {
    "restock_threshold": RESTOCK_THRESHOLD,
    "supplier_replenish_ticks": SUPPLIER_REPLENISH_TICKS,
    "negotiation_rounds": NEGOTIATION_ROUNDS,
    "offer_opening_multiplier": OFFER_OPENING_MULTIPLIER,
    "offer_floor_multiplier": OFFER_FLOOR_MULTIPLIER,
    "min_markup": round(MIN_MARKUP - 1, 4),
    "vat_rate": VAT_RATE,
    "freight_tax_note": "Ongkir sebelum PPN. Faktur mengenakan PPN simulasi pada biaya barang dan ongkir.",
    "carrier_simulation_note": "Tarif, kapasitas dan waktu tempuh berasal dari skenario simulasi. Kapasitas berlaku per kiriman.",
    "carriers": carrier_catalog(),
    "suppliers": supplier_freight_catalog(CATALOG),
    "pages": {name: path for path, name in COMPANY_PAGES.items()},
}


def connect():
    return storage.connect(DB)


INITIAL_CREDENTIALS = []


def initialize():
    INITIAL_CREDENTIALS.clear()
    DB.parent.mkdir(parents=True,exist_ok=True)
    sessions.backup_before_migration(DB, suffix="before-floor-accounts")
    with connect() as db, db:
        db.execute("BEGIN IMMEDIATE")
        storage.create_schema(db)
        INITIAL_CREDENTIALS.extend(accounts.ensure_schema(db, COMPANY_NAMES))
        simulation_clock.ensure_schema(db)
        saved = db.execute("SELECT state FROM world WHERE id=1").fetchone()
        if saved is None:
            storage.save_world(db, new_world())
        else:
            world = json.loads(saved[0])
            if migrate_supplier_catalog(world):
                storage.save_world(db, world)
        world = storage.read_world(db)
        from agents.calendar import initialize
        if world.get("calendar_mode")!="legacy":initialize(world)
        sessions.initialize(db, world)
        from agents.approval import refresh_expired
        refresh_expired(world)
        operations.persist_approval_audits(db, world)
        storage.save_world(db, world)
    accounts.export_credentials(account_document(DB), INITIAL_CREDENTIALS)


def new_world(mode="auto", *, rng=None, calendar_enabled=True):
    opening = (rng or SystemRandom()).choice(OPENINGS) if mode == "auto" else mode
    # The constrained opening needs to cover less than a first laptop restock
    # under the lower static SKU prices, while other openings keep their budgets.
    cash_multiplier = {"healthy": 250, "supply": 250, "cash": 9.5}.get(opening, 50)
    cash = round(sum(item["reference"] for item in REFERENCE_CATALOG) * cash_multiplier, 2)
    world = {"director_approval_version": 1, "tick": 0, "cash": cash, "payroll": round(cash*.20,2), "operations": round(cash*.10,2),
            "reserve": round(cash*.10,2), "fund": round(cash*.45,2), "sales": 0, "reinvested": 0,
            "cogs": 0, "reserved": 0, "mode": mode, "opening": opening, "last_sale": None, "last_purchase": None,
            "products": opening_products(CATALOG, opening), "store_catalog_version": CATALOG_VERSION,
            "scene": "stock", "phase": "buyer", "case": None, "history": [],
            "queue": [], "restock_requests": {}, "restock_holds": {}, "customer_count": 0,
            "customer_results": [], "company_availability": {}}
    init_supply(world, CATALOG)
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


def load_world(db):
    world = storage.read_world(db)
    from agents.fulfillment import reconnect
    reconnect(world)
    customer_state(world)
    initialize_finance(world)
    migrate_supplier_catalog(world)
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


def migrate_supplier_catalog(world):
    catalog_migrated = migrate_store_catalog(world, CATALOG)
    if catalog_migrated and world.get("suppliers"):
        ensure_supplier_stock(world, CATALOG)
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

    catalog = {product["name"]: product for product in CATALOG}
    for product in world["products"]:
        current = catalog.get(product["name"])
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

    init_supply(world, CATALOG)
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


def predict(role, vector):
    main = REPORT["agents"][role]["main"]
    return bool(MODELS[role][main].predict([vector])[0])


def step(w, mode, *, memory=None):
    run_turn(w, mode, predict=predict, model_name=lambda role: REPORT["agents"][role]["main"],
             migrate=migrate_supplier_catalog, memory=memory)


def _save_simulation(db, world):
    refresh_restock_holds(world)
    track_finance(world)
    sessions.initialize(db, world)
    operations.persist_approval_audits(db, world)
    for slug, name in COMPANY_NAMES.items():
        db.execute("UPDATE companies SET status=? WHERE slug=?", ("active" if online(world, name) else "offline", slug))
    storage.save_world(db, world)


def advance_world(db):
    world = load_world(db)
    step(world, world["mode"], memory=AgentMemory(db))
    operations.capture_turn(db, world)
    _save_simulation(db, world)


def _company_endpoint(segments):
    if len(segments) == 4 and segments[:2] == ["api", "companies"] and segments[2] in COMPANY_NAMES:
        return segments[2], segments[3]
    return None


class Handler(BaseHTTPRequestHandler):
    def send_data(self, body, mime="application/json", status=200):
        if mime == "application/json":
            body = json.dumps(body,ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type",mime+"; charset=utf-8")
        self.send_header("Cache-Control","no-store")
        self.send_header("Content-Length",str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def redirect_site(self, target):
        self.send_response(302)
        self.send_header("Location", target)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self):
        if auth_api.enforce_site(self):
            return
        if auth_api.get(self):
            return
        path = urlsplit(self.path).path
        host = hostname(getattr(self, "headers", {}).get("Host", ""))
        named_domain = local_domains_enabled() and host in LOCAL_HOSTS
        company_domain = LOCAL_HOSTS.get(host) if local_domains_enabled() else None
        if company_domain and path in ("/", "/dashboard", "/dashboard/"):
            path = "/" + company_domain + path
        segments = path.strip("/").split("/")
        slug, *page = segments
        local_domains_ready = configured()
        if local_domains_ready and company_domain and path in {'/district','/district/'}:
            self.redirect_site('http://' + TOWER_DOMAIN + '/')
            return
        is_company_page = slug in COMPANY_NAMES and (page in ([], ["dashboard"]) or (slug == "biz" and page == ["profil"]))
        if local_domains_ready and host in {"127.0.0.1", "localhost"} and (path == "/" or is_company_page):
            domain = COMPANY_DOMAINS[slug] if is_company_page else TOWER_DOMAIN
            query = urlsplit(self.path).query
            self.redirect_site("http://" + domain + "/" + ("?" + query if query else ""))
            return
        if slug in COMPANY_NAMES and (page in ([], ["dashboard"]) or (slug == "biz" and page == ["profil"])):
            with connect() as db:
                world = load_world(db)
                enabled = online(world, COMPANY_NAMES[slug])
            self.send_data(company_site(slug, online=enabled, named_domain=named_domain, products=world['products']).encode("utf-8"), "text/html",
                           status=200 if enabled else 503)
        elif path in ASSETS:
            name, mime = ASSETS[path]
            self.send_data((WEB / name).read_bytes(), mime)
        elif path == "/api/models":
            with connect() as db:
                user = accounts.principal(db, auth_api.authorization(self))
            internal = user and user["role"] == "simulator_admin" and not user["must_change_password"]
            policy = {key: value for key, value in COMPANY_POLICY.items()
                      if internal or key not in {"offer_floor_multiplier", "offer_opening_multiplier"}}
            self.send_data({"roles": AGENTS, "benchmark": REPORT, "scenarios": SCENARIOS,
                            "predictive_models":json.loads((DATA/"predictive-metrics.json").read_text()) if (DATA/"predictive-metrics.json").exists() else None,"supplier_model": SUPPLIER_REPORT, "company_policy": {
                                **policy,
                                "sites": {COMPANY_NAMES[slug]: "http://" + domain + "/"
                                          for slug, domain in COMPANY_DOMAINS.items()}
                                         if named_domain or local_domains_ready else COMPANY_POLICY["pages"],
                            }})
        elif path == "/api/world":
            with connect() as db:
                db.execute("BEGIN")
                self.send_data(auth_api.world_view(db, self, load_world(db)))
        elif path == "/api/memory" or path.startswith("/api/memory/"):
            role = path.removeprefix("/api/memory/") if path != "/api/memory" else None
            self.send_memory(role)
        elif path == "/api/control-tower":
            with connect() as db:
                user = accounts.principal(db, auth_api.authorization(self))
                if not user or user.get("floor_slug") != "procurement" or user["company_slug"] != "biz" or user["must_change_password"]:
                    self.send_data({"error": "Control Tower tersedia di papan Pengadaan."}, status=403)
                    return
                self.send_data(operations.control_tower(db,load_world(db)))
        elif company := _company_endpoint(segments):
            self.send_company_data(*company)
        else:
            self.send_data({"error":"Halaman tidak tersedia."},status=404)

    def send_memory(self, role):
        if role is not None and role != "orchestrator" and role not in AGENTS:
            self.send_data({"error": "Agen tidak ditemukan."}, status=404)
            return
        with connect() as db:
            try:
                user = auth_api.identity(db, self)
                owner = {'seller':'seller','stock':'stock','finance':'finance','procurement':'procurement','deal':'deal'}.get(user.get('floor_slug'))
                if user['company_slug'] != 'biz' or role != owner or owner is None:
                    raise PermissionError('Memori hanya tersedia untuk lantai pemilik agen.')
            except PermissionError as error:
                self.send_data({"error": str(error)}, status=403)
                return
            self.send_data({"memory": public_memory(AgentMemory(db).recall(role))})

    def send_company_data(self, slug, command):
        if command not in {"status", "access", "negotiations"} and not (
                slug == "biz" and command in {"finance", "procurement-plans", "director"}):
            self.send_data({"error": "Halaman tidak tersedia."}, status=404)
            return
        with connect() as db:
            if command in {"procurement-plans", "director"}:
                db.execute("BEGIN")
            world = load_world(db)
            enabled = online(world, COMPANY_NAMES[slug])
            if command == "status":
                self.send_data({"company": COMPANY_NAMES[slug], "online": enabled, "day": world.get("day", 0)})
            elif not enabled:
                self.send_data({"error": "Perusahaan sedang offline."}, status=503)
            elif command == "access":
                self.send_data({"configured": company_access.configured(db, slug)})
            elif slug == 'biz':
                required = {'director':'director', 'finance':'finance', 'procurement-plans':'procurement', 'negotiations':'deal'}[command]
                try:
                    user = accounts.principal(db,auth_api.authorization(self))
                    if command=='procurement-plans' and user and user.get('floor_slug')=='director':
                        required='director'
                    auth_api.floor_identity(db,self,required)
                    if required=='director':
                        body=director.overview(db,world) if command=='director' else floors.director_plans(db,world)
                    elif command=='finance':
                        body=floors.workspace(db,world,'finance')['finance']
                    elif command=='procurement-plans':
                        body={**operations.company_procurement_plans(db,world),'can_decide':False}
                    else:
                        body=floors.workspace(db,world,'deal')
                    self.send_data(body)
                except PermissionError as error:
                    self.send_data({'error':str(error)},status=403 if auth_api.authorization(self) else 401)
            elif not auth_api.company_authorized(db,self,slug):
                self.send_data({'error':'Akun hanya dapat membuka perusahaannya sendiri.'},status=403 if auth_api.authorization(self) else 401)
            else:
                name = COMPANY_NAMES[slug]
                self.send_data({
                    "negotiation_history": operations.logs(db, name),
                    "negotiation_schedule": operations.negotiation_schedule(db, name),
                    "delivery_schedule": operations.schedules(db, name),
                })

    def do_POST(self):
        if auth_api.enforce_site(self):
            return
        if auth_api.post(self):
            return
        segments = urlsplit(self.path).path.strip("/").split("/")
        if company := _company_endpoint(segments):
            self.company_action(*company)
            return
        if self.path not in SCENARIO_ENDPOINTS:
            self.send_data({"error": "Aksi tidak tersedia."}, status=404)
            return
        action, mode = SCENARIO_ENDPOINTS[self.path]
        with connect() as db, db:
            db.execute("BEGIN IMMEDIATE")
            try:
                auth_api.simulator(db, self)
            except PermissionError as error:
                self.send_data({"error": str(error)}, status=403)
                return
            if action == "step" and simulation_clock.state(db)["running"]:
                self.send_data({"error": "Jeda waktu server sebelum menjalankan giliran manual."}, status=409)
                return
            world = load_world(db)
            if action == "reset":
                world = new_world(mode)
                storage.clear_scenario(db)
                operations.capacity_alerts(db, world)
            else:
                step(world, mode, memory=AgentMemory(db))
                operations.capture_turn(db, world)
            _save_simulation(db, world)
        with connect() as db:
            self.send_data(auth_api.world_view(db, self, world))

    def read_json_body(self, invalid_length):
        length = int(self.headers.get("Content-Length", 0))
        if not 0 < length <= MAX_JSON_BODY_BYTES:
            raise ValueError(invalid_length)
        return json.loads(self.rfile.read(length))

    def company_action(self, slug, command):
        if slug == "biz" and command == "procurement-plans":
            self.procurement_decision()
            return
        if slug == "biz" and command == "finance":
            self.finance_action()
            return
        if command not in {"access","logout","availability"} or command=="availability" and slug=="biz":
            self.send_data({"error":"Aksi tidak tersedia."},status=404)
            return
        invalid_request = "Data permintaan tidak valid."
        try:
            if self.headers.get("Content-Type", "").split(";")[0] != "application/json":
                raise ValueError(invalid_request)
            data = self.read_json_body(invalid_request)
            if not isinstance(data, dict):
                raise ValueError(invalid_request)
        except ValueError:
            self.send_data({"error": invalid_request}, status=400)
            return
        with connect() as db, db:
            db.execute("BEGIN IMMEDIATE")
            if command == "access" and not online(load_world(db), COMPANY_NAMES[slug]):
                status, body = 503, {"error": "Perusahaan sedang offline."}
            elif command == "access":
                if data.get("setup"):
                    status, body = 403, {"error": "Gunakan akun perusahaan dari dokumen akun lokal."}
                else:
                    username = data.get("username", "admin." + slug)
                    row = db.execute("SELECT company_slug FROM users WHERE username=?", (username,)).fetchone()
                    if not row or row[0] != slug:
                        status, body = 401, {"error": "Akun tidak sesuai perusahaan."}
                    else:
                        status, body = accounts.authenticate(db, username, data.get("password"), company=slug)
            elif command == "logout":
                user = accounts.principal(db, auth_api.authorization(self))
                if not user or user['company_slug'] != slug:
                    status, body = 403, {'error':'Akun hanya dapat mengunci perusahaan sendiri.'}
                else:
                    accounts.logout(db, auth_api.authorization(self))
                    status, body = 200, {"locked":True}
            elif type(data.get("online")) is bool:
                try:
                    user = accounts.principal(db, auth_api.authorization(self))
                    auth_api.identity(db, self, company=slug)
                except PermissionError as error:
                    self.send_data({"error": str(error)}, status=403)
                    return
                world = load_world(db)
                change_availability(world,COMPANY_NAMES[slug],data["online"])
                _save_simulation(db,world)
                status, body = 200, auth_api.world_view(db, self, world)
            else:
                status, body = 400, {"error":"Status perusahaan harus online atau offline."}
        self.send_data(body,status=status)

    def finance_action(self):
        with connect() as db, db:
            db.execute("BEGIN IMMEDIATE")
            user = accounts.principal(db, auth_api.authorization(self))
            if not user or user.get("floor_slug") != "finance" or user["company_slug"] != "biz" or user["must_change_password"]:
                self.send_data({"error": "Masuk dengan kata sandi perusahaan BIZ."}, status=401)
                return
            world = load_world(db)
            try:
                payload = self.read_json_body("Data keuangan tidak valid.")
                action = payload.get("action") if isinstance(payload, dict) else None
                if action == "expense":
                    record_operating_expense(world, payload)
                elif action in ("assessment", "pay"):
                    apply_tax_action(world, action, payload)
                else:
                    raise ValueError("Aksi keuangan tidak tersedia.")
            except ValueError as error:
                self.send_data({"error": str(error)}, status=400)
                return
            _save_simulation(db, world)
        with connect() as db:
            db.execute('BEGIN')
            self.send_data(floors.workspace(db,load_world(db),"finance")["finance"])

    def procurement_decision(self):
        from agents.approval import decision, refresh_expired
        with connect() as db, db:
            db.execute("BEGIN IMMEDIATE")
            try:
                user = auth_api.director(db, self)
            except PermissionError as error:
                self.send_data({"error": str(error)}, status=403)
                return
            world = load_world(db)
            try:
                if self.headers.get("Content-Type", "").split(";")[0] != "application/json":
                    raise ValueError("Gunakan JSON.")
                draft = decision(world, self.read_json_body("Keputusan tidak valid."), user["username"])
                audit = draft["audit"][-1]
                db.execute("""INSERT INTO procurement_approval_audit
                    (run_id,rfq,revision,actor,action,tick,day,payload) VALUES (?,?,?,?,?,?,?,?)""",
                    (world["run_id"], draft["rfq"], draft["revision"], audit["actor"], audit["action"],
                     world["tick"], world["day"], json.dumps(audit)))
            except RuntimeError as error:
                self.send_data({**floors.director_plans(db, world), "error": str(error)}, status=409)
                return
            except ValueError as error:
                self.send_data({"error": str(error)}, status=400)
                return
            refresh_expired(world)
            outcome = dict(rfq=draft['rfq'],state=draft['state'],issues=draft.get('reasons',[]))
            _save_simulation(db, world)
            self.send_data({**floors.director_plans(db,world),'decision_result':outcome})


class ExclusiveHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = False
    allow_reuse_port = False
    request_queue_size = 64

    def server_bind(self):
        if hasattr(socket,"SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
        super().server_bind()

if __name__ == "__main__":
    from argparse import ArgumentParser

    parser = ArgumentParser(description="Jalankan dunia BIZ District di komputer lokal.")
    parser.add_argument("--host", default=os.environ.get("BIZ_BIND_HOST","127.0.0.1"), help="Alamat bind server; gunakan loopback di belakang reverse proxy.")
    parser.add_argument("--port", type=int, default=os.environ.get("PORT","8081"), help="Port server (default: PORT atau 8081).")
    options = parser.parse_args()
    if not 1 <= options.port <= 65535:
        parser.error("Port harus antara 1 dan 65535.")
    named_domains = configured()
    ports = [options.port]
    if named_domains and options.port != 80:
        ports.append(80)
    active_port = ports[0]
    try:
        with ExitStack() as stack:
            servers = []
            for active_port in ports:
                servers.append(stack.enter_context(ExclusiveHTTPServer((options.host, active_port), Handler)))
            initialize()
            clock = simulation_clock.SimulationClock(connect, advance_world)
            clock.start()
            stack.callback(clock.stop)
            for server in servers[1:]:
                Thread(target=server.serve_forever, daemon=True).start()
                stack.callback(server.shutdown)
            print(f"BIZ District tersedia di http://127.0.0.1:{options.port}", flush=True)
            print("Akun awal: " + str(account_document(DB)), flush=True)
            if INITIAL_CREDENTIALS:
                print("Mode password awal: " + accounts.password_mode() + "; wajib diganti saat login pertama.", flush=True)
            if named_domains:
                print("Distrik: http://" + TOWER_DOMAIN + "/", flush=True)
                print("Perusahaan BIZ: http://" + COMPANY_DOMAINS["biz"] + "/", flush=True)
            servers[0].serve_forever()
    except KeyboardInterrupt:
        pass
    except OSError as error:
        if getattr(error, "winerror", None) in (10013, 10048) or error.errno in (13, 48, 98):
            raise SystemExit(f"Port {active_port} tidak tersedia. Hentikan server BIZ lama atau aplikasi yang memakai port tersebut.") from error
        raise
