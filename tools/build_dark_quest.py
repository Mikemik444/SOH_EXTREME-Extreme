"""Regenerate the Dark World graph from this checkout and Archipelago's local MQ tables.

Run from the repository root and pass the path to worlds/oot/data/mqu.json.
The outputs contain check IDs and logic. The game reads geometry changes locally.
"""
import argparse
from collections import Counter
import hashlib
import json
import re
from pathlib import Path
w=Path(__file__).resolve().parents[1]
r=Path("soh/Enhancements/randomizer")
d=Path("soh/Network/Archipelago")
ap=Path("archipelago/soh_extreme")
def read(path):
    return (w/path).read_text(encoding="utf-8-sig")
def save(path,text):
    (w/path).write_text(text,encoding="utf-8",newline="\n")
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("layout",type=Path)
layout=parser.parse_args().layout


D=r/'location_access/dungeons'
scenes='deku_tree dodongos_cavern jabujabus_belly forest_temple fire_temple water_temple spirit_temple shadow_temple bottom_of_the_well ice_cavern gerudo_training_ground'.split()
def blocks(t,sub):
 for b in re.finditer(r'\b('+sub+r')\s*\(',t):
  par=1
  for i in range(b.end(),len(t)):
   if t[i]=='(':par+=1
   if t[i]==')':par-=1
   if par==0:break
  yield b[1],t[b.end():i].strip()
g={};first={};entry_conditions={}
for i,f in enumerate(scenes):
 t=re.sub(r'//[^\n]*|/\*.*?\*/','',read(D/(f+'.cpp')),flags=re.S)
 t=' '.join(t.split())
 # Keep the actual entryway predicate. The first MQ node is on the far
 # side of the crawlspace / projectile barrier / underwater passage.
 entry = re.split(r'areaTable\[(?=RR_)',t)[1]
 assert entry.split(']')[0].endswith('_ENTRYWAY'), f
 for _,row in blocks(entry,'ENTRANCE'):
  key,_,condition=row.partition(',')
  if '_MQ_' not in key:continue
  first.setdefault(i,[]).append(key.strip())
  condition,count=re.subn(r'ctx->GetDungeon\([\w:]+\)->IsMQ\(\)','true',condition)
  assert count==1,(f,row)
  entry_conditions[i]=condition.strip()
 assert len(first.get(i,()))==1,f
 for b in re.split(r'areaTable\[(?=RR_)',t)[1:]:
  room=b.split(']')[0]
  if '_MQ_' not in room and 'MQ' not in room:continue
  rules=[]
  for typ,row in blocks(b,'LOCATION|ENTRANCE|EVENT_ACCESS'):
   name,_,cond=row.partition(',')
   rules.append((typ[0]+('v' if typ=='EVENT_ACCESS' else ''),name.strip(),cond.strip()))
  g[room]=(i,rules)
allr=[(k,t,n,c) for k,(i,rows) in g.items() for t,n,c in rows]

files=[r/'location_list.cpp',*(p.relative_to(w) for p in (w/r).glob('Shuffle*.cpp'))]
rc={}
for file in files:
 for line in read(file).splitlines():
  if 'RCQUEST_MQ' not in line or 'SCENE_INSIDE_GANONS_CASTLE' in line:continue
  m=re.search(r'locationTable\[(RC_\w+)\].*Location::(\w+)\(.+?SCENE_(\w+).*?"(.+?)"',line)
  if m:
   rct=re.search(r'RCTYPE_(\w+)',line)
   rc[m[1]]=(rct[1] if rct else m[2],m[3],m[4])
ids={n for k,t,n,c in allr if t=='L'}
dest={n for n in rc if n in ids}

def addr(k):
 return 310_000_000+int(hashlib.sha256(k.encode()).hexdigest()[:7],16)%9_000_000
assert len({addr(n) for n in rc})==len(rc)
if __name__=='__main__':
 save(d/'DarkQuestMap.inc','// Generated from the quest-specific native RandomizerCheck names.\n'+''.join('    { static_cast<int>(%s), %dLL },\n'%(n,addr(n)) for n in sorted(rc)))

