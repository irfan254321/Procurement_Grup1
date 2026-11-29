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
    data=bundle()
    if data and kind=="priority":return float(data[kind].predict([features])[0])
    return float(data[kind].predict_proba([features])[0][1]) if data else fallback

def demand_prediction(product, day):
    rows=product.get("demand_dataset",{})
    history=[rows.get(str(d),{}).get("requested",0) for d in range(day-7,day)]
    if len([d for d in rows if int(d)<day])<7 or not bundle():return None
    history=([0]*7+history)[-7:]
    x=[history[-1],sum(history[-3:])/3,sum(history)/7,day%7]
    return max(0,float(bundle()["demand"].predict([x])[0]))
