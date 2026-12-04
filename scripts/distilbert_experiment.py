"""Controlled fold orchestration, calibration, evaluation, and SVM comparison."""
from __future__ import annotations
import argparse, csv, hashlib, json, math, platform, statistics, subprocess, sys
import shutil, time
from collections import defaultdict
from pathlib import Path
import numpy as np
from sklearn.metrics import (accuracy_score, confusion_matrix, f1_score,
    precision_score, recall_score, roc_auc_score, brier_score_loss)
from sklearn.linear_model import LogisticRegression
from sklearn.isotonic import IsotonicRegression

ROOT=Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:sys.path.insert(0,str(ROOT))
OUT=ROOT/'artifacts/experiments/distilbert'
SPLITS=OUT/'splits/split_manifest.csv'
BASE=ROOT/'artifacts/experiments/baselines'
MODEL='distilbert/distilbert-base-uncased'; REVISION='12040accade4e8a0f71eabdb258fecc2e7e948be'
TRACKS=('original_benchmark','hotel_group_kfold')

def read_csv(path):
    with Path(path).open(encoding='utf-8',newline='') as f:return list(csv.DictReader(f))

def plan(manifest=SPLITS):
    rows=read_csv(manifest); return [(t,f) for t in TRACKS for f in sorted({r['fold'] for r in rows if r['track']==t})]

def fold_status(path:Path):
    cfg=path/'config.json'; hist=path/'history.json'; model=path/'best/model.safetensors'
    required=[cfg,hist,model,path/'predictions.csv',path/'validation_predictions.csv',path/'metrics.json',path/'fold_metrics.csv',path/'subgroup_hotel_errors.json',path/'calibration.json',path/'verification.json',path/'provenance.json']
    if not all(x.is_file() for x in required): return 'incomplete'
    try:
        c=json.loads(cfg.read_text()); h=json.loads(hist.read_text())
        if c.get('revision')!=REVISION or c.get('status')!='complete' or c.get('best_validation_loss') is None or not h:return 'incomplete'
        from safetensors import safe_open
        with safe_open(model,framework='pt',device='cpu') as sf:
            if not sf.keys():return 'corrupt'
        v=json.loads((path/'verification.json').read_text())
        if v.get('passed') is not True:return 'corrupt'
        from scripts.verify_distilbert_artifacts import verify
        track=path.parent.name;fold=path.name
        check=verify(ROOT/'data/raw/op_spam_v1.4.zip',SPLITS,BASE/'split_manifest.csv',path/'predictions.csv',path/'fold_metrics.csv',path/'calibration.json',track,fold)
        return 'complete' if check.get('passed') else 'corrupt'
    except Exception:return 'corrupt'

def safe_orchestration(manifest=SPLITS, output=OUT/'runs', resume=True):
    tasks=[]
    for track,fold in plan(manifest):
        dest=Path(output)/track/fold; status=fold_status(dest)
        if status=='complete': action='skip'
        elif status=='incomplete': action='train'
        elif status=='corrupt': action='restart_corrupt'
        else: action='train'
        tasks.append({'track':track,'fold':fold,'path':str(dest),'existing':status,'action':action})
    return tasks

def evaluated_label(row):
    return int(row.get('threshold_predicted_label', row['predicted_label']))

def metrics(rows):
    y=np.array([int(r['true_label']) for r in rows]); pred=np.array([evaluated_label(r) for r in rows]); score=np.array([float(r['raw_deceptive_score']) for r in rows])
    if not np.isfinite(score).all(): raise ValueError('Non-finite score')
    return {'n':len(rows),'accuracy':float(accuracy_score(y,pred)),
      'precision':float(precision_score(y,pred)) if np.any(pred==1) else None,
      'recall':float(recall_score(y,pred)) if np.any(y==1) else None,
      'f1':float(f1_score(y,pred)) if np.any(y==1) or np.any(pred==1) else None,
      'roc_auc':float(roc_auc_score(y,score)) if len(set(y))==2 else None,
      'confusion_matrix':confusion_matrix(y,pred,labels=[0,1]).tolist()}

