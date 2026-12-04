import csv, json, tempfile, unittest, math
from pathlib import Path
from unittest.mock import patch
from scripts.distilbert_experiment import (safe_orchestration, metrics, fit_calibrator,
    apply_temperature, select_threshold, compare_svm, REVISION, predict_partition,
    evaluate_groups, calibration_artifact)
from scripts.verify_distilbert_artifacts import verify

class ExperimentTests(unittest.TestCase):
 def test_dry_plan_and_resume_states(self):
  with tempfile.TemporaryDirectory() as td:
   root=Path(td); manifest=root/'m.csv'
   with manifest.open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=['track','fold']);w.writeheader()
    for t in ('original_benchmark','hotel_group_kfold'):
     for i in range(1,6):w.writerow({'track':t,'fold':f'fold{i}'})
   tasks=safe_orchestration(manifest,root/'out',True)
   self.assertEqual(len(tasks),10);self.assertTrue(all(x['action']=='train' for x in tasks))
   dest=root/'out'/tasks[0]['track']/tasks[0]['fold'];(dest/'best').mkdir(parents=True)
   from safetensors.torch import save_file
   save_file({'w':__import__('torch').tensor([1.])},dest/'best/model.safetensors')
   (dest/'history.json').write_text('[{"epoch":1}]');(dest/'config.json').write_text(json.dumps({'revision':REVISION,'best_validation_loss':.5,'status':'complete'}))
   for name in ('predictions.csv','validation_predictions.csv','metrics.json','fold_metrics.csv','subgroup_hotel_errors.json','calibration.json','verification.json','provenance.json'):(dest/name).write_text(json.dumps({'passed':True}) if name.endswith('json') else 'x')
   with patch('scripts.verify_distilbert_artifacts.verify',return_value={'passed':True}):
    self.assertEqual(safe_orchestration(manifest,root/'out',True)[0]['action'],'skip')
    self.assertEqual(safe_orchestration(manifest,root/'out',False)[0]['action'],'skip')
 def test_fixture_fold_end_to_end_and_resume(self):
  import scripts.distilbert_experiment as ex
  import scripts.distilbert_pipeline as pipe
  import scripts.verify_distilbert_artifacts as verifier
  with tempfile.TemporaryDirectory() as td:
   root=Path(td); sm=root/'splits.csv';out=root/'fold'; rows=[]
   data=[]
   for part,hotel,sub,label in [('train','t1','positive_truthful',0),('train','t2','negative_deceptive',1),('validation','v1','positive_truthful',0),('validation','v2','negative_deceptive',1),('test','x1','positive_truthful',0),('test','x2','negative_deceptive',1)]:
    rid=f'{hotel}.txt'; rows.append(dict(track='original_benchmark',fold='fold1',partition=part,review_id=rid,hotel=hotel,original_fold='fold1',subgroup=sub,label=label,text_sha256=rid))
    data.append(dict(review_id=rid,hotel=hotel,subgroup=sub,target=label,text='fixture'))
   with sm.open('w',newline='') as f:w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
   out.mkdir();(out/'best').mkdir()
   from safetensors.torch import save_file
   save_file({'w':__import__('torch').tensor([1.])},out/'best/model.safetensors')
   (out/'history.json').write_text('[{"epoch":1}]');(out/'config.json').write_text(json.dumps({'revision':REVISION,'device':'cpu','max_length':8,'best_validation_loss':.4}))
   fake_model=type('M',(),{'eval':lambda self:self})()
   def fake_predict(text,model,tok,device,max_length):return {'label_id':0,'raw_logits':[1.,0.],'softmax_scores':{'truthful':.7310586,'deceptive':.2689414}}
   task={'track':'original_benchmark','fold':'fold1','path':str(out)}
   def fake_preds(rr,model,tok,device,maxlen,track,fold,partition):return [{'track':track,'fold':fold,'partition':partition,'review_id':r['review_id'],'hotel':r['hotel'],'subgroup':r['subgroup'],'true_label':r['target'],'predicted_label':0,'logit_truthful':1.,'logit_deceptive':0.,'raw_truthful_score':.7310586,'raw_deceptive_score':.2689414,'calibrated_deceptive_probability':''} for r in rr]
   with patch.object(ex,'SPLITS',sm),patch.object(pipe,'load_records',return_value=data),patch.object(pipe,'load_model',return_value=(fake_model,'cpu')),patch.object(pipe,'load_tokenizer',return_value=object()),patch.object(ex,'predict_partition',side_effect=fake_preds),patch.object(verifier,'verify',return_value={'passed':True,'prediction_rows':2}):
    result=ex.execute_fold(task,train_command=False)
    self.assertEqual(result['status'],'complete');self.assertEqual(ex.fold_status(out),'complete')
    self.assertEqual(len(ex.read_csv(out/'predictions.csv')),2)
    self.assertEqual(ex.execute_fold(task,train_command=False)['status'],'skipped')
 def test_aggregate_report_keeps_tracks_separate_and_reruns(self):
  import scripts.distilbert_experiment as ex
  with tempfile.TemporaryDirectory() as td:
   root=Path(td);tasks=[];pred=[{'true_label':0,'predicted_label':0,'raw_deceptive_score':.1,'review_id':'a','hotel':'h1','subgroup':'positive_truthful'}, {'true_label':1,'predicted_label':1,'raw_deceptive_score':.9,'review_id':'b','hotel':'h2','subgroup':'negative_deceptive'}]
   for track in ex.TRACKS:
    for i in range(1,6):
     d=root/track/f'fold{i}';d.mkdir(parents=True);(d/'predictions.csv').write_text('fixture');(d/'calibration.json').write_text('{}')
     tasks.append({'track':track,'fold':f'fold{i}','path':str(d),'existing':'complete','action':'skip'})
   with patch.object(ex,'safe_orchestration',return_value=tasks),patch.object(ex,'read_csv',return_value=pred),patch.object(ex,'compare_svm',return_value=(ex.metrics(pred),ex.metrics(pred))):
    result=ex.aggregate_report(root,root/'reports');again=ex.aggregate_report(root,root/'reports')
   self.assertEqual(set(result['tracks']),set(ex.TRACKS));self.assertEqual(result,again)
   self.assertTrue((root/'reports/comparison.md').is_file())
 def test_metrics_and_calibration_validation_only(self):
  rows=[{'true_label':0,'predicted_label':0,'raw_deceptive_score':.1},{'true_label':1,'predicted_label':1,'raw_deceptive_score':.9}]
  self.assertEqual(metrics(rows)['f1'],1.0)
  threshold_rows=[{**row,'threshold_predicted_label':0} for row in rows]
  self.assertEqual(metrics(threshold_rows)['f1'],0.0)
  self.assertEqual(metrics(threshold_rows)['roc_auc'],1.0)
  c=fit_calibrator([[2,0],[0,2]],[0,1]);self.assertEqual(c['fit_partition'],'validation')
  self.assertEqual(apply_temperature([[0,1]],c['temperature']).shape,(1,2))
  self.assertGreaterEqual(select_threshold([.1,.9],[0,1]),.9)
 def test_svm_comparison_matches_saved_schema_and_rejects_mismatch(self):
  with tempfile.TemporaryDirectory() as td:
   p=Path(td)/'b.csv'
   with p.open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames='track fold model feature review_id true_label predicted_label decision_score'.split())
    w.writeheader()
    w.writerow(dict(track='original_benchmark',fold='fold1',model='linear_svm_char',feature='char',
                    review_id='a',true_label=1,predicted_label=1,decision_score=.8))
   d=[dict(review_id='b',true_label=1,predicted_label=1,raw_deceptive_score=.9)]
   with self.assertRaises(ValueError):compare_svm(d,'original_benchmark','fold1',p)
   d[0]['review_id']='a'
   distil, svm=compare_svm(d,'original_benchmark','fold1',p)
   self.assertEqual(distil['f1'],1.0)
   self.assertEqual(svm['f1'],1.0)
 def test_independent_verifier_rejects_bad_checksum(self):
  with tempfile.TemporaryDirectory() as td:
   p=Path(td)/'bad.zip';p.write_bytes(b'bad')
   with self.assertRaises(AssertionError):verify(p,p,p)
 def test_predict_and_evaluate_fixture(self):
  class Tok:
   def __call__(self,text,**kwargs):return {'input_ids':__import__('torch').tensor([[1]])}
  class Model:
   def eval(self):return self
   def __call__(self,**kw):return type('O',(),{'logits':__import__('torch').tensor([[0.,2.]])})()
  rows=predict_partition([{'text':'private review','review_id':'x','hotel':'h','subgroup':'positive_deceptive','target':1}],Model(),Tok(),'cpu',8,'t','f','test')
  self.assertEqual(len(rows),1); self.assertNotIn('text',rows[0]); self.assertEqual(evaluate_groups(rows)['overall']['f1'],1.)
 def test_calibration_rejects_test_ids_and_records_provenance(self):
  validation=[{'review_id':'v1','true_label':0,'logit_truthful':2,'logit_deceptive':0},{'review_id':'v2','true_label':1,'logit_truthful':0,'logit_deceptive':2}]
  with self.assertRaises(ValueError):calibration_artifact(validation,{'v2'},'fold',{})
  result=calibration_artifact(validation,{'test'},'fold',{})
  self.assertEqual(result['fit_partition'],'validation');self.assertEqual(result['threshold_fit_partition'],'validation')
 def test_verifier_recomputes_locked_validation_threshold(self):
  from scripts.distilbert_experiment import write_predictions
  from scripts.verify_distilbert_artifacts import verify_validation
  fields=dict(track='original_benchmark',fold='fold1',partition='validation',hotel='hotel',subgroup='positive')
  predictions=[dict(fields,review_id='a',true_label='0',logit_truthful=2,logit_deceptive=0),
               dict(fields,review_id='b',true_label='1',logit_truthful=0,logit_deceptive=2)]
  cal=calibration_artifact(predictions,set(),'fold',{})
  for row in predictions:
   row['config_sha256']=cal['config_sha256']
  manifest=[dict(row,label=row['true_label']) for row in predictions]
  with tempfile.TemporaryDirectory() as td:
   path=Path(td)/'validation_predictions.csv'
   write_predictions(path,predictions)
   verify_validation(path,cal,manifest)
   with self.assertRaisesRegex(AssertionError,'threshold'):
    verify_validation(path,dict(cal,threshold=.2),manifest)
 def test_independent_verifier_rejects_corrupted_prediction_fixtures(self):
  from scripts.verify_distilbert_artifacts import verify,ROOT
  with open(ROOT/'artifacts/experiments/baselines/predictions.csv',encoding='utf8') as f:baseline=list(csv.DictReader(f))
  rows=[]
  for b in baseline:
   if b['model']!='linear_svm_char' or b['feature']!='char':continue
   score=1/(1+math.exp(-max(-30,min(30,float(b['decision_score'])))))
   z=math.log(score/(1-score))
   rows.append({'track':b['track'],'fold':b['fold'],'partition':'test','review_id':b['review_id'],'true_label':b['true_label'],'predicted_label':int(z>=0),'logit_truthful':0.,'logit_deceptive':z,'raw_deceptive_score':score,'checkpoint_revision':REVISION,'model':'distilbert/distilbert-base-uncased','config_sha256':'fixture'})
  def check(badrows,man=None,cal=None,met=None):
   with tempfile.TemporaryDirectory() as td:
    td=Path(td); pred=td/'pred.csv'
    with pred.open('w',newline='') as f:
     w=csv.DictWriter(f,fieldnames=list(badrows[0]));w.writeheader();w.writerows(badrows)
    return verify(ROOT/'data/raw/op_spam_v1.4.zip',man or ROOT/'artifacts/experiments/distilbert/splits/split_manifest.csv',ROOT/'artifacts/experiments/baselines/split_manifest.csv',pred,met,cal)
  from scripts.distilbert_experiment import metrics
  metrics_rows=[]
  for track in ('original_benchmark','hotel_group_kfold'):
   for fold in sorted({r['fold'] for r in rows if r['track']==track}):
    q=metrics([r for r in rows if r['track']==track and r['fold']==fold]);metrics_rows.append({'track':track,'fold':fold,**{k:(json.dumps(v) if isinstance(v,list) else str(v)) for k,v in q.items()}})
  with tempfile.TemporaryDirectory() as td:
   met=Path(td)/'metrics.csv'
   with met.open('w',newline='') as f:w=csv.DictWriter(f,fieldnames=list(metrics_rows[0]));w.writeheader();w.writerows(metrics_rows)
   self.assertTrue(check(rows,met=met)['passed'])
   damaged=[dict(r) for r in metrics_rows];damaged[0]['accuracy']='0'
   with met.open('w',newline='') as f:w=csv.DictWriter(f,fieldnames=list(damaged[0]));w.writeheader();w.writerows(damaged)
   with self.assertRaises(AssertionError):check(rows,met=met)
  mutants=[]
  mutants.append(rows[1:])
  mutants.append(rows+[rows[0]])
  x=[dict(r) for r in rows];x[0]['review_id']='unexpected.txt';mutants.append(x)
  x=[dict(r) for r in rows];x[0]['true_label']=str(1-int(x[0]['true_label']));mutants.append(x)
  x=[dict(r) for r in rows];x[0]['logit_deceptive']='nan';mutants.append(x)
  x=[dict(r) for r in rows];x[0]['raw_deceptive_score']='2';mutants.append(x)
  for mutant in mutants:
   with self.assertRaises(AssertionError):check(mutant)
  with tempfile.TemporaryDirectory() as td:
   m=Path(td)/'manifest.csv';src=ROOT/'artifacts/experiments/distilbert/splits/split_manifest.csv'
   with open(src,encoding='utf8') as f:mr=list(csv.DictReader(f))
   mr[0]['review_id']='unexpected.txt'
   with m.open('w',newline='') as f:w=csv.DictWriter(f,fieldnames=list(mr[0]));w.writeheader();w.writerows(mr)
   with self.assertRaises(AssertionError):check(rows,man=m)
  with tempfile.TemporaryDirectory() as td:
   cal=Path(td)/'cal.json'; testid=next(r['review_id'] for r in rows if r['track']=='original_benchmark')
   cal.write_text(json.dumps({'fit_partition':'validation','threshold_fit_partition':'validation','validation_review_ids':[testid],'checkpoint_revision':'12040accade4e8a0f71eabdb258fecc2e7e948be'}))
   with self.assertRaises(AssertionError):check(rows,cal=cal)

if __name__=='__main__':unittest.main()
