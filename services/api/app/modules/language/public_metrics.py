"""General read-speech metrics, separate from retail intent normalization."""
import random
import unicodedata
from collections import Counter


def normalize_text(value):
    value=unicodedata.normalize('NFC',value).casefold()
    return ' '.join(''.join(c if unicodedata.category(c)[0] in 'LMN' else ' ' for c in value).split())


def edit_distance(a,b):
    row=list(range(len(b)+1))
    for i,x in enumerate(a,1):
        result=[i]
        for j,y in enumerate(b,1):result.append(min(row[j]+1,result[-1]+1,row[j-1]+(x!=y)))
        row=result
    return row[-1]


def select_rows(rows,count,seed=31):
    if type(count) is not int or not 1<=count<=32:raise ValueError('Invalid sample count')
    indices=list(range(len(rows)));random.Random(seed).shuffle(indices)
    selected=[];seen_text=set();seen_speaker=set()
    for distinct in (True,False):
        for i in indices:
            row=rows[i];text=normalize_text(row['transcription'])
            if not text or row['fleurs_id'] in seen_text or (distinct and row['speaker_id'] in seen_speaker):continue
            selected.append(i);seen_text.add(row['fleurs_id']);seen_speaker.add(row['speaker_id'])
            if len(selected)==count:return selected
    raise ValueError('Insufficient distinct reference utterances')


def metrics(rows):
    c=Counter()
    for row in rows:
        ref=normalize_text(row['reference']);hyp=normalize_text(row['hypothesis'])
        if not ref:raise ValueError('Empty reference')
        c['samples']+=1;c['word_errors']+=edit_distance(ref.split(),hyp.split());c['words']+=len(ref.split())
        a,b=ref.replace(' ',''),hyp.replace(' ','')
        c['char_errors']+=edit_distance(a,b);c['chars']+=len(a)
        c['failures']+=int(row['failed']);c['language_correct']+=int(row['language_correct'])
    if not c['samples']:raise ValueError('No samples')
    return {**dict(c),'wer':c['word_errors']/c['words'],'cer_no_spaces':c['char_errors']/c['chars'],'language_accuracy':c['language_correct']/c['samples']}