def fit_calibrator(logits, labels, method='temperature'):
    """Validation-only scalar temperature via bounded deterministic NLL search."""
    z=np.asarray(logits,dtype=float); y=np.asarray(labels,dtype=int)
    if z.ndim!=2 or z.shape!=(len(y),2) or len(set(y))<2 or not np.isfinite(z).all(): raise ValueError('Invalid validation calibration data')
    if method!='temperature': raise ValueError('Only temperature scaling is supported')
    candidates=np.exp(np.linspace(math.log(.05),math.log(20),1001))
    losses=[]
    for t in candidates:
        s=z/t; s-=s.max(axis=1,keepdims=True); lse=np.log(np.exp(s).sum(axis=1)); losses.append(float(np.mean(lse-s[np.arange(len(y)),y])))
    return {'method':method,'temperature':float(candidates[int(np.argmin(losses))]),'fit_partition':'validation','n':len(y)}

def apply_temperature(logits, temperature):
    z=np.asarray(logits,dtype=float)/float(temperature); z-=z.max(axis=-1,keepdims=True); p=np.exp(z); return p/p.sum(axis=-1,keepdims=True)

def select_threshold(scores, labels):
    # Max validation F1; tie resolves toward the higher threshold.
    choices=sorted(set([0.0,1.0,*map(float,scores)])); return max(choices,key=lambda t:(f1_score(labels,np.asarray(scores)>=t,zero_division=0),t))

def compare_svm(distil_rows, track, fold, baseline=BASE/'predictions.csv'):
    rows=read_csv(baseline); svm=[r for r in rows if r['track']==track and r['fold']==fold and r['model']=='linear_svm_char' and r['feature']=='char']
    d={r['review_id']:r for r in distil_rows}; s={r['review_id']:r for r in svm}
    if len(d)!=len(distil_rows) or len(s)!=len(svm) or d.keys()!=s.keys(): raise ValueError('Prediction IDs do not exactly match character SVM')
    if any(int(d[k]['true_label'])!=int(s[k]['true_label']) for k in d): raise ValueError('Labels differ from SVM baseline')
    sy=[int(r['true_label']) for r in svm];sp=[int(r['predicted_label']) for r in svm];ss=[float(r['decision_score']) for r in svm]
    sm={'n':len(svm),'accuracy':float(accuracy_score(sy,sp)),
        'precision':float(precision_score(sy,sp)) if any(x==1 for x in sp) else None,
        'recall':float(recall_score(sy,sp)) if any(x==1 for x in sy) else None,
        'f1':float(f1_score(sy,sp)) if any(x==1 for x in sy) or any(x==1 for x in sp) else None,
        'roc_auc':float(roc_auc_score(sy,ss)) if len(set(sy))==2 else None,
        'confusion_matrix':confusion_matrix(sy,sp,labels=[0,1]).tolist()}
    return metrics(distil_rows),sm

def predict_partition(records, model, tokenizer, device, max_length, track, fold, partition):
    """Return ID-only predictions; caller chooses a manifest partition explicitly."""
    import torch
    from scripts.distilbert_pipeline import predict
    model.eval(); result=[]
    with torch.inference_mode():
        for r in records:
            out=predict(r['text'],model,tokenizer,device,max_length)
            result.append({'track':track,'fold':fold,'partition':partition,'review_id':r['review_id'],
              'hotel':r['hotel'],'subgroup':r['subgroup'],'true_label':int(r['target']),
              'predicted_label':out['label_id'],'logit_truthful':out['raw_logits'][0],
              'logit_deceptive':out['raw_logits'][1],
              'raw_truthful_score':out['softmax_scores']['truthful'],
              'raw_deceptive_score':out['softmax_scores']['deceptive'],
              'calibrated_deceptive_probability':''})
    if len({x['review_id'] for x in result})!=len(records):raise ValueError('Duplicate prediction IDs')
    return result

def evaluate_groups(rows):
    output={'overall':metrics(rows),'subgroups':{},'hotels':{},'errors':[]}
    for field,key in [('subgroup','subgroups'),('hotel','hotels')]:
        for value in sorted({r[field] for r in rows}):output[key][value]=metrics([r for r in rows if r[field]==value])
    for r in rows:
        if evaluated_label(r)!=int(r['true_label']):
            output['errors'].append({'review_id':r['review_id'],'hotel':r['hotel'],'subgroup':r['subgroup'],
              'true_label':int(r['true_label']),'predicted_label':evaluated_label(r),
              'error_type':'false_positive' if int(r['true_label'])==0 else 'false_negative',
              'raw_deceptive_score':float(r['raw_deceptive_score'])})
    return output

