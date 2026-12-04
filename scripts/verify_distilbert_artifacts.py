"""Independent checks for DistilBERT experiment outputs; no trainer imports."""
import argparse,csv,hashlib,json,zipfile
from pathlib import Path
from collections import defaultdict
import numpy as np
from sklearn.metrics import accuracy_score,precision_score,recall_score,f1_score,roc_auc_score,confusion_matrix

ROOT=Path(__file__).resolve().parents[1]
import sys
sys.path.insert(0,str(ROOT))
from scripts.run_baselines import GROUPS
EXPECTED='e3a61b3709ccaca842aeec7f525e273988cf3b1bab35151712cf89759a6724fa'
REVISION='12040accade4e8a0f71eabdb258fecc2e7e948be'
def rows(path):
    with Path(path).open(encoding='utf8',newline='') as f:return list(csv.DictReader(f))

def verify_validation(path, cal, manifest_rows):
    validation=rows(path)
    expected={(r['track'],r['fold'],r['review_id']):r for r in manifest_rows}
    seen={(r['track'],r['fold'],r['review_id']):r for r in validation}
    if len(seen)!=len(validation) or seen.keys()!=expected.keys() or cal.get('n')!=len(validation):
        raise AssertionError('Validation prediction coverage mismatch')
    for key, row in seen.items():
        source=expected[key]
        if (row['partition']!='validation' or row['true_label']!=source['label']
            or row['hotel']!=source['hotel'] or row['subgroup']!=source['subgroup']
            or row['config_sha256']!=cal['config_sha256']):
            raise AssertionError('Validation prediction provenance mismatch')
    labels=np.array([int(r['true_label']) for r in validation])
    margin=np.array([float(r['logit_deceptive'])-float(r['logit_truthful']) for r in validation])
    if not np.isfinite(margin).all() or cal.get('method')!='temperature':
        raise AssertionError('Invalid validation logits or calibration method')
    grid=np.exp(np.linspace(np.log(.05),np.log(20),1001))
    signed=(-1+2*labels)*margin
    losses=np.logaddexp(0,-signed/grid[:,None]).mean(axis=1)
    temperature=grid[losses.argmin()]
    probability=np.exp(-np.logaddexp(0,-margin/temperature))
    candidates=np.unique(np.r_[0,probability,1])
    calls=probability>=candidates[:,None]
    f1=2*(calls@labels)/(calls.sum(axis=1)+labels.sum())
    threshold=candidates[np.flatnonzero(f1==f1.max())[-1]]
    brier=np.mean((probability-labels)**2)
    bins=np.searchsorted(np.linspace(0,1,11)[1:-1],probability,side='right')
    ece=np.abs(np.bincount(bins,weights=labels-probability)).sum()/len(labels)
    for name,value in [('temperature',temperature),('threshold',threshold),('validation_brier',brier),('ece_10_bins',ece)]:
        if not np.isclose(float(cal[name]),value,rtol=0,atol=1e-10):
            raise AssertionError(f'Validation calibration mismatch for {name}')

