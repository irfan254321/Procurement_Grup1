"""Company pages, static assets and public views of the simulation."""

from html import escape
from string import Template

from carrier_profiles import CARRIER_PROFILES
from paths import WEB
from supplier_profiles import SUPPLIER_PROFILES
from product_media import PRODUCT_MEDIA, photo
from company_registry import COMPANY_NAMES


COMPANY_PAGES = {f"/{slug}/": name for slug, name in COMPANY_NAMES.items()}
COMPANY_PROFILES = {**SUPPLIER_PROFILES, **CARRIER_PROFILES}

SCRIPTS = (
    "daylight.mjs", "app.js", "format.js", "finance.js", "scenes.js", "interiors.js", "room-jobs.js",
    "company-dashboard.js", "biz-profile.js", "company-profile.js", "control-tower.js",
    "company-negotiations.js", "company-status.js", "room-3d.mjs", "room-stage.mjs", "district-3d.mjs",
    "district-scenery.mjs", "studio.mjs", "poly-assets.mjs", "character-3d.mjs",
    "character-studio.mjs", "three/OrbitControls.js", "three/three.module.min.js",
    "three/three.core.min.js", "three/GLTFLoader.js", "three/BufferGeometryUtils.js",
    "three/SkeletonUtils.js",
    "procurement-plans.js", "floor-workspace.js", "director-workspace.js", "workspace-portal.js", "unified-login.js", "landing.js",
)
STYLES = (
    "character-studio.css", "biz-profile.css", "biz-finance.css", "company-profile.css",
    "company-operations.css", "supplier-profiles.css", "carrier-profiles.css", "style.css",
    "scenes.css", "director.css",
    "procurement-plans.css", "workspace.css", "unified-login.css", "landing.css", "workspace-portal.css",
)
PROFILE_IMAGES = (
    "biz-warehouse", "profile-furniworks", "profile-techmart",
    "profile-jne", "profile-jt-cargo", "profile-pos-logistik",
)
MODEL_ASSETS = ("laptop", "monitor", "printer", "office", "sofa", "truck")
ASSETS = {
    "/": ("index.html", "text/html"),
    "/district/": ("index.html", "text/html"),
    "/biz/direktur/": ("director.html", "text/html"),
    **{f"/companies/{slug}/workspace/": ("director.html", "text/html") for slug in COMPANY_NAMES if slug!='biz'},
    **{f"/biz/floors/{floor}/": ("director.html", "text/html") for floor in ("seller","stock","finance","procurement","deal","director")},
    "/character-studio": ("character-studio.html", "text/html"),
    "/character-studio/": ("character-studio.html", "text/html"),
    **{f"/{name}": (name, "text/css") for name in STYLES},
    **{f"/{name}": (name, "text/javascript") for name in SCRIPTS},
    **{f"/assets/{name}.webp": (f"assets/{name}.webp", "image/webp") for name in PROFILE_IMAGES},
    **{f"/assets/products/{name}.webp": (f"assets/products/{name}.webp", "image/webp") for name,_,_ in PRODUCT_MEDIA.values()},
    **{f"/assets/{name}.glb": (f"assets/{name}.glb", "model/gltf-binary") for name in MODEL_ASSETS},
}

PRIVATE_WORLD_FIELDS = {
    "cash", "payroll", "operations", "reserve", "fund", "reserved", "sales", "cogs",
    "reinvested", "last_sale", "profit_report", "finance_series", "cash_flow", "tax",
}
PRIVATE_PURCHASE_FIELDS = {"free_cash", "available", "fund", "profit", "profit_per_unit", "revenue"}
CASE_FIELDS = ("product", "quantity", "offers", "orders", "restock", "planned_quantity", "deadline_days")
SELLER_CASE_FIELDS = ("id", "buy", "budget", "restocked", "visit_intent")
FINANCE_DETAIL = "Rincian keuangan tersedia di portal BIZ."
NEGOTIATION_DETAIL = "Rincian tersimpan di riwayat negosiasi pada portal perusahaan."


def company_profile(slug, *, online=True, products=None):
    from landing_pages import landing_page
    online = online or slug == 'biz'
    return landing_page(slug, COMPANY_NAMES[slug], COMPANY_PROFILES.get(slug,{}), online, WEB, COMPANY_NAMES, products)


