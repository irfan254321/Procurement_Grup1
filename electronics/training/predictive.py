"""Reproducible simulated electronics benchmark; no real-world accuracy claim."""
import csv,json,math
from random import Random
import joblib
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.linear_model import LogisticRegression
from sklearn.neighbors import KNeighborsClassifier
from sklearn.svm import SVC
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import mean_absolute_error,balanced_accuracy_score
from predictive import VERSION,ARTIFACT,environment_risk,response_probability
from paths import DATA,PROCUREMENT_SOURCE,SUPPLIER_SOURCE

def generate(seed):
    rng=Random(seed);result={k:([],[]) for k in ('demand','late','damage','response','priority')}
    from datasets.behavior import synthetic_day
    histories=[[] for _ in range(9)]
    for day in range(180):
        values=synthetic_day(rng,day)
        for sku,value in enumerate(values):
            history=histories[sku]
            if len(history)>=7:
                x=[history[-1],sum(history[-3:])/3,sum(history[-7:])/7,day%7]
                result['demand'][0].append(x);result['demand'][1].append(value)
            history.append(value)
    for _ in range(3500):
        x=[rng.randrange(4),rng.randrange(3),rng.randint(1,40),rng.randint(1,6),rng.randint(8,35),rng.randrange(2)]
        late,damage=environment_risk(x)
        for kind,p in [('late',late),('damage',damage)]:
            result[kind][0].append(x);result[kind][1].append(int(rng.random()<p))
        ratio=rng.uniform(.85,1.3);q=rng.randint(1,20);cap=rng.randint(5,25);r=rng.randint(1,3)
        result['response'][0].append([ratio,q/cap,r]);result['response'][1].append(int(rng.random()<response_probability(ratio,q,cap,r)))
        price=rng.uniform(.8,1.3);capacity=rng.uniform(.2,2);risk=rng.random();lead=rng.uniform(.1,1.5)
        result['priority'][0].append([price,capacity,risk,lead]);result['priority'][1].append(int(price+.25*risk+.15*lead-.15*min(capacity,1)<1.1 and lead<=1 and capacity>0))
    return result

def train():
    training,validation,test=[generate(seed) for seed in (441,442,443)]
    models=dict(demand=GradientBoostingRegressor(n_estimators=80,max_depth=2,random_state=42),
        late=make_pipeline(StandardScaler(),LogisticRegression()),damage=make_pipeline(StandardScaler(),LogisticRegression()),
        response=make_pipeline(StandardScaler(),KNeighborsClassifier(n_neighbors=45)),
        priority=make_pipeline(StandardScaler(),SVC(random_state=42)))
    report={'version':VERSION,'source':'synthetic electronics scenarios','seeds':{'train':441,'validation':442,'test':443},
            'sources_retained':[str(PROCUREMENT_SOURCE.name),str(SUPPLIER_SOURCE.name)],
            'note':'Public datasets remain historical references/benchmarks. New outcomes are independent simulated draws; not validated on real electronics.','tasks':{}}
    for name,model in models.items():
        model.fit(*training[name]);scores={}
        threshold=.5
        if name in ('late','damage','response'):
            probabilities=model.predict_proba(validation[name][0])[:,1]
            threshold=max([i/100 for i in range(2,80,2)],key=lambda t:balanced_accuracy_score(validation[name][1],probabilities>=t))
            scores['threshold']=threshold
        for split,data in [('train',training),('validation',validation),('test',test)]:
            x,y=data[name];pred=model.predict(x) if name in ("demand","priority") else model.predict_proba(x)[:,1]>=threshold
            scores[split]=float(mean_absolute_error(y,pred) if name=='demand' else balanced_accuracy_score(y,pred))
            if name!='demand':scores['baseline_'+split+'_balanced']=float(balanced_accuracy_score(y,[int(sum(training[name][1])>=len(training[name][1])/2)]*len(y)))
        if name=='demand':
            scores['test_mean7_mae']=mean_absolute_error(test[name][1],[x[2] for x in test[name][0]])
        report['tasks'][name]={'algorithm':type(model.steps[-1][1]).__name__ if hasattr(model,'steps') else type(model).__name__,'metric':'MAE' if name=='demand' else 'balanced_accuracy',**scores}
    joblib.dump({'version':VERSION,**models},ARTIFACT)
    (DATA/'predictive-metrics.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    with (DATA/'synthetic-demand.csv').open('w',newline='',encoding='utf-8') as f:
        writer=csv.writer(f);writer.writerow(['split','lag1','mean3','mean7','weekday','requested','source'])
        for split,data in [('train',training),('validation',validation),('test',test)]:
            for x,y in zip(*data['demand']):writer.writerow([split,*x,y,'synthetic'])
    print(json.dumps(report,indent=2))
if __name__=='__main__':
    import sys
    from predictive import bundle
    if '--ensure' not in sys.argv or bundle() is None or not (DATA/'predictive-metrics.json').is_file():
        train()