def calibration_artifact(validation_rows, test_ids, checkpoint, config):
    """Fit and lock calibration using validation records; reject test provenance."""
    ids=[r['review_id'] for r in validation_rows]
    if not ids or len(ids)!=len(set(ids)) or set(ids)&set(test_ids):raise ValueError('Calibration IDs invalid or overlap test')
    logits=[[float(r['logit_truthful']),float(r['logit_deceptive'])] for r in validation_rows]
    labels=[int(r['true_label']) for r in validation_rows]
    fitted=fit_calibrator(logits,labels)
    probs=apply_temperature(logits,fitted['temperature'])[:,1]
    fitted.update({'validation_review_ids':ids,'checkpoint':str(checkpoint),'checkpoint_revision':REVISION,'config_sha256':hashlib.sha256(json.dumps(config,sort_keys=True).encode()).hexdigest(),
      'validation_brier':float(brier_score_loss(labels,probs)),
      'ece_10_bins':float(expected_calibration_error(labels,probs)),
      'threshold':float(select_threshold(probs,labels)),'threshold_fit_partition':'validation'})
    return fitted

def expected_calibration_error(labels, probabilities, bins=10):
    y=np.asarray(labels,dtype=int);p=np.asarray(probabilities,dtype=float)
    if len(y)!=len(p) or not len(y) or not np.isfinite(p).all():raise ValueError('Invalid calibration inputs')
    edges=np.linspace(0,1,bins+1); ece=0.0
    for i in range(bins):
        mask=(p>=edges[i])&(p<(edges[i+1] if i<bins-1 else edges[i+1]+1e-12))
        if mask.any():ece+=mask.mean()*abs(y[mask].mean()-p[mask].mean())
    return float(ece)

def write_predictions(path, rows):
    if not rows:raise ValueError('Refusing empty prediction artifact')
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)

def evaluate_saved_predictions(path, calibration=None):
    rows=read_csv(path)
    if calibration:
        p=apply_temperature([[float(r['logit_truthful']),float(r['logit_deceptive'])] for r in rows],calibration['temperature'])[:,1]
        for r,score in zip(rows,p):
            r['calibrated_deceptive_probability']=float(score)
            r['threshold_predicted_label']=int(score>=calibration['threshold'])
    return evaluate_groups(rows)