def verify(archive,manifest,baseline,predictions=None,metrics_path=None,calibration_path=None,only_track=None,only_fold=None):
    if hashlib.sha256(Path(archive).read_bytes()).hexdigest()!=EXPECTED:raise AssertionError('Dataset checksum mismatch')
    m=rows(manifest); b=rows(baseline); source={}
    with zipfile.ZipFile(archive) as z:
        for name in z.namelist():
            p=name.split('/')
            if len(p)==5 and p[-1].endswith('.txt') and (p[1],p[2]) in GROUPS:
                sg,lab=GROUPS[(p[1],p[2])]; _,hotel,_=Path(p[-1]).stem.split('_')
                source['/'.join(p[1:])]={'hash':hashlib.sha256(z.read(name)).hexdigest(),'hotel':hotel,'subgroup':sg,'label':int(lab=='deceptive'),'fold':p[3]}
    groups=defaultdict(lambda:defaultdict(list)); errors=[]
    for r in m:
        if (only_track is None or r['track']==only_track) and (only_fold is None or r['fold']==only_fold):groups[(r['track'],r['fold'])][r['partition']].append(r)
    expected_folds={('original_benchmark',f'fold{i}') for i in range(1,6)}
    expected_folds|={('hotel_group_kfold',f'group_fold{i}') for i in range(1,6)}
    expected_folds={(t,f) for t,f in expected_folds if only_track in (None,t) and only_fold in (None,f)}
    if not expected_folds or groups.keys()!=expected_folds:errors.append('Fold coverage mismatch')
    for key,parts in groups.items():
        if set(parts)!={'train','validation','test'}:errors.append((key,'partitions missing'));continue
        id_sets={p:{r['review_id'] for r in rr} for p,rr in parts.items()}
        if set.union(*id_sets.values())!=source.keys():errors.append((key,'incomplete source coverage'))
        if {p:len(rr) for p,rr in parts.items()}!={'train':960,'validation':320,'test':320}:
            errors.append((key,'partition size mismatch'))
        for part,rr in parts.items():
            if len(id_sets[part])!=len(rr):errors.append((key,part,'duplicate IDs'))
            for r in rr:
                d=source.get(r['review_id'])
                if not d:errors.append((key,part,'unknown ID',r['review_id']));continue
                if (r['hotel']!=d['hotel'] or r['subgroup']!=d['subgroup'] or int(r['label'])!=d['label'] or r['text_sha256']!=d['hash'] or r['original_fold']!=d['fold']):errors.append((key,part,'source metadata mismatch',r['review_id']))
                if key[0]=='original_benchmark' and (part=='test')!=(d['fold']==key[1]):
                    errors.append((key,part,'original test boundary mismatch',r['review_id']))
        old={r['review_id'] for r in b if r['track']==key[0] and r['fold']==key[1] and r['membership']=='test'}
        if id_sets['test']!=old:errors.append((key,'baseline test IDs differ'))
        for i,a in enumerate(('train','validation','test')):
            for c in ('train','validation','test')[i+1:]:
                for fld in ('review_id','hotel','text_sha256'):
                    if {r[fld] for r in parts[a]}&{r[fld] for r in parts[c]}:errors.append((key,a,c,fld,'overlap'))
    result={'manifest_rows':len(m),'folds':len(groups)}
    cal=json.loads(Path(calibration_path).read_text(encoding='utf8')) if calibration_path else None
    if cal is not None:
        try:
            temperature=float(cal['temperature']); threshold=float(cal['threshold'])
            if not np.isfinite(temperature) or temperature<=0 or not 0<=threshold<=1:
                raise ValueError()
        except (KeyError,TypeError,ValueError):
            raise AssertionError('Invalid calibration temperature or threshold') from None
    if predictions:
        pr=rows(predictions); seen=set()
        if cal is not None:
            with (Path(calibration_path).parent/'best/model.safetensors').open('rb') as checkpoint:
                checkpoint_hash=hashlib.file_digest(checkpoint,'sha256').hexdigest()
        test_rows={(t,f,r['review_id']):r for (t,f),ps in groups.items() for r in ps.get('test',[])}
        for r in pr:
            k=(r['track'],r['fold'],r['review_id'])
            if k in seen:errors.append(('duplicate prediction',k))
            seen.add(k)
            try:
                y=int(r['true_label']); pred=int(r['predicted_label'])
                z=np.array([float(r['logit_truthful']),float(r['logit_deceptive'])]); score=float(r['raw_deceptive_score'])
                if y not in (0,1) or pred not in (0,1):errors.append(('invalid label',k))
                if source.get(r['review_id'],{}).get('label')!=y:errors.append(('incorrect true label',k))
                if r.get('checkpoint_revision')!=REVISION or r.get('model')!='distilbert/distilbert-base-uncased' or not r.get('config_sha256'):errors.append(('prediction provenance invalid',k))
                if not np.isfinite([*z,score]).all() or not 0<=score<=1:raise ValueError()
                q=np.exp(z-z.max()); q=q/q.sum()
                if abs(float(q[1])-score)>1e-6:errors.append(('score/logit mismatch',k))
                if int(np.argmax(z))!=pred:errors.append(('prediction/logit mismatch',k))
                if cal is not None:
                    manifest_row=test_rows.get(k,{})
                    if r.get('partition')!='test' or any(r.get(field)!=manifest_row.get(field) for field in ('hotel','subgroup')):
                        errors.append(('prediction group metadata mismatch',k))
                    if r.get('config_sha256')!=cal.get('config_sha256'):
                        errors.append(('calibration config hash mismatch',k))
                    if r.get('checkpoint_sha256')!=checkpoint_hash:
                        errors.append(('prediction checkpoint hash mismatch',k))
                    scaled=np.exp((z-z.max())/temperature)
                    saved=float(r['calibrated_deceptive_probability'])
                    if not 0<=saved<=1 or abs(float(scaled[1]/scaled.sum())-saved)>1e-6:
                        errors.append(('calibrated probability mismatch',k))
                    if int(r['threshold_predicted_label'])!=int(saved>=threshold):
                        errors.append(('threshold prediction mismatch',k))
            except (ValueError,KeyError,TypeError):errors.append(('invalid logits or score',k))
        expected=test_rows.keys()
        if seen!=expected:errors.append(('prediction coverage',len(seen),len(expected)))
        result['prediction_rows']=len(pr)
    if metrics_path and predictions and not errors:
        by=defaultdict(list)
        for r in pr:by[(r['track'],r['fold'])].append(r)
        metric_rows=rows(metrics_path)
        if len(metric_rows)!=len(by) or {(r['track'],r['fold']) for r in metric_rows}!=by.keys():
            raise AssertionError('Metric fold coverage mismatch')
        for mr in metric_rows:
            rr=by[(mr['track'],mr['fold'])]; y=[int(r['true_label']) for r in rr]; p=[int(r['threshold_predicted_label'] if cal is not None else r['predicted_label']) for r in rr]; s=[float(r['raw_deceptive_score']) for r in rr]
            vals={'n':len(rr),'accuracy':accuracy_score(y,p),'precision':precision_score(y,p) if any(v==1 for v in p) else None,'recall':recall_score(y,p) if any(v==1 for v in y) else None,'f1':f1_score(y,p) if any(v==1 for v in y) or any(v==1 for v in p) else None,'confusion_matrix':confusion_matrix(y,p,labels=[0,1]).tolist(),'roc_auc':roc_auc_score(y,s) if len(set(y))==2 else None}
            for n,v in vals.items():
                saved=json.loads(mr[n]) if n=='confusion_matrix' else (None if mr[n] in ('','None','null') else float(mr[n]))
                if (v is None)!=(saved is None) or (v is not None and (v!=saved if n=='confusion_matrix' else abs(float(v)-saved)>1e-10)):errors.append(('metric mismatch',mr['track'],mr['fold'],n))
    if cal is not None:
        testids={r['review_id'] for ps in groups.values() for r in ps.get('test',[])}
        validids={r['review_id'] for ps in groups.values() for r in ps.get('validation',[])}
        vids=set(cal.get('validation_review_ids',[]))
        if cal.get('fit_partition')!='validation' or cal.get('threshold_fit_partition')!='validation' or not vids or vids!=validids or vids&testids:errors.append(('calibration provenance invalid'))
        if cal.get('checkpoint_revision')!=REVISION:errors.append(('calibration revision mismatch'))
        if predictions and not errors:
            verify_validation(Path(calibration_path).parent/'validation_predictions.csv',cal,
                              [r for ps in groups.values() for r in ps['validation']])
    result['errors']=errors
    if errors:raise AssertionError(str(errors[:20]))
    result['passed']=True;return result
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--predictions',type=Path);p.add_argument('--metrics',type=Path);p.add_argument('--calibration',type=Path);p.add_argument('--track');p.add_argument('--fold');a=p.parse_args()
    print(json.dumps(verify(ROOT/'data/raw/op_spam_v1.4.zip',ROOT/'artifacts/experiments/distilbert/splits/split_manifest.csv',ROOT/'artifacts/experiments/baselines/split_manifest.csv',a.predictions,a.metrics,a.calibration,a.track,a.fold),indent=2))
