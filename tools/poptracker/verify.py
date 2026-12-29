"""Validate the compiled PopTracker files and marker hit boxes."""
import json, re, sys, zipfile
from pathlib import Path

def verify(path):
 with zipfile.ZipFile(path) as z:
  names=z.namelist()
  assert len(set(names))==len(names) and not z.testzip()
  for f in names:
   if f.endswith('.json'):json.loads(z.read(f))
  assert json.loads(z.read('manifest.json'))['package_uid']=='soh_extreme'
  items=json.loads(z.read('items/atlas.json'))
  keys={r['codes'] for r in items}
  assert len(keys)==len(items)
  buttons=re.findall(r'^\["(\w+)"\]=\{.*?,"([^"]+)","([^"]+)"\}',z.read("scripts/buttons.lua").decode(),re.M)
  codes={k for k,_,_ in buttons}
  assert len(codes)==len(buttons) and not codes.intersection(keys)
  assert all(on in names and off in names for _,on,off in buttons)
  assert set("cWorld cAge cScope cGroup cBack cForward cPrev cNext planShow planLoose planZoom planFollow panLeft panUp panDown panRight".split())<=codes
  keys.update(codes)
  for i in items:
   for k in ['img','disabled_img']:
    if i.get(k):assert i[k] in names,i[k]
  layout=json.loads(z.read('layouts/atlas.json'))['tracker_default']
  tabs=layout['content'][1]['tabs']
  assert [t['title'] for t in tabs[:3]]==['Map','Area maps','Locations']
  canvas=tabs[0]['content']['content'][0]
  rects=[]
  for el in canvas['content']:
   code=el['item']
   assert code in keys
   if code=='worldMap':continue
   x,y=el['canvas_left'],el['canvas_top']
   r,b=x+el['width'],y+el['height']
   assert 0<=x<r<=860 and 0<=y<b<=530,code
   for ax,ay,ar,ab,other in rects:
    assert x>=ar or ax>=r or y>=ab or ay>=b,(other,code)
   rects.append((x,y,r,b,code))
  pins=z.read("scripts/pins.lua").decode()
  body=pins.split("PINS={",1)[1].split("}",1)[0]
  ids=re.findall(r"\[(\d+)\]=(\d+)",body)
  assert len(ids)==len(set(x for x,y in ids))
  assert all(1<=int(y)//128<=35 for _,y in ids)
  assert len(ids)==len(re.findall(rb'\[\d+\]=',z.read('scripts/locations.lua')))
  assert len([k for k in keys if k.startswith('pin')])==35
  assert len([k for k in keys if k.startswith('spot')])==75
  regional=tabs[1]['content']['content'][0]['content'][2]
  cells=regional['content'][1:]
  assert len(cells)==860 and regional['content'][0]['item']=='planBase'
  for j,c in enumerate(cells):
   assert c['item']=='mapcell'+str(j+1)
   assert (c['canvas_left'],c['canvas_top'],c['width'],c['height'])==(j%43*20,j//43*20,20,20)
  assert all('region'+str(i) in keys for i in range(36))
  assert all(f'images/plans/p{i}_{zoom}.png' in names for i in range(1,35) for zoom in range(10))
  assert all(f'images/local{tone}{s}_{n}.png' in names for tone in ('go','wait','stop','done') for s in range(2) for n in range(1,52))
  survey=re.findall(rb'\[(\d+)\]=(\d+)',z.read('scripts/survey.lua'))
  assert survey and len(set(k for k,_ in survey))==len(survey)
  pins_by_id=dict(ids)
  for key,value in survey:
   n=int(value)
   assert int(pins_by_id[key.decode()])//128<=34
   assert 0<=n%1000<860 and 0<=n//1000%1000<400 and 1<=n//1000000%10<=4
  print(len(survey),"mapped IDs, 34 area maps with 9 zoom views each")
  print(Path(path).name,len(ids),"check IDs, 110 markers, no overlaps")
if __name__=='__main__':
 for arg in sys.argv[1:]:verify(arg)