def node(op,*args):
 if op=='GetTrickOption':return False
 if op in ('CanRecoilHover','CanRecoilHoverFromObject','BunnyHovers','CanMiddairGroundJump'):return False
 if op in ('&&','||'):
  if op=='&&' and False in args:return False
  if op=='||' and True in args:return True
  if type(args[0])==bool:return args[1]
  if type(args[1])==bool:return args[0]
 if op=='!' and type(args[0])==bool:return not args[0]
 if op=='?' and type(args[0])==bool:return args[1] if args[0] else args[2]
 return (op,*args)
def parse(s):
 t=s.replace('(bool)','').replace('logic->','').replace('ctx->','')
 t=re.sub(r'\[\]\s*(?:\(\))?\s*\{\s*return\s*','(',t)
 t=re.sub(r';\s*}',')',t)
 t=re.sub(r'GetOption\(\w+\).Is\((\w+)\)',r'GetOption(\1)',t)
 t=t.replace('true','True').replace('false','False')
 tokens=re.findall(r'\w+|&&|\|\||<=|>=|==|!=|[^\s]',t)+['END']
 i=0
 def accept(tok):
  nonlocal i
  if tokens[i]==tok:i+=1; return True
  return False
 def need(tok):
  assert accept(tok),(s,tokens[max(0,i-3):i+5],tok)
 def take():
  nonlocal i
  word=tokens[i];i+=1;return word
 def expr(bp=0):
  if accept('('):
   value=expr();need(')')
  elif accept('!'):value=node('!',expr(5))
  else:
   name=take()
   if accept('('):
    args=[]
    if not accept(')'):
     args.append(expr())
     while accept(','):args.append(expr())
     need(')')
    value=node(name,*args)
   elif name in ('IsAdult','IsChild'):value=node(name)
   elif name in ('True','False'):value=name=='True'
   elif name.isdigit():value=int(name)
   else:value=name
  while (power:={'?':1,'||':2,'&&':3,'>':4,'>=':4,'<':4,'<=':4,'==':4,'!=':4}.get(tokens[i],0))>bp:
   op=take()
   if op=='?':
    yes=expr();need(':');value=node(op,value,yes,expr())
   else:value=node(op,value,expr(power))
  return value
 out=expr()
 need('END')
 return out
def compile_graph():
 roots=[first[i][0] for i in range(11)]
 data={}
 for room,(idx,rows) in g.items():
  entries=[]
  for typ,name,cond in rows:
   x=parse(cond)
   if x is not False:entries.append((typ,name,x))
  data[room]=(idx,entries)
 return roots,data
def output():
 roots,data=compile_graph()
 text='"""Generated by tools/build_dark_quest.py from the SoH MQ room rules and native actors."""\n'
 text+='ROOTS = '+repr(roots)+'\n'
 text+='ENTRY_RULES = '+repr(tuple(parse(entry_conditions[i]) for i in range(len(roots))))+'\nCHECKS = {\n'
 for n in sorted(rc):
  ty,sc,label=rc[n]
  idx=next(g[k][0] for k,t,v,c in allr if t=='L' and v==n)
  text+=f'    {n!r}: {(addr(n),idx,ty,label)!r},\n'
 text+='}\nGRAPH = {\n'
 for k,(idx,entries) in data.items():
  text+=f'    {k!r}: ({idx}, [\n'
  for term in entries:text+=f'        {term!r},\n'
  text+='    ]),\n'
 text+='}\n'
 save(ap/'QuestGraph.py',text)

data=json.loads(layout.read_text(encoding='utf-8'))
switches={}
for scene in data:
 s=scene['Id']
 if s>=10 and s!=11:continue
 acts=[(rm['Id'],tuple(int(v,16) for v in row.split())) for rm in scene['Rooms'] for row in rm['Actors']]
 sw=[(room,v[0],v[-1]>>8&63,v[-1]&255) for room,v in acts if v[0] in (0x12A,0xe6)]
 switches[s]=sw
 doors=[(int(row[:2],16),int(row[5:7],16),int(row[-4:],16)&63)for row in scene['TActors'] if int(row.split()[2],16)==0x2e and (int(row[-4:],16)>>6)&15 in (2,7)]

