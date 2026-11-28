"""Bounded external human read-speech pilot; no retail labels or training."""
import argparse,hashlib,json,os,time
from pathlib import Path
from huggingface_hub import hf_hub_download
import pyarrow.parquet as pq
from app.modules.language.public_metrics import select_rows,metrics

DATASET='mteb/sib-fleurs-multilingual-mini'
REVISION='186b61175fbd77059f769b6bf1110d449a2ff311'
LANGUAGES={'en':'eng_Latn','hi':'hin_Deva','kn':'kan_Knda','te':'tel_Telu'}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work-dir',type=Path,required=True)
    p.add_argument('--model-dir',type=Path,required=True)
    p.add_argument('--count',type=int,default=8)
    p.add_argument('--checkpoint',choices=('tiny','small'),default='tiny')
    a=p.parse_args();root=a.work_dir.resolve();root.mkdir(parents=True,exist_ok=True)
    model=a.model_dir.resolve()
    provenance=json.loads((model.parent/('model-'+a.checkpoint+'.json')).read_text())
    if provenance['model']!='Systran/faster-whisper-'+a.checkpoint:raise ValueError('Unexpected model identity')
    from app.verify_speech_model import REVISION as MODEL_REVISION
    revision=provenance['revision']
    if len(revision)!=40 or any(c not in '0123456789abcdef' for c in revision) or (a.checkpoint=='tiny' and revision!=MODEL_REVISION):raise ValueError('Unexpected model revision')
    # Only 4 small immutable public parquet shards, no source audio published.
    files={lang:Path(hf_hub_download(DATASET,config+'/train-00000-of-00001.parquet',repo_type='dataset',revision=REVISION,token=False,cache_dir=root/'hf-cache')) for lang,config in LANGUAGES.items()}
    os.environ['HF_HUB_OFFLINE']='1';os.environ['TRANSFORMERS_OFFLINE']='1'
    from app.modules.language.speech import load_model,transcribe,SpeechError
    load_model(str(model))
    groups={m:[] for m in ('auto','explicit')}
    report={'scope':'External human read-speech pilot; derived MTEB train split not official FLEURS test split, never used for project training. Pretraining overlap unknown. Not retail intent, handwriting or SKU evidence.',
       'source':DATASET,'dataset_revision':REVISION,'upstream':['https://huggingface.co/datasets/google/fleurs','https://huggingface.co/datasets/WueNLP/sib-fleurs'],
       'license':'Upstream FLEURS CC-BY-4.0; SIB-FLEURS CC-BY-SA-4.0. No audio or transcript redistribution.',
       'model':provenance['model'],'model_revision':provenance['revision'],'selection_seed':31,'languages':{}}
    with (model/'model.bin').open('rb') as f:report['weights_sha256']=hashlib.file_digest(f,'sha256').hexdigest()
    for lang,path in files.items():
        table=pq.read_table(path,columns=['audio','transcription','speaker_id','fleurs_id'])
        data=table.to_pylist();indices=select_rows(data,a.count)
        selected=[];by_mode={m:[] for m in groups}
        for i in indices:
            row=data[i];audio=row['audio']['bytes']
            if not audio:raise ValueError('Missing audio bytes')
            selected.append({'row_index':i,'audio_sha256':hashlib.sha256(audio).hexdigest(),'fleurs_id':row['fleurs_id']})
            for mode in groups:
                start=time.monotonic()
                try:
                    result=transcribe(audio,str(model),'auto' if mode=='auto' else lang)
                    hyp=result['text'];ok=result['language']==lang;failed=False
                    assert result['requires_review']
                except SpeechError as exc:
                    if exc.status not in (413,415,422):raise
                    hyp='';ok=False;failed=True
                obs={'reference':row['transcription'],'hypothesis':hyp,'failed':failed,'language_correct':ok,'seconds':time.monotonic()-start}
                by_mode[mode].append(obs);groups[mode].append(obs)
        with path.open('rb') as f:digest=hashlib.file_digest(f,'sha256').hexdigest()
        report['languages'][lang]={'config':LANGUAGES[lang],'source_split':'train','parquet_sha256':digest,'unique_speakers':len({data[i]['speaker_id'] for i in indices}),'sample_ids':selected,
          'metrics':{m:{**metrics(v),'mean_latency_s':sum(x['seconds'] for x in v)/len(v)} for m,v in by_mode.items()}}
    report['all']={m:{**metrics(v),'mean_latency_s':sum(x['seconds'] for x in v)/len(v)} for m,v in groups.items()}
    (root/'public-speech-report.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print('PUBLIC_SPEECH_REPORT '+json.dumps(report,ensure_ascii=False))
if __name__=='__main__':main()