def company_site(slug, *, online=True, named_domain=False, products=None):
    page = company_profile(slug, online=online, products=products)
    if named_domain:
        from local_domains import TOWER_DOMAIN, COMPANY_DOMAINS
        page = page.replace('href="/"', f'href="http://{TOWER_DOMAIN}/"')
        # Network links must move to the matching company domain. A relative
        # company path on another company's host would make its logo go back
        # to the wrong profile when followed.
        for company, domain in COMPANY_DOMAINS.items():
            page = page.replace(f'href="/{company}/"', f'href="http://{domain}/"')
        page = page.replace(f'data-company-path="/{slug}/"',
                            f'data-company-path="/{slug}/" data-site-root="/"')
    return page


def _has_finance_detail(role, detail):
    return role in {"finance", "seller"} or "Dana tersedia Rp" in detail


def _public_purchase(purchase):
    return {key: value for key, value in purchase.items() if key not in PRIVATE_PURCHASE_FIELDS}


def _public_event(event, *, live):
    if _has_finance_detail(event.get("role"), event.get("detail", "")):
        event = {key: value for key, value in event.items() if key not in {"detail", "features"}}
        event["detail"] = FINANCE_DETAIL
    if live or not (event.get("meeting") or event.get("carrier_quote")):
        return event

    visible = {key: value for key, value in event.items()
               if key not in {"features", "carrier_quote", "detail", "prediction"}}
    if meeting := event.get("meeting"):
        decision = {key: value for key, value in meeting["event"].items() if key in {"speaker", "action"}}
        visible["meeting"] = {**meeting, "event": decision}
    visible["detail"] = NEGOTIATION_DETAIL
    return visible


def _public_case(case, phase):
    fields = CASE_FIELDS + SELLER_CASE_FIELDS if phase == "seller" else CASE_FIELDS
    visible = {key: case[key] for key in fields if key in case}
    if "offers" in visible:
        visible["offers"] = [{"vendor": offer["vendor"], "accepted": offer["accepted"]}
                             for offer in case["offers"]]
    return visible


def public_world(world):
    """Expose live activity while keeping financial and archived negotiation details private."""
    result = {key: value for key, value in world.items()
              if key not in PRIVATE_WORLD_FIELDS and key not in {"procurement_drafts","fulfillment_queue"}}
    result["tax"] = {"rate": world["tax"]["rate"]}
    result["products"] = [{key: value for key, value in product.items() if key not in {"cost", "demand_dataset"}}
                          for product in world["products"]]
    result["restock_holds"] = {name: {"quantity": hold["quantity"]}
                               for name, hold in world.get("restock_holds", {}).items()}
    result["restock_requests"] = {
        name: {key: value for key, value in request.items() if key != "stock_snapshot"}
        for name, request in world.get("restock_requests", {}).items()
    }
    if purchase := world.get("last_purchase"):
        result["last_purchase"] = _public_purchase(purchase)
    result["purchase_orders"] = [_public_purchase(purchase) for purchase in world.get("purchase_orders", [])]
    result["history"] = [_public_event(event, live=index == 0) for index, event in enumerate(world["history"])]
    if case := world.get("case"):
        result["case"] = _public_case(case, world["phase"])
    return result


def public_memory(rows):
    visible = []
    for row in rows:
        role = row["role"]
        entry = dict(row)
        if role == "finance":
            entry["facts"] = {key: value for key, value in row["facts"].items()
                              if key not in {"cash", "restock_fund", "reserved"}}
        if _has_finance_detail(role, row["reason"]):
            entry["reason"] = FINANCE_DETAIL
        visible.append(entry)
    return visible


def observer_world(world):
    """Public activity for the shared map, without private bids or AI inputs.

    Public catalogue prices and storefront availability remain visible. Private
    Company API data and director decisions are separate private views.
    """
    import copy
    result = copy.deepcopy(public_world(world))
    private_keys = {
        "features", "prediction", "budget", "floor", "ceiling", "counter", "ask",
        "agreed", "price", "unit_cost", "cost", "total", "goods_cost", "freight",
        "vat", "invoice", "invoice_original", "paid_invoice", "expected_invoice",
        "accepted_cost", "free_cash", "available", "fund", "profit", "revenue",
        "profit_per_unit", "amount", "reason", "planned_money", "model",
    }

    def operational(value):
        if isinstance(value, dict):
            return {key: operational(item) for key, item in value.items() if key not in private_keys}
        if isinstance(value, list):
            return [operational(item) for item in value]
        return value

    for key in ("case", "last_purchase", "purchase_orders", "queue", "customer_results", "restock_requests"):
        if key in result:
            result[key] = operational(result[key])
    for event in result["history"]:
        safe = operational(event)
        safe["detail"] = "Aktivitas " + str(event.get("role", "perusahaan")) + ". Rincian tersedia melalui akses perusahaan."
        if "meeting" in safe:
            safe["meeting"]["event"]["reason"] = "Rincian negosiasi bersifat internal perusahaan."
        event.clear()
        event.update(safe)
    # Historical shipment profiles are model inputs, not public company records.
    for supplier in result.get("suppliers", {}).values():
        supplier.pop("profile", None)
        supplier.pop("source_vendor", None)
    return result


