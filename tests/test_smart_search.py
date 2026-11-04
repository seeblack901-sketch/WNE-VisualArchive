from fastapi.testclient import TestClient
import app
client=TestClient(app.app)
def test_historical_provider_policy():
 r=client.get('/api/collections/scout/policy/jfk/1963-11-22')
 assert r.status_code==200
 assert set(r.json()['default_providers'])=={'loc','commons','internetarchive'}
 assert 'aic' in r.json()['excluded_by_default']
def test_art_query_opt_in():
 r=client.get('/api/collections/scout/policy/jfk/journalists-artists',params={'q':'painting of Kennedy'})
 assert r.status_code==200
 assert 'aic' in r.json()['default_providers']
def test_contextual_ranking():
 a={'title':'Kennedy motorcade in Dealey Plaza, Dallas, November 22 1963','id':'loc:1'}
 b={'title':'Kennedy abstract portrait painting','id':'aic:1'}
 assert app.relevance(a,'JFK assassination motorcade','jfk','1963-11-22')['score']>app.relevance(b,'JFK assassination motorcade','jfk','1963-11-22')['score']
def test_smart_search_no_art_or_download(monkeypatch):
 called=[]
 def fake(pid,q,limit,page):
  called.append(pid)
  return ([{'id':pid+':1','title':'Dealey Plaza JFK motorcade 1963','source_url':'https://example.org/'+pid,'preview_url':'','provider':pid}],False)
 monkeypatch.setattr(app,'search_provider',fake)
 r=client.post('/api/collections/scout/smart',json={'event_id':'jfk','collection_id':'1963-11-22','query':'JFK motorcade'})
 assert r.status_code==200,r.text
 data=r.json()
 assert set(called)=={'loc','commons','internetarchive'}
 assert data['original_downloads']==0
 assert all(x['authenticity_lane']=='unverified' for x in data['results'])
 assert data['results'][0]['relevance']['method'].startswith('contextual lexical')
def test_smart_search_invalid_collection():
 r=client.post('/api/collections/scout/smart',json={'event_id':'jfk','collection_id':'bad','query':'JFK motorcade'})
 assert r.status_code==400
