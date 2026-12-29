from pathlib import Path
import re,json,math,random,collections
# Keys match the physical source area. A dungeon has its own pin, even when
# its entrance is randomized. Indoor scenes use their exterior area.
points=[
 ("Deku Tree",810,452,"Deku Tree","ydan|great deku tree|gohma|deku tree"),
 ("Dodongo's Cavern",459,137,"Dodongo","ddan|king dodongo|dodongos cavern|dc"),
 ("Jabu Jabu's Belly",811,155,"Jabu Jabu","bdan|barinade|jabu jabus belly|jabu jabu|jabu"),
 ("Forest Temple",735,326,"Forest","bmori1|phantom ganon|forest temple"),
 ("Fire Temple",567,40,"Fire","hidan|volvagia|fire temple"),
 ("Water Temple",336,479,"Water","mizusin|morpha|water temple"),
 ("Spirit Temple",51,127,"Spirit","jyasinzou|twinrova|spirit temple"),
 ("Shadow Temple",683,184,"Shadow","hakadan|bongo bongo|shadow temple"),
 ("Bottom of the Well",531,185,"Well","hakadanch|botw|bottom of the well"),
 ("Ice Cavern",792,79,"Ice Cavern","ice doukutu|ice cavern|icedoukutu"),
 ("Ganon's Castle",308,48,"Ganon","inside ganons castle|ganontika|ganons castle|ganons tower|ganondorf|ganondorfs lair|ganon"),
 ("Gerudo Training Ground",224,189,"Training","men|gtg|gerudo training ground|training ground"),
 ("Kokiri Forest",717,453,"Kokiri","kf|kokiri forest|links house|midos house|mido|kokiri shop|know it all house|house of twins|sarias house"),
 ("Lost Woods",660,390,"Lost Woods","lw|lost woods|deku theater"),
 ("Sacred Forest Meadow",816,384,"Meadow","sfm|sacred forest meadow"),
 ("Hyrule Field",413,307,"Field","hf|hyrule field"),
 ("Market",317,176,"Market","mk|mask shop|guard house|bombchu bowling|bombchu shop|man in greens house|hyrule market|market|castle town|treasure chest game|treasure box shop|market entrance"),
 ("Castle Grounds",299,109,"Castle","hc|zelda courtyard|castle grounds|hyrule castle|ogc|outside ganons castle|castle courtyard"),
 ("Temple of Time",383,132,"Time","tot|temple of time"),
 ("Lon Lon Ranch",399,391,"Ranch","llr|song from malon|lon lon ranch|talons house"),
 ("Kakariko Village",468,211,"Kakariko","skulltula house|kak|impas house|carpenter boss house|grannys potion shop|kakariko village|kakariko|windmill|house of skulltula"),
 ("Graveyard",607,209,"Graveyard","spot02|the graveyard|gy|heart piece grave|graveyard|grave|royal familys tomb|redead grave|shield grave|dampes grave|dampes hut"),
 ("Death Mountain Trail",525,109,"Trail","dmt|death mountain trail|death mountain summit"),
 ("Goron City",608,102,"Goron City","gc|goron shop|goron city|darunias chamber"),
 ("Death Mountain Crater",475,44,"Crater","dmc|death mountain crater"),
 ("Zora's River",575,275,"River","spot03|zora river|zr|zoras river"),
 ("Zora's Domain",666,259,"Domain","zora domain|zd|zora shop|zoras domain|king zora"),
 ("Zora's Fountain",748,217,"Fountain","zora fountain|zf|zoras fountain"),
 ("Lake Hylia",243,472,"Lake Hylia","lh|lake hylia|lakeside laboratory|fishing pond|fishing hole"),
 ("Gerudo Valley",232,313,"Valley","gv|carpenters tent|gerudo valley"),
 ("Gerudo Fortress",134,248,"Fortress","gf|gerudo fortress|gerudos fortress|gerudos training"),
 ("Thieves' Hideout",132,162,"Hideout","th|thieves hideout|thieves hideout jail"),
 ("Haunted Wasteland",57,278,"Wasteland","wasteland|haunted wasteland|hw"),
 ("Desert Colossus",49,201,"Colossus","colossus|desert colossus"),
 ("Other checks",58,474,"Other","links pocket|game over|other checks")]
def norm(n):
 return ' '.join(n.lower().replace("'","").replace("_"," ").replace("-"," ").split())