def visual_meeting(meeting):
    """Actor/choreography metadata only; prices, predictions and reasons stay private."""
    return {**{key:meeting[key] for key in ('vendor','round','vendorPosition','vendorTotal') if key in meeting},
            'event':{key:value for key,value in meeting.get('event',{}).items() if key in {'speaker','action'}}}


def visual_world(world):
    """Public rendering contract. Numeric business facts belong to floor APIs."""
    import copy
    visible = {key:copy.deepcopy(world.get(key)) for key in
               ('tick','day','run_id','mode','opening','phase','scene','company_availability','calendar')}
    visible['visual_only'] = True
    if world.get('scenario'):
        visible['scenario'] = copy.deepcopy(world['scenario'])
    case = world.get('case') or {}
    visible['negotiation'] = None
    if world['phase'] in {'vendor_open','counter','vendor_reply','vendor_result'}:
        vendor = case.get('vendor')
        if world['phase']=='vendor_open' and case.get('candidates') and case.get('vendor_index',0)<len(case['candidates']):
            vendor = case['candidates'][case.get('vendor_index',0)]['name']
        if vendor:
            recent = next((event['meeting'] for event in world.get('history',[])
                           if event.get('meeting',{}).get('vendor')==vendor),None)
            visible['negotiation'] = visual_meeting(recent or {'vendor':vendor})
    from database.floors import orders
    from hashlib import sha256
    visible['shipments'] = [dict(id=sha256((str(world.get('run_id'))+o['id']).encode()).hexdigest()[:16],
                                 vendor=o['vendor'],route={'carrier':o.get('route',{}).get('carrier')})
                            for o in orders(world) if o.get('status')=='shipping']
    # A bounded visual fill indicator is deliberately not the real inventory count.
    visible['products'] = [{**photo(p['name']),**{key:p[key] for key in ('name','display_name','brand','model','category','retail','retail_idr') if key in p},
                            'units':0 if not p['units'] else 1,
                            'vendors':[{'name':v['name']} for v in p['vendors']]}
                           for p in world['products']]
    visible.update(queue=[],customer_results=[],restock_holds={},restock_requests={},purchase_orders=[],case=None,
                   suppliers={name:{} for name in world.get('suppliers',{})},tax={'rate':world['tax']['rate']})
    # Anonymous visual visitors do not carry real customer budgets or order sizes.
    if world.get('queue'):
        product=visible['products'][0]['name']
        visible['queue']=[dict(id=i+1,product=product,quantity=1,buy=False,visit_intent='browse') for i in range(min(3,len(world['queue'])))]
    history=[]
    for event in world.get('history',[])[:20]:
        safe={k:event[k] for k in ('tick','role','title','shipment','vendor') if k in event}
        safe['detail']='Aktivitas '+str(event.get('role','perusahaan'))+'.'
        if event.get('meeting'):
            safe['meeting']=visual_meeting(event['meeting'])
        if event.get('shipments'):
            safe['shipments']=[{'vendor':s.get('vendor'),'route':{'carrier':s.get('route',{}).get('carrier')}} for s in event['shipments']]
        if event.get('inspection'):
            safe['inspection']={k:event['inspection'][k] for k in ('vendor','carrier','product','state') if k in event['inspection']}
            safe['inspection']['damaged']=bool(event['inspection'].get('damaged'))
        if event.get('carrier_quote'):
            quote=event['carrier_quote']
            safe['carrier_quote']={'product':quote.get('product'),'orders':[
                {'vendor':order.get('vendor'),'selected_carrier':order.get('selected_carrier'),
                 'options':[{key:option[key] for key in ('carrier','path','selected','eligible','online') if key in option}
                            for option in order.get('options',[])]} for order in quote.get('orders',[])]}
        history.append(safe)
    visible['history']=history
    return visible
