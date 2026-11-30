"""Four algorithm families; independent synthetic outcomes are explicitly labelled."""
from functools import lru_cache
from math import exp
from random import Random
from paths import DATA
VERSION=1
ARTIFACT=DATA/"predictive.joblib"

def risk_features(vendor, carrier, quantity, days, distance=15, packing=1):
    return [vendor,carrier,quantity,days,distance,packing]

def environment_risk(x):
    v,c,q,d,km,packing=x
    return (1/(1+exp(-(-3.1+.32*v+.35*c+.022*q+.08*km-.25*d))),
            1/(1+exp(-(-4+.3*v+.18*c+.035*q+.025*km-.85*packing))))

def response_probability(ratio, quantity, capacity, round_no):
    return 1/(1+exp(-((ratio-1)*18+1.0-1.5*quantity/max(1,capacity)+.25*round_no)))

@lru_cache(maxsize=1)
def bundle():
    import joblib
    try:
        data=joblib.load(ARTIFACT)
        return data if data.get("version")==VERSION else None
    except (OSError,ValueError,EOFError):return None

def probability(kind, features, fallback=.1):
    return probabilities(kind,[features],fallback)[0]

def probabilities(kind, features, fallback=None):
    """Batch candidate offers in one estimator call, especially nearest-neighbor search."""
    data=bundle()
    if not data:return [fallback]*len(features)
    if kind=="priority":return data[kind].predict(features).astype(float).tolist()
    return data[kind].predict_proba(features)[:,1].astype(float).tolist()

def completed_demand_rows(product, day):
    """Thirty completed days, including observed zero demand; never today's partial data."""
    return {date: row for date, row in product.get("demand_dataset", {}).items()
            if day-30 <= int(date) < day and row.get("closed") is not False}

def demand_prediction(product, day):
    rows=completed_demand_rows(product, day)
    if not all(str(d) in rows for d in range(day-7,day)) or not bundle():return None
    history=[rows.get(str(d),{}).get("requested",0) for d in range(day-7,day)]
    history=([0]*7+history)[-7:]
    x=[history[-1],sum(history[-3:])/3,sum(history)/7,day%7]
    return max(0,float(bundle()["demand"].predict([x])[0]))
