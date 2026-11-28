import pytest
from app.modules.language.public_metrics import normalize_text, edit_distance, select_rows, metrics


def test_unicode_normalization():
    assert normalize_text('HELLO, World!')=='hello world'
    assert normalize_text('ಕನ್ನಡ, తెలుగు! हिन्दी')=='ಕನ್ನಡ తెలుగు हिन्दी'
    assert normalize_text('cafe\u0301')=='café'


def test_distance():
    assert edit_distance('abc','ax')==2
    assert edit_distance([],['x'])==1


def test_sample_deterministic_and_diverse():
    rows=[dict(transcription=str(i),speaker_id=i//3,fleurs_id=i) for i in range(12)]
    a=select_rows(rows,4)
    assert a==select_rows(rows,4) and len({rows[i]['speaker_id'] for i in a})==4
    assert len(set(select_rows(rows,8)))==8


def test_insufficient():
    with pytest.raises(ValueError):select_rows([dict(transcription='x',speaker_id=1,fleurs_id=1)],2)


def test_metrics_counts_failures():
    rows=[dict(reference='one two',hypothesis='one',failed=False,language_correct=True),dict(reference='a b',hypothesis='',failed=True,language_correct=False)]
    r=metrics(rows);assert r['wer']==.75 and r['cer_no_spaces']==.625 and r['failures']==1 and r['language_accuracy']==.5


def test_empty():
    with pytest.raises(ValueError):metrics([])
