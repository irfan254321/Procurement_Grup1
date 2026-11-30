"""Server-owned calendar and durable SKU-day demand observations."""
from random import Random

MINUTES_PER_TURN = 10

def initialize(world):
    world.setdefault("calendar", {"minute": 480, "minutes_per_turn": MINUTES_PER_TURN, "version": 1})
    world.setdefault("daily_demand", {})
    world.setdefault("demand_events", [])
    from datasets.behavior import synthetic_day
    histories=[synthetic_day(Random(71000+i),i) for i in range(28)]
    for index,product in enumerate(world["products"]):
        if product.get("demand_dataset"):continue
        product["history_source"]="Riwayat sintetis awal + transaksi simulasi BIZ"
        product["demand_dataset"]={str(world["day"]-28+i):dict(requested=values[index],sold=values[index],unfilled=0,source="synthetic_bootstrap") for i,values in enumerate(histories)}
        product["demand_observations"]={day:row["requested"] for day,row in product["demand_dataset"].items()}
    update_status(world)

def update_status(world):
    clock = world["calendar"]
    minute = clock["minute"]
    clock.update(hour=minute//60, time=f"{minute//60:02d}:{minute%60:02d}",
                 store_open=480 <= minute < 1020, daylight=360 <= minute < 1080)

def row(world, product, day=None):
    day = world["day"] if day is None else day
    key = f"{day}:{product['name']}"
    return world["daily_demand"].setdefault(key, dict(day=day, sku=product["name"],
        label=product.get("display_name",product["name"]), requested=0, sold=0, unfilled=0,
        opening_stock=product["units"], closing_stock=product["units"], revenue=0,
        visitors=0, abandoned=0, substituted_in=0, substituted_out=0, closed=False, source="simulation"))

def record(world, product, kind, units=0, customer=None, revenue=0):
    if "calendar" not in world:
        return
    entry = row(world, product)
    if kind in {"requested","sold","unfilled","visitors","abandoned","substituted_in","substituted_out"}:
        entry[kind] = entry.get(kind, 0) + units
    entry["revenue"] = round(entry["revenue"]+revenue,4)
    entry["closing_stock"] = product["units"]
    world.setdefault("demand_events",[]).append(dict(day=world["day"], minute=world["calendar"]["minute"],
        tick=world["tick"], sku=product["name"], kind=kind, units=units, customer=customer,
        revenue=revenue, source="simulation"))

def close_day(world, day):
    for product in world["products"]:
        entry=row(world,product,day);entry["closed"]=True;entry["closing_stock"]=product["units"]
        product.setdefault("demand_observations",{})[str(day)] = entry["requested"]
        product.setdefault("demand_dataset",{})[str(day)] = {k:entry.get(k,0) for k in ("requested","sold","unfilled","substituted_in","substituted_out")}

def abandon(world, customer, reason):
    product = next(p for p in world["products"] if p["name"] == customer["product"])
    record(world, product, "abandoned", 1, customer.get("id"))
    previous = [result for result in world.get("customer_results", []) if result["id"] != customer.get("id")]
    world["customer_results"] = [dict(id=customer.get("id"), product=customer["product"],
        status="Batal · " + reason, day=world["day"], minute=world["calendar"]["minute"]), *previous[:19]]

def advance(world):
    clock=world["calendar"]
    old=clock["minute"]
    total=old+clock.get("minutes_per_turn",MINUTES_PER_TURN)
    if old < 1020 <= total:
        clock["minute"] = 1020
        for customer in world["queue"]:
            abandon(world, customer, "toko tutup")
        world["queue"]=[]
        if world.get("phase")=="seller" and (world.get("case") or {}).get("id"):
            abandon(world, world["case"], "toko tutup")
            world.update(case=None,phase="buyer")
        close_day(world,world["day"])
    while total >= 1440:
        close_day(world,world["day"])
        world["day"]+=1;total-=1440
    clock["minute"]=total;update_status(world)
    retained=[]
    for customer in world["queue"]:
        waited=(world["day"]-customer.get("arrival_day",world["day"]))*1440+total-customer.get("arrival_minute",total)
        if waited>customer.get("patience_minutes",180):
            abandon(world, customer, "antrean terlalu lama")
        else:retained.append(customer)
    world["queue"]=retained
    for product in world["products"]:row(world,product)


def arrivals(world, mode):
    clock=world["calendar"]
    if not clock["store_open"] or clock["minute"]%60 or len(world["queue"])>=24:return
    from .buyer_agent import arrive
    rng=Random(73001+world["day"]*1440+clock["minute"])
    from datasets.behavior import arrival_count
    count=arrival_count(rng,clock["hour"],world["day"]%7)
    if count:arrive(None,world,rng,mode,count=count)
