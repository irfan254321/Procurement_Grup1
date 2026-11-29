"""Re-evaluate frozen model artifacts; this command never fits a model."""
import json
from hashlib import sha256
import joblib
from sklearn.metrics import balanced_accuracy_score,accuracy_score,mean_absolute_error
from domain import DATA,read_purchases,load_models
from predictive import bundle
from training.procurement import examples,SEED
from training.predictive import generate

def evaluate():
    report,models=load_models()
    if report['source_sha256']!=sha256((DATA/'spend_analysis_dataset.csv').read_bytes()).hexdigest():
        raise ValueError('Source dataset changed; retrain before reporting training scores.')
    rows=sorted((r for r in read_purchases() if r['Category']=='Electronics'),key=lambda r:(r['PurchaseDate'],r['TransactionID']))
    data=[examples(part,SEED+i) for i,part in enumerate((rows[:100],rows[100:123],rows[123:]))]
    for role,entry in report['agents'].items():
        x,y=data[0][role];majority=int(sum(y)>=len(y)/2)
        for name,model in models[role].items():
            result=entry['candidates'][name]
            result['train']=float(balanced_accuracy_score(y,model.predict(x)))
            for split,index in [('validation',1),('balanced',2)]:
                sx,sy=data[index][role];result[split]=float(balanced_accuracy_score(sy,model.predict(sx)))
        ty=data[2][role][1]
        entry.update(metric='balanced_accuracy',baseline_test_balanced=float(balanced_accuracy_score(ty,[majority]*len(ty))),
                     baseline_test_accuracy=float(accuracy_score(ty,[majority]*len(ty))),
                     split_sizes={split:len(data[index][role][1]) for index,split in enumerate(['train','validation','test'])})
    report['evaluation_note']='All displayed splits use balanced accuracy; synthetic business-rule imitation, not operational forecast validation.'
    (DATA/'metrics.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    path=DATA/'predictive-metrics.json';prediction=json.loads(path.read_text(encoding='utf-8'))
    splits={name:generate(prediction['seeds'][name]) for name in ('train','validation','test')}
    for name,result in prediction['tasks'].items():
        model=bundle()[name];train_y=splits['train'][name][1];majority=int(sum(train_y)>=len(train_y)/2)
        result['split_sizes']={}
        for split,data in splits.items():
            x,y=data[name];result['split_sizes'][split]=len(y)
            if name=='demand':
                result[split]=float(mean_absolute_error(y,model.predict(x)))
                result[split+'_mean7_mae']=float(mean_absolute_error(y,[row[2] for row in x]))
            else:
                pred=model.predict(x) if name=='priority' else model.predict_proba(x)[:,1]>=result['threshold']
                result[split]=float(balanced_accuracy_score(y,pred))
                result['baseline_'+split+'_balanced']=float(balanced_accuracy_score(y,[majority]*len(y)))
    prediction['evaluation_note']='Frozen models; thresholds fixed from validation. Baseline majority class is chosen from training only. Synthetic scenario seeds differ but generator policy is shared; not an independent real-world test.'
    path.write_text(json.dumps(prediction,indent=2),encoding='utf-8')
    print('Updated train/validation/test metrics and baselines. Model artifacts unchanged.')

if __name__=='__main__':evaluate()
