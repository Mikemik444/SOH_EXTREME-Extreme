"""Local-only decoder for the user's extracted SoH resources. No game data in the source bundle."""
import struct, zlib, zipfile, sys, re, json
from pathlib import Path
def chunk(k,b):
 return struct.pack('>I',len(b))+k+b+struct.pack('>I',zlib.crc32(k+b))
def tex(raw):
 t,w,h,n=struct.unpack_from('<4I',raw,64)
 assert w>0 and h>0 and len(raw)>=80+n
 return t,w,h,raw[80:80+n]
def rgba(v):
 return bytes([(v>>s&31)*255//31 for s in (11,6,1)]+[(v&1)*255])
def png(raw,palette=None):
 t,w,h,buf=tex(raw)
 if t==4: data=b''.join(palette[v] for v in buf)
 elif t==2:data=b''.join(rgba(v) for v, in struct.iter_unpack('>H',buf))
 elif t==1:data=buf
 elif t in (5,7):
  table=[bytes([v*17]*4) if t==5 else bytes([(v>>1)*255//7]*3+[(v&1)*255]) for v in range(16)]
  data=b''.join(table[v] for b in buf for v in (b>>4,b&15))
 else:raise ValueError(t)
 assert len(data)==w*h*4,(t,w,h,len(data))
 rows=b''.join(b'\x00'+data[i:i+4*w] for i in range(0,len(data),4*w))
 return chunk(b'IHDR',struct.pack('>IIBBBBB',w,h,8,6,0,0,0)).join([b'\x89PNG\r\n\x1a\n',chunk(b'IDAT',zlib.compress(rows))+chunk(b'IEND',b'')])
def native(raw):
 palette=[rgba(x) for x, in struct.iter_unpack('>H',tex(raw('gWorldMapImageTLUT'))[3])]
 return png(raw('gWorldMapImageTex'),palette)

DUNGEONS=['DekuTree','DodongosCavern','Jabu','ForestTemple','FireTemple','WaterTemple','SpiritTemple','ShadowTemple','BottomOfTheWell','IceCavern']
AREAS={13:'KokiriForest',14:'LostWoods',15:'SacredMeadow',16:'HyruleField',18:'HyruleCastleArea',20:'LonLonRanch',21:'KakarikoVillage',22:'Graveyard',23:'DeathMountainTrail',24:'GoronCity',25:'DeathMountainCrater',26:'ZorasRiver',27:'ZorasDomain',28:'ZorasFountain',29:'LakeHylia',30:'GerudoValley',31:'GerudosFortress',33:'HauntedWasteland',34:'DesertColossus'}
# Map coordinates in PopTracker display pixels with square markers.
XY=[[793,305],[507,114],[818,133],[674,156],[578,39],[332,445],[26,136],[652,120],[520,194],[779,95],[412,60],[201,196],[655,285],[601,261],[675,199],[447,241],[429,140],[448,85],[477,140],[393,222],[542,169],[608,161],[540,108],[597,90],[519,53],[613,203],[747,208],[791,167],[272,392],[238,237],[160,151],[154,106],[107,143],[56,142],[45,482]]
def personal_pack(archive,source,dest):
 if Path(dest).resolve() in {Path(source).resolve(),Path(archive).resolve()}:
  raise ValueError("Choose a separate output ZIP")
 images={}
 mini={}
 with zipfile.ZipFile(archive) as z:
  files={Path(f).name:f for f in z.namelist() if f.startswith('textures/')}
  def raw(k):return z.read(files[k])
  images['images/map.png']=native(raw)
  groups={name:i+1 for i,name in enumerate(DUNGEONS)}
  for k in sorted(files):
   match=re.fullmatch(r'g(\w+?)Room(\d+)((?:Floor|Basement)\d+)?MinimapTex',k)
   if match and match[1] in groups:
    key=groups[match[1]]*128+int(match[2])+1
    label=(match[3] or 'Room').replace('Floor','Floor ').replace('Basement','Basement ')
   elif k in ['g'+a+'MinimapTex' for a in AREAS.values()]:
    key=next(i*128 for i,a in AREAS.items()if k=='g'+a+'MinimapTex')
    label='Area'
   else:continue
   path='images/local/'+k+'.png'
   images[path]=png(raw(k))
   mini.setdefault(key,[]).append([path,label])
  icons={1:'SwordKokiri',2:'SwordMaster',4:'SwordBiggoron',5:'ShieldDeku',6:'ShieldHylian',7:'ShieldMirror',8:'TunicGoron',9:'TunicZora',10:'BootsIron',11:'BootsHover',40:'GoronsBracelet',45:'ScaleSilver',44:'AdultsWallet',39:'Hookshot',42:'Bow',43:'Slingshot',41:'BombBag20',48:'Bombchu',12:'Boomerang',13:'LensOfTruth',14:'Hammer',52:'OcarinaFairy',16:'DinsFire',17:'FaroresWind',18:'NayrusLove',19:'ArrowFire',20:'ArrowIce',23:'MagicBean',24:'MagicBean',64:'BottleRutosLetter'}
  for i,n in icons.items():images[f'images/g{i}.png']=png(raw('gItemIcon'+n+'Tex'))
  images['images/bottle.png']=png(raw('gItemIconBottleEmptyTex'))
  for n in ['Forest','Fire','Water','Shadow','Spirit','Light']:
   for w in ['light','dark']:images[f'images/{w}{n}.png']=png(raw('gQuestIconMedallion'+n+'Tex'))
 with zipfile.ZipFile(source) as z,zipfile.ZipFile(dest,'w',zipfile.ZIP_DEFLATED) as out:
  for f in z.namelist():
   data=z.read(f)
   if f=='layouts/atlas.json':
    layout=json.loads(data)
    from atlas_map import satellites_at
    line=z.read("scripts/pins.lua").splitlines()[0].decode()
    assert line.startswith("SPOTS=")
    spots=json.loads(line[6:].replace("{","[").replace("}","]"))
    positions=satellites_at(XY,spots)
    def place(v):
     if isinstance(v,list):
      for a in v:place(a)
     elif isinstance(v,dict):
      if v.get('type')=='item' and (v['item'].startswith('caption') or v['item'] in ('inspect','autoScene')):
       v['canvas_left']+=178
       v['canvas_top']-=73
      if v.get('type')=='item' and v['item'].startswith(('pin','spot')):
       x,y=XY[int(v['item'][3:])-1] if v['item'].startswith('pin') else positions[int(v['item'][4:])-1]
       v.update(canvas_left=x-v['width']//2,canvas_top=y-v['height']//2)
      for a in v.values():place(a)
    place(layout)
    data=json.dumps(layout).encode()
   if f=='scripts/pins.lua':
    data+=('MINIS={'+','.join('['+str(key)+']='+json.dumps(v).replace('[','{').replace(']','}')for key,v in mini.items())+'}\n').encode()
   out.writestr(f,images.pop(f,data))
  for f,data in images.items():out.writestr(f,data)
 print(len(mini),'map groups,',sum(map(len,mini.values())),'minimaps')
if __name__=='__main__':personal_pack(*sys.argv[1:])
