"""Independent customer behavior policy shared by scenario training and runtime."""
def arrival_count(rng,hour,weekday):
    chance=(.9 if 11<=hour<=14 else .65)*(.8 if weekday in (5,6) else 1)
    return rng.randint(1,3) if rng.random()<chance else 0

def preference(category,weekday):
    return (1.6 if weekday<5 else .7) if category in ("Laptop","Printer") else 1.1

def synthetic_day(rng,day):
    totals=[0]*9
    weights=[preference(category,day%7) for category in ("Laptop","Laptop","Laptop","Monitor","Monitor","Monitor","Printer","Printer","Printer")]
    for hour in range(8,17):
        for _ in range(arrival_count(rng,hour,day%7)):
            sku=rng.choices(range(9),weights=weights)[0]
            persona=rng.randrange(3)
            q=rng.randint(1,2) if persona==0 else rng.randint(2,6) if persona==2 else rng.randint(1,4)
            budget_ratio=rng.uniform(.94,1.32)
            if budget_ratio>=1.11 and rng.random()<.75:totals[sku]+=q
    return totals