def execute_fold(task, output_root=OUT/'runs', train_command=True):
    """Execute train -> validation lock -> test prediction -> verify -> complete."""
    from scripts.distilbert_pipeline import load_records, load_model, load_tokenizer
    from scripts.verify_distilbert_artifacts import verify
    dest=Path(task['path']); status=fold_status(dest)
    if status=='complete':return {'status':'skipped','path':str(dest)}
    if train_command and dest.exists() and any(dest.iterdir()):
        archived=dest.with_name(dest.name+f'.{status}-{int(time.time())}')
        dest.rename(archived)
    dest.mkdir(parents=True,exist_ok=True)
    log=dest/'training.log'
    if train_command:
        cmd=[sys.executable,str(ROOT/'scripts/distilbert_pipeline.py'),
             '--track',task['track'],'--fold',task['fold'],'--output-dir',str(dest)]
        with log.open('w',encoding='utf8') as f:subprocess.run(cmd,cwd=ROOT,stdout=f,stderr=subprocess.STDOUT,check=True)
    cfg=json.loads((dest/'config.json').read_text(encoding='utf8'))
    if cfg.get('revision')!=REVISION:raise ValueError('Checkpoint revision does not match approved revision')
    records={r['review_id']:r for r in load_records()}
    split=read_csv(SPLITS); mine=[r for r in split if r['track']==task['track'] and r['fold']==task['fold']]
    def materialize(part):
        return [{**records[r['review_id']]} for r in mine if r['partition']==part]
    train_rows=materialize('train'); val_rows=materialize('validation'); test_rows=materialize('test')
    model,device=load_model(dest/'best',cfg['device']); tokenizer=load_tokenizer(dest/'best')
    with (dest/'best/model.safetensors').open('rb') as checkpoint:
        checkpoint_hash=hashlib.file_digest(checkpoint,'sha256').hexdigest()
    prov={'model':MODEL,'checkpoint_revision':REVISION,'checkpoint_path':str((dest/'best').resolve()),
          'checkpoint_sha256':checkpoint_hash,
          'config_sha256':hashlib.sha256(json.dumps(cfg,sort_keys=True).encode()).hexdigest()}
    validation=predict_partition(val_rows,model,tokenizer,device,int(cfg['max_length']),task['track'],task['fold'],'validation')
    for row in validation:row.update(prov)
    write_predictions(dest/'validation_predictions.csv',validation)
    cal=calibration_artifact(validation,{r['review_id'] for r in test_rows},dest/'best',cfg)
    cal['fit_partition']='validation';cal['threshold_fit_partition']='validation'
    (dest/'calibration.json').write_text(json.dumps(cal,indent=2),encoding='utf8')
    test=predict_partition(test_rows,model,tokenizer,device,int(cfg['max_length']),task['track'],task['fold'],'test')
    for row in test:row.update(prov)
    probs=apply_temperature([[x['logit_truthful'],x['logit_deceptive']] for x in test],cal['temperature'])[:,1]
    for row,prob in zip(test,probs):row['calibrated_deceptive_probability']=float(prob);row['threshold_predicted_label']=int(prob>=cal['threshold'])
    write_predictions(dest/'predictions.csv',test)
    report=evaluate_groups(test)
    (dest/'metrics.json').write_text(json.dumps(report['overall'],indent=2),encoding='utf8')
    metric_row={'track':task['track'],'fold':task['fold'],**report['overall']}
    metric_file=dest/'fold_metrics.csv'
    with metric_file.open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(metric_row));w.writeheader();w.writerow({k:json.dumps(v) if isinstance(v,(dict,list)) else ('None' if v is None else v) for k,v in metric_row.items()})
    (dest/'subgroup_hotel_errors.json').write_text(json.dumps({k:report[k] for k in ('subgroups','hotels','errors')},indent=2),encoding='utf8')
    (dest/'provenance.json').write_text(json.dumps({**prov,'software':cfg.get('software'),'hardware':cfg.get('hardware'),'seed':cfg.get('seed'),'track':task['track'],'fold':task['fold']},indent=2),encoding='utf8')
    # Verify a fold-scoped manifest/prediction set independently; metric CSV uses the verifier schema.
    verification=verify(ROOT/'data/raw/op_spam_v1.4.zip',SPLITS,BASE/'split_manifest.csv',dest/'predictions.csv',metric_file,dest/'calibration.json',task['track'],task['fold'])
    (dest/'verification.json').write_text(json.dumps(verification,indent=2),encoding='utf8')
    cfg['status']='complete';cfg['verification']='passed';(dest/'config.json').write_text(json.dumps(cfg,indent=2),encoding='utf8')
    return {'status':'complete','path':str(dest),'metrics':report['overall'],'verification':verification}

