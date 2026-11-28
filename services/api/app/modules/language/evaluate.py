"""Evaluate real consented/licensed audio from a JSONL manifest, never synthetic claims.

Each row: {"audio":"relative/path.wav","language":"kn","transcript":"...",
 "items":[{"product":"rice","quantity":"2","unit":"kg"}],"source":"...",
 "license_or_consent":"...", "speaker_id":"pseudonym","split":"test"}
Run from services/api: python -m app.modules.language.evaluate manifest.jsonl --model-dir ... --output metrics.json
"""
import argparse,json,time,unicodedata
from collections import Counter,defaultdict
from decimal import Decimal
from pathlib import Path
from .speech import transcribe,SpeechError,MAX_BYTES
from .intent import parse,normalize
from .field_manifest import validate_manifest,component_counts

def distance(a,b):
    row=list(range(len(b)+1))
    for i,x in enumerate(a,1):
        nextrow=[i]
        for j,y in enumerate(b,1):nextrow.append(min(row[j]+1,nextrow[-1]+1,row[j-1]+int(x!=y)))
        row=nextrow
    return row[-1]

def norm(s):
    return ' '.join(''.join(c if c.isalnum() or unicodedata.category(c).startswith('M') or c=='.' else ' ' for c in normalize(s)).split())

def entities(items):
    return Counter((i['product'],str(Decimal(str(i['quantity'])).normalize()),i['unit']) for i in items)

def evaluate(manifest,model_dir):
    groups=defaultdict(Counter)
    rows=[json.loads(line) for line in manifest.read_text(encoding='utf-8').splitlines() if line.strip()]
    for r,path in validate_manifest(rows,manifest.parent,MAX_BYTES):
        expected=entities(r['items']);ref=norm(r['transcript'])
        if not ref:raise ValueError('Empty reference')
        start=time.perf_counter()
        try:
            result=transcribe(path.read_bytes(),model_dir,'auto');hyp=norm(result['text'])
            intent=parse(result['text'],r['language']);pred=entities([x.model_dump() for x in intent.items]) if not intent.clarification else Counter()
            lang_ok=int(result['language']==r['language']);failed=0
        except (SpeechError,ValueError):hyp='';pred=Counter();lang_ok=0;failed=1
        elapsed=time.perf_counter()-start
        for group in ('all',r['language'],'code_mixed' if r.get('code_mixed') else 'single_language'):
            c=groups[group];c['samples']+=1;c['word_errors']+=distance(ref.split(),hyp.split());c['words']+=len(ref.split())
            c['char_errors']+=distance(list(ref),list(hyp));c['chars']+=len(ref);c['exact_intent']+=int(pred==expected and not failed)
            c['tp']+=sum((pred&expected).values());c['predicted']+=sum(pred.values());c['expected']+=sum(expected.values())
            components=component_counts(expected,pred)
            for key in ('product_tp','quantity_correct','unit_correct'):c[key]+=components[key]
            c['language_correct']+=lang_ok;c['failures']+=failed;c['seconds']+=elapsed
    if not groups:raise ValueError('No test rows; no metrics produced')
    return {g:{'samples':c['samples'],'wer':c['word_errors']/c['words'],'cer':c['char_errors']/c['chars'],
        'intent_exact_match':c['exact_intent']/c['samples'],'entity_f1':2*c['tp']/max(1,c['predicted']+c['expected']),
        'product_entity_f1':2*c['product_tp']/max(1,c['predicted']+c['expected']),
        'quantity_accuracy':c['quantity_correct']/c['expected'] if c['expected'] else None,
        'unit_accuracy':c['unit_correct']/c['expected'] if c['expected'] else None,
        'language_accuracy':c['language_correct']/c['samples'],'failures':c['failures'],'mean_latency_s':c['seconds']/c['samples']} for g,c in groups.items()}

def main():
    p=argparse.ArgumentParser();p.add_argument('manifest',type=Path);p.add_argument('--model-dir',required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(json.dumps({'model_directory_name':Path(a.model_dir).name,'metrics':evaluate(a.manifest,a.model_dir)},indent=2),encoding='utf-8')
if __name__=='__main__':main()
