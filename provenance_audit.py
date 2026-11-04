"""Read-only audit of Visual Archive JSON records; does not modify originals."""
import json,sys
from pathlib import Path

def audit(path):
 data=json.loads(Path(path).read_text(encoding='utf-8'))
 results={'file':str(path),'root_type':type(data).__name__,'record_count':0,'missing_source':0,'missing_rights':0,'missing_title':0,'sampled':False}
 if isinstance(data,list): rows=data
 elif isinstance(data,dict):
  rows=next((v for k,v in data.items() if isinstance(v,list) and k in ('items','assets','records','images')),[])
 else: rows=[]
 results['record_count']=len(rows)
 for item in rows:
  if not isinstance(item,dict):continue
  if not any(item.get(k) for k in ('source','source_url','source_id','provider','url')):results['missing_source']+=1
  if not any(item.get(k) for k in ('rights','license','rights_statement')):results['missing_rights']+=1
  if not any(item.get(k) for k in ('title','name','caption')):results['missing_title']+=1
 return results
if __name__=='__main__':
 p=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).parent/'data'/'archive_map.json'
 print(json.dumps(audit(p),indent=2))