def extras():
 lst=read(r/'location_list.cpp')
 chest_flags={m[1]:int(m[2],16) for m in re.finditer(r'locationTable\[(RC_\w+)\].*?Location::Chest\(.*?SCENE_\w+,\s*-?\d+,\s*(0x\w+),',lst) if m[1] in rc}
 # Native object checks use the actor's X/Z spawn coordinates.
 positions={}
 for source in sorted((w/r).glob('Shuffle*.cpp')):
  for match in re.finditer(r'locationTable\[(RC_\w+)\].*?RCQUEST_MQ,.*?TWO_ACTOR_PARAMS\((-?\d+),\s*(-?\d+)\)',source.read_text(encoding='utf-8-sig')):
   if match[1] in rc:positions[match[1]]=(int(match[2])&65535,int(match[3])&65535)
 rows=[]
 edges={}
 room_map={}
 chest_switches={}
 swlist={}
 for scene in data:
  s=scene['Id']
  if s not in switches:continue
  sw=switches[s]
  idx=10 if s==11 else s
  flags={v[2] for v in sw}
  for j,(rm,actor,fl,param) in enumerate(sw):
   code=330000000+s*1000+j
   effect=420000000+s*64+fl
   swlist[code]=(idx,rm,fl,actor,param)
   rows.append('    { %d, %d, %d, %d, 0, 0, 0, %dLL, 0, %dLL, %d, -1, 0, 0 },'%(s,rm,actor,param,code,effect,fl))
  doors=[]
  for t in scene['TActors']:
   v=[int(w,16) for w in t.split()]
   a,b=v[0]>>8,v[1]>>8
   if a==b or 255 in (a,b): continue
   fl=v[-1]&63
   gate=fl if v[2]==0x2e and (v[-1]>>6)&15 in (2,7) and fl in flags else None
   locked=(v[2]==0x2e and ((v[-1]>>6)&15)==11) or (v[2]==9 and ((v[-1]>>7)&7)==1)
   boss=v[2]==0x2e and ((v[-1]>>6)&15)==5
   doors.append((a,b,gate,int(locked),boss))
  edges[idx]=doors
  coords={}
  for room in scene['Rooms']:
   for row in room['Actors']:
    words=row.split()
    coords.setdefault((int(words[1],16),int(words[3],16)),set()).add(room['Id'])
  for n,pos in positions.items():
   if len(coords.get(pos,()))==1 and any(v==n and g[k][0]==idx for k,t,v,c in allr if t=='L'):
    room_map[n]=next(iter(coords[pos]))
  # En_Box reads rot.z for SWITCH_FLAG_FALL_BIG, FALL_SMALL and SWITCH_FLAG_BIG.
  # Other switches are puzzle events, not independently shuffled receipts.
  for rm in scene['Rooms']:
   for row in rm['Actors']:
    actor,*_,flag,params=(int(x,16) for x in row.split())
    if actor!=10 or params>>12 not in (3,8,11) or flag not in flags:continue
    keys=[n for n,bit in chest_flags.items() if bit==(params&31) and
          any(v==n and g[k][0]==idx for k,t,v,c in allr if t=='L')]
    assert len(keys)==1,(s,row,keys)
    chest_switches[keys[0]]=flag
  flags_to_room={int(row[-4:],16)&31:rm['Id'] for rm in scene['Rooms'] for row in rm['Actors'] if row[:4]=='000A'}
  for n,flag in chest_flags.items():
   if any(v==n and g[k][0]==idx for k,t,v,c in allr if t=='L') and flag in flags_to_room:
    room_map[n]=flags_to_room[flag]
 save(d/'DarkSwitchMap.inc','// Generated by tools/build_dark_quest.py. Match by room, actor, flag and subtype.\n'+'\n'.join(rows)+'\n')
 output()
 p=ap/'QuestGraph.py'
 extra='\nSWITCHES = {\n'+''.join(f'    {k}: {v!r},\n' for k,v in swlist.items())+'}\n'
 extra+='DOORS = {\n'+''.join(f'    {k}: {v!r},\n'for k,v in edges.items())+'}\n'
 extra+='PHYSICAL_ROOMS = {\n'+''.join(f'    {k!r}: {v},\n' for k,v in sorted(room_map.items()))+'}\n'
 extra+='CHEST_SWITCHES = {\n'+''.join(f'    {k!r}: {v},\n' for k,v in sorted(chest_switches.items()))+'}\n'
 save(p,read(p)+extra)
 print('mapped checks',len(room_map),'switch actors',len(swlist))
 print('switches',Counter((v[3],v[4]&7) for v in swlist.values()))
 print('shared switch subtypes',len(swlist)-len(set(swlist.values())))
if __name__=='__main__':extras()
