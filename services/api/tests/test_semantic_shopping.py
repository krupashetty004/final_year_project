from app.modules.shopping.discovery import Preferences,expand_query,rrf
from app.modules.shopping.retrieval_metrics import metrics

def test_opt_out_clears_preferences():
    assert Preferences(personalized=False,favorite_brands=['Example']).stored()['favorite_brands']==[]

def test_alias_and_rank_fusion():
    assert 'rice' in expand_query('akki')
    assert rrf([{'id':'a'},{'id':'b'}],[{'id':'b'}])[0][0]['id']=='b'

def test_metrics():
    r=metrics(['a','x'],{'a','b'},2)
    assert r['precision_at_k']==.5 and r['recall_at_k']==.5
