"""Explicit pinned local Whisper CPU inference using generated speech, not a human accuracy dataset."""
import argparse
import hashlib
import json
import os
import subprocess
from pathlib import Path
from huggingface_hub import snapshot_download

MODEL='Systran/faster-whisper-tiny'
REVISION='d90ca5fe260221311c53c58e660288d3deb8d356'
CASES=[
 ('en','en','two kilograms rice',[{'product':'rice','quantity':'2','unit':'kg'}]),
 ('hi','hi','दो किलो चावल',[{'product':'rice','quantity':'2','unit':'kg'}]),
 ('kn','kn','ಎರಡು ಕೆಜಿ ಅಕ್ಕಿ',[{'product':'rice','quantity':'2','unit':'kg'}]),
 ('te','te','రెండు కిలో బియ్యం',[{'product':'rice','quantity':'2','unit':'kg'}]),
 ('mixed','en','eradu kg rice matte one litre oil beku',[{'product':'rice','quantity':'2','unit':'kg'},{'product':'oil','quantity':'1','unit':'l'}])]
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work-dir',required=True,type=Path)
    p.add_argument('--acquire',action='store_true')
    a=p.parse_args()
    root=a.work_dir.resolve()
    root.mkdir(parents=True,exist_ok=True)
    model=root/'whisper-tiny'
    if a.acquire:
        if model.exists():raise SystemExit('Use a fresh directory for acquisition')
        snapshot_download(repo_id=MODEL,revision=REVISION,local_dir=model,token=False,
          allow_patterns=['config.json','model.bin','tokenizer.json','vocabulary.txt','README.md'])
        print('Acquired pinned public model:',MODEL,REVISION)
        return
    os.environ['HF_HUB_OFFLINE']='1'
    os.environ['TRANSFORMERS_OFFLINE']='1'
    from app.modules.language.speech import load_model,transcribe,SpeechError
    from app.modules.language.evaluate import evaluate
    from app.modules.language.intent import parse
    from time import monotonic
    load_model(str(model))
    rows=[];observations=[]
    for i,(group,language,reference,items) in enumerate(CASES):
        wav=root/f'fixture-{i}.wav'
        subprocess.run(['espeak-ng','-v',language,'-s','140','-w',str(wav),reference],check=True,timeout=20)
        start=monotonic()
        try:
            result=transcribe(wav.read_bytes(),str(model),language)
            parsed=parse(result['text'],language)
            observations.append({'group':group,'transcript':result['text'],'requires_review':result['requires_review'],
                'structured_intent':parsed.model_dump(mode='json'),'latency_s':round(monotonic()-start,4)})
            assert result['requires_review']
        except SpeechError as exc:
            if exc.status!=422:raise
            observations.append({'group':group,'failure':exc.message,'latency_s':round(monotonic()-start,4)})
        rows.append({'audio':wav.name,'language':language,'transcript':reference,'items':items,
          'source':'eSpeak NG generated fixture','license_or_consent':'synthetic audio generated from project-authored text; no human speaker',
          'speaker_id':'synthetic-'+language,'split':'test','code_mixed':group=='mixed'})
    manifest=root/'synthetic-manifest.jsonl'
    manifest.write_text('\n'.join(json.dumps(r,ensure_ascii=False) for r in rows)+'\n',encoding='utf-8')
    assert any(o['group']=='en' and o.get('transcript') for o in observations),'English smoke produced no transcript'
    with (model/'model.bin').open('rb') as f:fingerprint=hashlib.file_digest(f,'sha256').hexdigest()
    report={'scope':'Synthetic eSpeak NG integration fixture; not human-speaker accuracy evidence',
      'model':MODEL,'revision':REVISION,'weights_sha256':fingerprint,'observations':observations,
      'metrics_auto_language':evaluate(manifest,str(model))}
    (root/'speech-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Executed actual multilingual Whisper CPU inference with synthetic audio. No human accuracy claim.')
    print(json.dumps(report,ensure_ascii=False))
if __name__=='__main__':main()