aliases={name:i for i,(_,_,_,_,opts) in enumerate(points,1) for name in opts.split('|')}
aliases.update({norm(n):idx for idx,(n,*_) in enumerate(points,1)})
def area(name):
 if not name:return None
 s=name.split(" -> ")[0].removeprefix('RR_')
 s=norm(s.split(': ',1)[-1].removeprefix('EXTREME ').replace(':',' '))
 words=s.split()
 for m in range(min(len(words),5),0,-1):
  key=' '.join(words[:m])
  if key in aliases:return aliases[key]
def read(f):return json.loads(f.read_text())
def compile_maps(base):
 locs=read(base/'locs.json')
 index=read(base/'baseindex.json')
 parents=read(base/'parents.json')if (base/'parents.json').exists()else {}
 for row in read(base/'npc.json'):
  for route in row['routes']:
   if area(route['region']):
    index[str(row['id'])]=[route['region'],None];break
 for n,x in read(base/'checkinfo.json').items():
  if x['source_scene'] in (*range(12),12,13) and x['room_from']>=0:
   index[n]=[points[{12:31,13:10}.get(x['source_scene'],x['source_scene'])][0],x['room_from']]
 byname={}
 def bare(s):
  return re.sub(r' \[(?:Day|Night|Child|Adult|Any age)\]','',re.sub('^(Dark World|Spirit Run|Boss Rush): ','',s))
 for k,v in index.items():
  if k in locs:byname[bare(locs[k])]=v
 mapping={}
 reasons=collections.Counter()
 for k,n in locs.items():
  raw=bare(n)
  key=int(k)
  if key>=700000000:key-=700000000
  elif key>=500000000:key-=500000000
  elif 200000000<=key<300000000:key-=200000000
  elif 360000000<=key<370000000:key-=10000000
  if 70000000<key<100000000:key-=70000000
  if 60000000<key<60001000:key-=60000000
  if 51000000<=key<52000000:key-=40000000
  if 31000000<=key<32000000:key-=20000000
  src=raw.split(' -> ')[0]
  name,room=index.get(str(key),byname.get(raw,(None,None)))
  title=area(src)
  a=area(name)
  if a and a!=title and (title or not name) and (raw.startswith(('Door:','Scene Transition:','Recital:')) or " MQ "in src):a=title
  a=a or title
  # NPCs can leave home, change buildings or move to a different region as Adult.
  if raw.startswith('NPC Speech:'):
   source=int(k)-(200000000 if n.startswith('Dark World: ') else 0)
   if str(source) in parents:a=area(parents[str(source)][1]) or a
  if not a and k in parents:
   a=area(parents[k][1])or area(parents[k][2])
  r=re.search(r'\bRoom (\d+)\b',raw)
  if r:room=int(r[1])
  if room is None or room<0 or room>99:room=-1
  if not a:
   reasons[re.sub(r'\d+','N',src)]+=1
   a=len(points)
  mapping[int(k)]=a*128+(room+1)
 return mapping,reasons
