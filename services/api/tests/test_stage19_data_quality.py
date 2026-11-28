from app.modules.forecasting.data_quality import audit_sales

def test_audit_counts_and_utc():
    inv=[{'store_id':'s','product_id':p,'unit_type':'kg'} for p in ('a','b')]
    row={'store_id':'s','product_id':'a','unit_type':'kg','quantity':'1.25','unit_selling_price_paise':100,'sold_at_utc':'2026-01-01T23:00:00+00:00'}
    rows=[row,{**row,'sold_at_utc':'2026-01-04T01:00:00+02:00','unit_selling_price_paise':120}]
    r=audit_sales(rows,inv)
    assert r['observed_series']==1 and r['listings_without_sales']==1 and r['series_with_price_variation']==1
    assert r['missing_days_within_observed_span']==1 and not r['invalid_rows']

def test_audit_rejects_bad_records_without_revealing_ids():
    inv=[{'store_id':'s','product_id':'a','unit_type':'kg'}]
    row={'store_id':'s','product_id':'a','unit_type':'kg','quantity':'1','unit_selling_price_paise':100,'sold_at_utc':'2026-01-01T00:00:00+00:00'}
    r=audit_sales([{**row,'product_id':'secret'},{**row,'unit_type':'pcs'},{**row,'quantity':'NaN'},{**row,'sold_at_utc':'2026-01-01'},{**row,'unit_selling_price_paise':1.5}],inv)
    assert r['invalid_rows']=={'missing_listing':1,'unit_mismatch':1,'invalid_observation':3}
    assert 'secret' not in str(r)
