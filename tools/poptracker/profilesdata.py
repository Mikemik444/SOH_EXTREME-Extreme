from pathlib import Path
import json
d=Path(__file__).resolve().parent
def lua(v):
 if isinstance(v,dict):return '{'+',\n'.join('['+lua(k)+']='+lua(x) for k,x in v.items())+'}'
 if isinstance(v,list):return '{'+','.join(map(lua,v))+'}'
 return json.dumps(v,ensure_ascii=False)
import sys
datasets=[]
for source in sys.argv[1:]:
 datasets.append(json.loads(Path(source).read_text()))
(d/'profiles.lua').write_text('SOH_PROFILES='+lua(datasets)+'\n')