if __name__=='__main__':
 base=Path(__file__).parent
 m,reasons=compile_maps(base)
 print('unknown',sum(reasons.values()),'room',sum(bool(x%128)for x in m.values()))
 print(reasons.most_common(18))
 print('area count',collections.Counter(x//128 for x in m.values()))

def draw_map(base,out,font,Image,ImageDraw,ImageFont):
    scale=3
    im=Image.new('RGB',(860*scale,530*scale),'#0b2030')
    dr=ImageDraw.Draw(im)
    random.seed(503)
    def xy(p):return tuple(int(x*scale) for x in p)
    def path(p,c,w=1):
        dr.line([xy(pair) for pair in p],fill=c,width=round(w*scale),joint='curve')
    def fill(p,c):dr.polygon([xy(pair) for pair in p],fill=c)
    def circle(x,y,r,c):dr.ellipse(xy((x-r,y-r,x+r,y+r)),fill=c)
    def box(lo,hi,c,r=3,border=None):dr.rounded_rectangle(xy((*lo,*hi)),radius=int(scale*r),fill=c,outline=border,width=scale)
    def label(x,y,t,c,size=11,b=True):
        dr.text(xy((x,y)),t,fill=c,anchor='mm',font=font(round(size*scale),b))
    def loop(x,y,rx,ry,j=0):
        r=[]
        for u in range(72):
            t=u*math.pi/36
            p=1+.06*math.sin(3*t+j)+.05*math.cos(7*t)+.025*math.sin(10*t)
            r.append((x+rx*p*math.cos(t),y+ry*p*math.sin(t)))
        return r+[r[0]]
    # Original diagram of the world, keeping entrances distinct from their destinations.
    for u in range(10,860,28):path([(u,0),(u,530)],'#112d3b',.5)
    for v in range(10,530,28):path([(0,v),(860,v)],'#112d3b',.5)
    ground=[(-10,67),(51,78),(85,106),(190,74),(245,83),(281,7),(351,-10),(467,14),(513,-8),(621,2),(652,58),(728,70),(778,17),(865,50),(869,297),(834,325),(855,452),(812,521),(714,489),(591,529),(548,446),(455,466),(416,545),(140,546),(170,448),(134,387),(102,331),(-5,314)]
    path(ground,'#133744',18)
    path(ground,'#426569',6)
    fill(ground,'#1d4544')
    fill([(-4,67),(179,79),(212,149),(178,208),(214,273),(159,331),(-5,315)],'#52443a')
    for v in range(95,317,10):
        path([(u,v+6*math.sin((u+v)/27))for u in range(0,172,3)],'#6f5941',.75)
    for x,y,rx,ry,c in [(384,300,154,128,'#275448'),(570,349,90,74,'#254e43'),(654,394,95,75,'#143d39'),(706,413,136,80,'#154039'),(486,82,145,82,'#334348'),(389,393,46,45,'#396153'),(272,486,108,77,'#235571')]:
        fill(loop(x,y,rx,ry),c)
        for v in range(95,20,-19):path(loop(x,y,rx*v*.01,ry*v*.01),'#35605a'if c!='#235571'else '#317392',.65)
    for x,y,rx,ry in [(686,216,48,52),(787,157,76,89)]:
        fill(loop(x,y,rx,ry),'#245878')
        path(loop(x,y,rx,ry),'#367e96',1.5)
    river=[(790,146),(745,192),(694,233),(674,260),(614,257),(571,275),(545,291),(498,281),(451,294),(420,286),(397,269),(323,276),(286,306),(259,351),(264,394),(256,430)]
    for seg in [river,[(119,221),(162,255),(180,301),(226,325),(210,352),(235,383),(264,394)]]:
        for col,wt in [('#122d35',12),('#4894a7',8),('#32728e',6)]:path(seg,col,wt)
    for x,y,r in [(181,119,86),(491,99,111),(563,92,125),(571,158,65),(694,142,76),(543,466,49)]:
        for q in range(32):
            a=random.uniform(x-r,x+r);b=random.uniform(y-r*.39,y+r*.34);h=random.uniform(7,27)
            fill([(a-h*.8,b),(a,b-h),(a+h*.8,b)],'#1b3438')
            fill([(a-h*.8,b),(a,b-h),(a-1,b-.25*h)],'#506364')
            path([(a-h*.42,b-h*.48),(a,b-h),(a+h*.23,b-h*.71)],'#82948a',.8)
    for x,y,rx,ry,c in [(518,64,39,21,'#553f39'),(518,64,30,16,'#956048'),(518,64,20,9,'#dc8d56'),(518,64,14,5,'#f8cb76')]:
        fill(loop(x,y,rx,ry),c)
    for x,y,rx,ry,n in [(704,410,143,78,430),(765,343,83,46,105),(274,226,68,41,76),(350,395,69,28,57),(461,222,60,34,44),(624,193,65,33,55)]:
        for _ in range(n):
            t=random.uniform(0,6.28);r=random.random()**.5
            u=x+math.cos(t)*rx*r;v=y+math.sin(t)*ry*r
            h=random.uniform(4,10)
            fill([(u-h*.59,v),(u,v-h),(u+h*.59,v)],random.choice(['#0b2f30','#236152','#39735a','#1a5444']))
    for seg in [[35,34,33,31,32,12],[34,7],[31,30,16,20,29,6],[16,17,18,11],[17,19],[16,21,9,22,8],[21,23,2],[23,24,25,5],[16,26,27,28,3,10],[16,13,14,15,4],[13,1]]:
        if seg[0]==35:seg=seg[1:]
        pts=[points[a-1][1:3]for a in seg]
        path(pts,'#213330',4);path(pts,'#a49265',1.75)
    for x,y in [(315,123),(300,121),(326,119),(314,105),(310,156),(459,193),(481,195),(406,367)]:
        box((x-5,y-3),(x+5,y+7),'#b8aa7e',1)
        fill([(x-7,y-4),(x,y-12),(x+7,y-4)],'#a85b47')
    for x,y in [(415,78),(332,345),(529,370),(157,352),(635,303)]:
        for j in range(9):circle(x+random.randint(-28,28),y+random.randint(-15,15),random.choice([1,1.5]),'#75916b')
    label(98,24,'H Y R U L E','#ebd9ab',18)
    label(98,48,'REGION  ATLAS','#8baeb1',10)
    x,y=60,395
    for a in range(4):
        t=a*math.pi/2
        fill([(x+math.cos(t)*29,y+math.sin(t)*29),(x+math.sin(t)*6,y-math.cos(t)*6),(x-math.sin(t)*6,y+math.cos(t)*6)],'#e9c780'if a==3 else '#5d817f')
    circle(x,y,5,'#132c38');circle(x,y,2,'#e9c780')
    label(x,y-41,'N','#e9c780',11)
    im.resize((860,530),Image.Resampling.LANCZOS).save(out/'images/map.png')

# Index subregions by the physical side of the check. Keep the main pin for the full area.
def subregions(base,mapping):
 locs=read(base/'locs.json')
 parents=read(base/'parents.json')
 def key(name):
  return name.removeprefix("Dark World: ")
 by_name={}
 for k,(_,region,_) in parents.items():
  if k in locs and not locs[k].startswith(('Dark World:', 'Spirit Run:', 'Boss Rush:')):
   by_name[key(locs[k])]=region
 result={}
 for k,n in locs.items():
  place=mapping[int(k)]//128
  if place<=12 or place==35:continue
  region=by_name.get(key(n))
  if not region or (area(region) or place)!=place or region.startswith(('Menu','EXTREME','Dark World:')):continue
  result[int(k)]=region
 return result

# Small satellite markers are clustered by parent on the Hyrule map.
# The detail pane includes all other named subregions, even when they have no world marker.
satellites={
 13:["KF Link's House","KF Mido's House","KF Saria's House","KF House of Twins","KF Know It All House","KF Kokiri Shop","KF Storms Grotto","KF Outside Deku Tree"],
 14:["Deku Theater","LW Scrubs Grotto","LW Near Shortcuts Grotto"],
 15:["SFM Fairy Grotto","SFM Storms Grotto","SFM Wolfos Grotto"],
 16:["HF Cow Grotto","HF Fairy Grotto","HF Inside Fence Grotto","HF Near Kak Grotto","HF Near Market Grotto","HF Open Grotto","HF Southeast Grotto","HF Tektite Grotto"],
 17:["Market Bazaar","Market Bombchu Bowling","Market Bombchu Shop","Market Mask Shop","Market Potion Shop","Market Shooting Gallery","Market Treasure Chest Game","Market Guard House"],
 18:["HC Garden","HC Great Fairy Fountain","HC Storms Grotto"],
 20:["LLR Grotto","LLR Stables","LLR Talons House","LLR Tower"],
 21:["Kak House of Skulltula","Kak Bazaar","Kak Impas House","Kak Open Grotto","Kak Potion Shop Front","Kak Redead Grotto","Kak Shooting Gallery","Kak Windmill"],
 22:["Graveyard Composers Grave","Graveyard Dampes Grave","Graveyard Heart Piece Grave","Graveyard Shield Grave"],
 23:["DMT Cow Grotto","DMT Great Fairy Fountain","DMT Storms Grotto"],
 24:["GC Darunias Chamber","GC Shop","GC Grotto"],
 25:["DMC Great Fairy Fountain","DMC Hammer Grotto","DMC Upper Grotto"],
 26:["ZR Fairy Grotto","ZR Open Grotto","ZR Storms Grotto"],
 27:["ZD Shop","ZD Storms Grotto"],
 28:["ZF Great Fairy Fountain","ZF Hidden Cave"],
 29:["LH Fishing Hole","LH Lab","LH Grotto"],
 30:["GV Carpenter Tent","GV Octorok Grotto","GV Storms Grotto"],
 31:["GF Storms Grotto","GF HBA Range"],
 34:["Colossus Great Fairy Fountain","Colossus Grotto"]}

def satellites_at(xy,spots):
 coords=[]
 occupied=[(x,y,22)for x,y in xy]
 for parent,title in spots:
  x,y=xy[parent-1]
  variants=[(x+dx,y+dy) for d in [20,36,52,68,84] for dx in range(-d,d+1,16 if d%16==0 else 20) for dy in range(-d,d+1,16 if d%16==0 else 20) if max(abs(dx),abs(dy))==d]
  for ax,ay in sorted(variants,key=lambda p:(p[0]-x)**2+(p[1]-y)**2):
   if 8<=ax<=850 and 8<=ay<=519 and all(max(abs(px-ax),abs(py-ay))>=(n+14)//2+2 for px,py,n in occupied):
    coords.append((ax,ay));occupied.append((ax,ay,14));break
  else:raise RuntimeError(title)
 return coords