def aggregate_report(output=OUT/'runs', report_dir=OUT/'reports'):
    folds=safe_orchestration(SPLITS,output,True)
    if any(x['existing']!='complete' for x in folds):raise RuntimeError('Aggregate report requires ten verified complete folds')
    result={'limitations':['One English-language hotel-review corpus.','The two tracks are different partitions of the same corpus, not independent external validation datasets.','No evidence here establishes performance for Pakistani, international, product, Urdu-script, or Roman Urdu reviews.'], 'tracks':{}}
    for track in TRACKS:
        per=[]; sub=defaultdict(list); hotels=defaultdict(list); svm_per=[]; errors=[]; calibrations=[]
        for task in [x for x in folds if x['track']==track]:
            d=Path(task['path']); pred=read_csv(d/'predictions.csv'); met=evaluate_groups(pred); svm,svm_metric=compare_svm(pred,track,task['fold'])
            per.append({'fold':task['fold'],**met['overall']});svm_per.append({'fold':task['fold'],**svm_metric})
            for name,value in met['subgroups'].items():sub[name].append({'fold':task['fold'],**value})
            for name,value in met['hotels'].items():hotels[name].append({'fold':task['fold'],**value})
            errors.extend(met['errors']);calibrations.append(json.loads((d/'calibration.json').read_text()))
        aggregate={}
        for name in ('accuracy','precision','recall','f1','roc_auc'):
            vals=[r[name] for r in per if r[name] is not None]
            aggregate[name]={'mean':statistics.mean(vals) if vals else None,'sd':statistics.stdev(vals) if len(vals)>1 else (0.0 if vals else None),'defined_folds':len(vals)}
        svm_agg={}
        for name in ('accuracy','precision','recall','f1','roc_auc'):
            vals=[r[name] for r in svm_per if r[name] is not None];svm_agg[name]={'mean':statistics.mean(vals) if vals else None,'sd':statistics.stdev(vals) if len(vals)>1 else (0.0 if vals else None)}
        result['tracks'][track]={'folds':per,'aggregate':aggregate,'svm_folds':svm_per,'svm_aggregate':svm_agg,
          'subgroups':dict(sub),'hotels':dict(hotels),'errors':errors,'calibration':calibrations}
    report_dir=Path(report_dir);report_dir.mkdir(parents=True,exist_ok=True)
    (report_dir/'comparison.json').write_text(json.dumps(result,indent=2),encoding='utf8')
    lines=['# DistilBERT and Character SVM comparison','',*['- '+x for x in result['limitations']],'']
    for track,data in result['tracks'].items():
        lines += [f"## {track}",'','| Metric | DistilBERT mean ± SD | Character Linear SVM mean ± SD |','|---|---:|---:|']
        for metric in ('accuracy','precision','recall','f1','roc_auc'):
            a=data['aggregate'][metric];b=data['svm_aggregate'].get(metric)
            av='undefined' if a['mean'] is None else f"{a['mean']:.4f} ± {a['sd']:.4f}"
            bv='n/a' if b is None else f"{b['mean']:.4f} ± {b['sd']:.4f}"
            lines.append(f"| {metric} | {av} | {bv} |")
        lines.append('')
        lines.append('Calibration uses validation predictions only. Scores are corpus-calibrated estimates, not probabilities of real-world fraud; validation sample size is limited to 320 reviews per fold.')
        lines.append('')
    (report_dir/'comparison.md').write_text('\n'.join(lines),encoding='utf8')
    return result

def main():
    p=argparse.ArgumentParser(); p.add_argument('--dry-run',action='store_true'); p.add_argument('--resume',action='store_true'); p.add_argument('--manifest',type=Path,default=SPLITS); p.add_argument('--output',type=Path,default=OUT/'runs');p.add_argument('--aggregate',action='store_true'); a=p.parse_args()
    if a.aggregate:
        print(json.dumps(aggregate_report(a.output),indent=2));return
    tasks=safe_orchestration(a.manifest,a.output,a.resume)
    print(json.dumps({'planned':len(tasks),'tasks':tasks},indent=2))
    if a.dry_run:return
    prereg={'checkpoint':MODEL,'revision':REVISION,'split_manifest_sha256':hashlib.sha256(Path(a.manifest).read_bytes()).hexdigest(),
      'baseline_prediction_sha256':hashlib.sha256((BASE/'predictions.csv').read_bytes()).hexdigest(),
      'seed':1729,'max_length':256,'batch_size':2,'gradient_accumulation':8,'effective_batch_size':16,
      'epochs':3,'optimizer':'AdamW','learning_rate':2e-5,'weight_decay':.01,'scheduler':'linear','warmup_ratio':.1,
      'checkpoint_selection':'lowest validation loss','calibration':'validation-only temperature scaling',
      'threshold':'validation-only maximum deceptive-class F1; ties select higher threshold',
      'classification_rule':'calibrated deceptive probability at or above the locked validation threshold',
      'primary_metrics':['accuracy','precision','recall','f1','roc_auc','confusion_matrix'],
      'positive_label':'deceptive=1','test_tuning':False}
    prereg_path=OUT/'runs/preregistered_protocol.json';prereg_path.parent.mkdir(parents=True,exist_ok=True)
    if prereg_path.exists() and json.loads(prereg_path.read_text())!=prereg:raise SystemExit('Existing pre-registration differs; refusing to alter protocol.')
    prereg_path.write_text(json.dumps(prereg,indent=2),encoding='utf8')
    for task in tasks:
        if task['action']=='skip':continue
        try: execute_fold(task,a.output)
        except Exception as exc:
            dest=Path(task['path']);dest.mkdir(parents=True,exist_ok=True)
            (dest/'failure.json').write_text(json.dumps({'track':task['track'],'fold':task['fold'],'error_type':type(exc).__name__,'message':str(exc)},indent=2),encoding='utf8')
            raise
    aggregate_report(a.output)
if __name__=='__main__': main()
