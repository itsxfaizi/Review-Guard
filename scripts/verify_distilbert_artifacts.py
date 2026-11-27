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
def verify(archive,manifest,baseline,predictions=None,metrics_path=None,calibration_path=None,only_track=None,only_fold=None):
    if hashlib.sha256(Path(archive).read_bytes()).hexdigest()!=EXPECTED:raise AssertionError('Dataset checksum mismatch')
    m=rows(manifest); b=rows(baseline); source={}
    with zipfile.ZipFile(archive) as z:
        for name in z.namelist():
            p=name.split('/')
            if len(p)==5 and p[-1].endswith('.txt') and (p[1],p[2]) in GROUPS:
                sg,lab=GROUPS[(p[1],p[2])]; _,hotel,_=Path(p[-1]).stem.split('_')
                source['/'.join(p[1:])]={'hash':hashlib.sha256(z.read(name)).hexdigest(),'hotel':hotel,'subgroup':sg,'label':int(lab=='deceptive')}
    groups=defaultdict(lambda:defaultdict(list)); errors=[]
    for r in m:
        if (only_track is None or r['track']==only_track) and (only_fold is None or r['fold']==only_fold):groups[(r['track'],r['fold'])][r['partition']].append(r)
    for key,parts in groups.items():
        if set(parts)!={'train','validation','test'}:errors.append((key,'partitions missing'));continue
        id_sets={p:{r['review_id'] for r in rr} for p,rr in parts.items()}
        for part,rr in parts.items():
            if len(id_sets[part])!=len(rr):errors.append((key,part,'duplicate IDs'))
            for r in rr:
                d=source.get(r['review_id'])
                if not d:errors.append((key,part,'unknown ID',r['review_id']));continue
                if (r['hotel']!=d['hotel'] or r['subgroup']!=d['subgroup'] or int(r['label'])!=d['label'] or r['text_sha256']!=d['hash']):errors.append((key,part,'source metadata mismatch',r['review_id']))
        old={r['review_id'] for r in b if r['track']==key[0] and r['fold']==key[1] and r['membership']=='test'}
        if id_sets['test']!=old:errors.append((key,'baseline test IDs differ'))
        for i,a in enumerate(('train','validation','test')):
            for c in ('train','validation','test')[i+1:]:
                for fld in ('review_id','hotel','text_sha256'):
                    if {r[fld] for r in parts[a]}&{r[fld] for r in parts[c]}:errors.append((key,a,c,fld,'overlap'))
    result={'manifest_rows':len(m),'folds':len(groups)}
    if predictions:
        pr=rows(predictions); seen=set()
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
            except (ValueError,KeyError,TypeError):errors.append(('invalid logits or score',k))
        expected={(t,f,r['review_id']) for (t,f),ps in groups.items() for r in ps['test']}
        if seen!=expected:errors.append(('prediction coverage',len(seen),len(expected)))
        result['prediction_rows']=len(pr)
    if metrics_path and predictions:
        by=defaultdict(list)
        for r in pr:by[(r['track'],r['fold'])].append(r)
        for mr in rows(metrics_path):
            rr=by[(mr['track'],mr['fold'])]; y=[int(r['true_label']) for r in rr]; p=[int(r['predicted_label']) for r in rr]; s=[float(r['raw_deceptive_score']) for r in rr]
            vals={'n':len(rr),'accuracy':accuracy_score(y,p),'precision':precision_score(y,p) if any(v==1 for v in p) else None,'recall':recall_score(y,p) if any(v==1 for v in y) else None,'f1':f1_score(y,p) if any(v==1 for v in y) or any(v==1 for v in p) else None,'confusion_matrix':confusion_matrix(y,p,labels=[0,1]).tolist(),'roc_auc':roc_auc_score(y,s) if len(set(y))==2 else None}
            for n,v in vals.items():
                saved=json.loads(mr[n]) if n=='confusion_matrix' else (None if mr[n] in ('','None','null') else float(mr[n]))
                if (v is None)!=(saved is None) or (v is not None and (v!=saved if n=='confusion_matrix' else abs(float(v)-saved)>1e-10)):errors.append(('metric mismatch',mr['track'],mr['fold'],n))
    if calibration_path:
        cal=json.loads(Path(calibration_path).read_text(encoding='utf8'))
        testids={r['review_id'] for ps in groups.values() for r in ps.get('test',[])}
        validids={r['review_id'] for ps in groups.values() for r in ps.get('validation',[])}
        vids=set(cal.get('validation_review_ids',[]))
        if cal.get('fit_partition')!='validation' or cal.get('threshold_fit_partition')!='validation' or not vids or not vids<=validids or vids&testids:errors.append(('calibration provenance invalid'))
        if cal.get('checkpoint_revision')!=REVISION:errors.append(('calibration revision mismatch'))
    result['errors']=errors
    if errors:raise AssertionError(str(errors[:20]))
    result['passed']=True;return result
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--predictions',type=Path);p.add_argument('--metrics',type=Path);p.add_argument('--calibration',type=Path);p.add_argument('--track');p.add_argument('--fold');a=p.parse_args()
    print(json.dumps(verify(ROOT/'data/raw/op_spam_v1.4.zip',ROOT/'artifacts/experiments/distilbert/splits/split_manifest.csv',ROOT/'artifacts/experiments/baselines/split_manifest.csv',a.predictions,a.metrics,a.calibration,a.track,a.fold),indent=2))
