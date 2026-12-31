from fastapi.testclient import TestClient
import app
client=TestClient(app.app)
def test_default_discovery_excludes_art(monkeypatch):
 calls=[]
 def fake(pid,q,limit,page,event_id=''):
  calls.append(pid)
  return ([{'id':pid+':1','title':'JFK motorcade Dealey Plaza Dallas 1963','source_url':'https://example.org/'+pid,'provider':pid}],False)
 monkeypatch.setattr(app,'search_provider',fake)
 r=client.get('/api/discover',params={'q':'JFK motorcade','event_id':'jfk'})
 assert r.status_code==200,r.text
 assert r.json()['provider']=='smart'
 assert set(calls)==set(app.SMART_PROVIDERS)
 assert 'aic' not in calls and 'cleveland' not in calls
 assert r.json()['original_downloads']==0
def test_manual_all_includes_art(monkeypatch):
 calls=[]
 def fake(pid,q,limit,page,event_id=''):
  calls.append(pid)
  return ([],False)
 monkeypatch.setattr(app,'search_provider',fake)
 r=client.get('/api/discover',params={'q':'JFK motorcade','provider':'all'})
 assert r.status_code==200
 assert 'aic' in calls and 'cleveland' in calls
def test_default_filters_irrelevant(monkeypatch):
 def fake(pid,q,limit,page,event_id=''):
  return ([{'id':pid+':1','title':'Untitled abstract sculpture','source_url':'https://example.org/'+pid,'provider':pid}],False)
 monkeypatch.setattr(app,'search_provider',fake)
 r=client.get('/api/discover',params={'q':'JFK motorcade'})
 assert r.status_code==200
 assert r.json()['results']==[]
 assert r.json()['excluded_low_relevance']==len(app.SMART_PROVIDERS)
