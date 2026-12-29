"""Build a portable PopTracker pack from a SOH-EXTREME APWorld catalog and project textures."""
from pathlib import Path
import json, re, math, shutil, zipfile, sys, os
from PIL import Image, ImageDraw, ImageFont
base=Path(__file__).resolve().parent
out=base/'pack'
for directory in ('maps','images','scripts','layouts','items'):
 (out/directory).mkdir(parents=True,exist_ok=True)
def src(n):return json.loads((base/(n+'.json')).read_text(encoding='utf-8-sig'))
def dump(path,obj):(out/path).write_text(json.dumps(obj,ensure_ascii=False,indent=1),encoding='utf8')
def lua(v):
 if isinstance(v,dict):return '{\n'+',\n'.join('['+lua(k)+']='+lua(x) for k,x in v.items())+'\n}'
 if isinstance(v,list):return '{'+','.join(map(lua,v))+'}'
 return json.dumps(v,ensure_ascii=False)
uid='soh_extreme'
dump('manifest.json',dict(name='SOH-EXTREME',game_name='SOH-EXTREME',package_uid=uid,package_version='1.2.1',platform='pc',author='SOH-EXTREME',min_poptracker_version='0.36.0',target_poptracker_version='0.36.0',variants={'standard':dict(display_name='Archipelago',flags=['ap'])}))
dump('settings.json',{})
# Draw original badges and labels for the tracker UI. The project textures are copied as-is.
def font(sz,bold=True):
 for f in (os.environ.get('POP_FONT_BOLD' if bold else 'POP_FONT'), 'C:/Windows/Fonts/segoeui'+('b' if bold else '')+'.ttf', 'DejaVuSans'+('-Bold' if bold else '')+'.ttf'):
  if f:
   try:return ImageFont.truetype(f,sz)
   except OSError:pass
 raise ValueError('Set POP_FONT and POP_FONT_BOLD to TTF paths')
def tile(key,w,h,bg):
 im=Image.new('RGBA',(w,h),bg)
 return im,ImageDraw.Draw(im)
def finish(key,im):
 name='images/'+key+'.png'
 im.save(out/name)
 return name
def band(key,label,width=700,height=23,bg='#162e38',fg='#8ee8cc'):
 im,a=tile(key,width,height,bg)
 a.rectangle((0,0,2,height-1),fill=fg)
 a.text((11,height//2),label,font=font(13),fill=fg,anchor='lm')
 return finish(key,im)
im,a=tile('heading',700,48,'#0b1a25')
for x in range(395,765,40):
 a.line([(x-52,48),(x,0),(x+52,48)],fill='#163944',width=2)
for x,y in ((24,5),(14,23),(34,23)):
 a.polygon([(x-9,y+16),(x,y),(x+9,y+16)],fill='#ecc47a')
a.text((58,21),'SOH-EXTREME',fill='#e7f6ee',font=font(24),anchor='lm')
a.text((678,22),'A R C H I P E L A G O',fill='#94dec9',font=font(13),anchor='rm')
finish('heading',im)
items={}
controls_data={}
def item(k,title,img,kind='static',**kw):
 assert k not in items and k not in controls_data,k
 if kind=='button':
  controls_data[k]=[title,img,kw.get('disabled_img',img)]
  return k
 items[k]=dict(name=title,type=kind,codes=k,img=img,**kw)
 return k
def grid(rows,w=50,h=None,bg='#101e29'):
 return dict(type='itemgrid',rows=rows,item_width=w,item_height=h or w,background=bg,margin=0,item_margin=0)
def stack(content):return dict(type='array',orientation='vertical',content=content,margin=0,background='#0b1a25')
def bar(k,label,color='#93e5ca'):
 return grid([[item(k,label,band(k,label,fg=color))]],700,23)
def board(name,rows=1,w=700,h=24):
 codes=[]
 for z in range(rows):
  k=name+str(z+1) if rows>1 else name
  key='panel'+str(z%2)+'_'+str(w)+'_'+str(h)
  im,a=tile(key,w,h,('#101f2b','#142633')[z%2])
  codes.append([item(k,name.replace('_',' ').title(),finish(key,im),overlay_align='left')])
 return grid(codes,w,h)
def buttons(group,pairs):
 width=(512 if group=="c" else 700)//len(pairs)
 row=[]
 for k,title in pairs:
  im,a=tile(k,width,30,'#0c1a26')
  a.rounded_rectangle((2,2,width-3,27),radius=5,fill='#1f3d49',outline='#32616b')
  a.text((width/2,14),title,fill='#c2f1de',font=font(11 if group=="c" else 13),anchor='mm')
  path=finish(group+k,im)
  muted=path
  if group=='c' and k in ('World','Back','Forward','Prev','Next'):
   muted=finish(group+k+'dim',Image.blend(Image.new(im.mode,im.size,'#0c1a26'),im,.48))
  row.append(item(group+k,title,path,'button',disabled_img=muted))
 return grid([row],width,30)
def glyph(tag,caption,color='#8de0c6'):
 im,a=tile(tag,100,100,'#0e1b26')
 a.rounded_rectangle((6,5,94,93),radius=15,fill='#19303c',outline='#2c4857',width=2)
 a.polygon([(50,9),(58,17),(50,25),(42,17)],fill=color)
 sz=29 if len(caption)<5 else 23
 while a.textlength(caption,font=font(sz))>81:sz-=1
 a.text((50,53),caption,fill=color,font=font(sz),anchor='mm')
 a.line((34,82,66,82),fill=color,width=3)
 return finish(tag,im)
art={p.name.split('.')[0]:p for p in (base/'art').glob('*.png')}
def image(key):
 p=art[key]
 img='images/'+key+'.png'
 shutil.copyfile(p,out/img)
 return img
names={int(k):v for k,v in src('items').items()}
ids={v:k for k,v in names.items()}
icons={}
def track(key,n,img,scope='shared'):
 assert n in ids or n=='Bottles',n
 icons[key]=[n,scope]
 return item(key,n,img,'toggle',disabled_img_mods='saturation|0|bt601,brightness|0.55')
def tracked(n,img,scope='shared'):return track('t'+str(ids[n]),n,img,scope)
def row(tags,tone):
 return [tracked(names[i],glyph('g'+str(i),c,tone)) for i,c in tags]
gear=[
 row([(1,'KOK'),(2,'MST'),(4,'BIG'),(5,'DEK'),(6,'HYL'),(7,'MIR'),(8,'GOR'),(9,'ZOR'),(10,'IRON'),(11,'HOV'),(40,'STR'),(45,'DIVE'),(44,'WLT'),(49,'MP')],'#a1dafe'),
 row([(39,'HOOK'),(42,'BOW'),(43,'SLING'),(41,'BOMB'),(48,'CHU'),(12,'RANG'),(13,'LENS'),(14,'HAM'),(52,'OCAR'),(16,'DIN'),(17,'FAR'),(18,'NAY'),(19,'FIRE'),(20,'ICE')],'#fed497')]
gear.append([tracked(n,image(k))for n,k in [('Roll','gExtremeRollIcon'),('Grab / Power Bracelet','gGrabTex'),('Climb','gClimbTex'),('Crawl','gCrawlTex'),('Open Chest','gOpenChestsTex'),('Shovel','gExtremeShovelIcon'),('Flow of Time','gExtremeNote_FLOW_OF_TIME_GUI'),('Progressive Cross-Age Equipment','gExtremeCrossAgeIcon')]]+[tracked(n,glyph('a'+str(ids[n]),c))for n,c in [('Adult Link Crawl','AD C'),('Speak','TALK'),('Swim','SWIM'),('Child Can Use Adult Items','C > A'),('Adult Can Use Child Items','A > C'),('Light Arrows','LITE')]])
gear.append(row([(124,'EMR'),(125,'RBY'),(126,'SAP'),(38,'GS'),(23,'BEAN'),(24,'PACK'),(22,'CARD'),(64,'RUTO')],'#efb0b3')+[track('bottles','Bottles',glyph('bottle','BTL'))]+[tracked('Ocarina '+n+' Button',glyph('btn'+str(x),c,'#ffc666'))for x,(n,c)in enumerate([('A','A'),('C Up','UP'),('C Left','LEFT'),('C Right','RGT'),('C Down','DWN')])])
medals=[];songs=[]
for tag,pref in [('light',''),('dark','Dark World: ')]:
 medals.append([tracked(pref+n+' Medallion',glyph(tag+n,n[:3].upper(),c),'medal')for n,c in zip(['Forest','Fire','Water','Shadow','Spirit','Light'],['#73ef9b','#ff927d','#7ec4ff','#cf95ff','#ffc774','#ffeb8c'])])
 songs.append([tracked(pref+n,image('gExtremeNote_'+code+'_GUI'),'song') for (n,num),code in zip(src('songs'),'ZELDA EPONA SARIA SUN TIME STORMS MINUET BOLERO SERENADE REQUIEM NOCTURNE PRELUDE'.split())])
def tab(name,parts):return dict(title=name,content=stack(parts))
tabs=[tab('Gear',[bar('equipment','EQUIPMENT   /   Shared inventory'),grid(gear),bar('lheader','LIGHT WORLD    /    Medallions and songs'),grid([medals[0]+songs[0]],38),bar('dheader','DARK WORLD    /    Medallions and reversed songs','#c1adfa'),grid([medals[1]+songs[1]],38),bar('seed','SEED    /    Rules and goals'),board('summary',3)])]
soulrows=[]
for x in range(9500119,9500160):
 n=names[x]
 k=n[:-5].replace(' and ',' ').replace('Jabu Jabu','Jabu').replace(' ','_').upper()
 soulrows.append(tracked(n,image('gExtremeSoulHQ_'+k),'soul'))
for n in ['Enemy Soul','NPC Soul','Animal Soul','Pot Soul','Crate Soul','Grass Soul','Rock Soul','Tree Soul','Beehive Soul','Sign Soul','Cow Soul','Cucco Soul','Dog Soul','Fish Soul','Frog Soul','Butterfly Soul','Bug Soul','Horse Soul']:
 k=n[:-5].upper()
 k=('ANIMAL_SOUL_'+k if k in 'COW CUCCO DOG FISH FROG BUTTERFLY BUG HORSE'.split()else k+'_SOUL')
 soulrows.append(tracked(n,image('gSoulEmblem_'+k+'_GUI'),'soul'))
for x in range(195,204):
 n=names[x]
 soulrows.append(tracked(n,image('gSoulEmblem_'+n.split("'")[0].upper().replace(' ','_')+'_SOUL_GUI'),'soul'))
soulrows += [tracked(n,glyph('obj'+str(ids[n]),c,'#ebc683'),'soul')for n,c in [('Normal Boulder Soul','ROCK'),('Silver Boulder Soul','SLVR'),('Golden Boulder Soul','GOLD'),('Red Boulder Soul','RED')]]
tabs.append(tab('Souls',[buttons('s',[('World','Switch world'),('Prev','<  Back'),('Next','More  >')]),board('soulstatus'),grid([soulrows[x:x+12] for x in range(0,len(soulrows),12)],55),board('soultext',3)]))
tabs.append(tab('Dungeons',[buttons('d',[('World','Switch world'),('Prev','<  Page'),('Next','Page  >')]),board('dungeonstatus'),bar('dcat','DUNGEONS    /    Received keys, maps, compasses and switch flags'),board('dungeon',14)]))
tabs.append(None)
tabs.append(tab('Receipts',[buttons('r',[('World','World'),('Category','Category'),('Order','Sort'),('Prev','< Page'),('Next','Page >')]),board('receiptstatus'),board('receipt',15)]))
tabs.append(tab('Settings',[buttons('o',[('Group','Category'),('Prev','< Page'),('Next','Page >')]),board('optionstatus'),board('option',15)]))
from atlas_map import points,compile_maps,draw_map
from atlas_map import subregions,satellites
mapping,reasons=compile_maps(base)
sub=subregions(base,mapping)
known={(mapping[k]//128,s)for k,s in sub.items()}
spots=[[i,s]for i,names in satellites.items()for s in names if (i,s) in known]
draw_map(base,out,font,Image,ImageDraw,ImageFont)
(out/'scripts/pins.lua').write_text("SPOTS="+lua(spots)+"\nSUB="+lua(sub)+"\nPINS="+lua(mapping)+"\nAREAS="+lua([p[0] for p in points])+"\n",encoding='utf-8')
dump('maps/atlas.json',[dict(name="Hyrule",img="images/map.png",location_size=14)])
def at(l,x,y,w,h):
 l.update(canvas_left=x,canvas_top=y,width=w,height=h)
 return l
controls=[at(dict(type='item',item=item('worldMap','Hyrule','images/map.png'),margin=0),0,0,860,530)]
areas=[]
def badge(key,title,w,h,is_pin,chosen):
 im,a=tile(key,w,h,'#00000000' if is_pin else '#0b1a25')
 col='#ffda88' if chosen else ('#ebbb81' if idx<=12 else '#93d6c1')
 a.rounded_rectangle((1,1,w-2,h-2),radius=6,fill='#275456' if chosen else '#0b1a25',outline=col if is_pin or chosen else '#24444d',width=2 if chosen else 1)
 size=11 if is_pin else 13
 while a.textlength(title,font=font(size))>w-7:size-=1
 a.text((w//2,8 if is_pin else 11),title,font=font(size),anchor='mm',fill=col)
 return finish(key,im)
def square(tag,c,active,small=False):
 n=14 if small else 22
 im,a=tile(tag,n,n,'#060d13')
 a.rectangle((1,1,n-2,n-2),fill='#ffffff' if active else '#161c26')
 a.rectangle((3,3,n-4,n-4),fill=c)
 a.line((3,3,n-4,3),fill='#f1ffff80')
 return finish(tag,im)
for k,col in [('go','#34ef62'),('stop','#e5494c'),('wait','#f4c544'),('done','#677580')]:
 for size in ('pin','spot'):
  for active in (0,1): square(size+k+str(active),col,active,size=='spot')
for idx,(label,x,y,short,_) in enumerate(points,1):
 tag='area'+str(idx)
 areas.append(item(tag,label,badge(tag+'on',label,122,35,False,True),'button',
      disabled_img=badge(tag+'off',label,122,35,False,False),disabled_img_mods=''))
def marker(tag,num,title,x,y,n):
 k=item(tag+str(num),title,'images/'+tag+'wait1.png','button',disabled_img='images/'+tag+'wait0.png',disabled_img_mods='')
 controls.append(at(dict(type='item',item=k,margin=0),x-n//2,y-n//2,n,n))
for i,(title,x,y,*_) in enumerate(points,1):marker('pin',i,title,x,y,22)
# Each small square has a permanent, hoverable place name.
from atlas_map import satellites_at
for i,((parent,title),(x,y)) in enumerate(zip(spots,satellites_at([(p[1],p[2]) for p in points],spots)),1):marker('spot',i,title,x,y,14)
for ix in range(1,4):
 name='caption'+str(ix)
 bg=('#102531','#16313a','#102531')[ix-1]
 im,a=tile(name,276,26,bg)
 key=item(name,'Selected location',finish(name,im))
 controls.append(at(dict(type='item',item=key,margin=0),350,419+(ix-1)*26,276,26))
for x,k,label in [(350,'inspect','Area maps  >'),(490,'autoScene','Auto scene')]:
 img=band(k,label,136,29,'#16313a','#ffdf9b')
 key=item(k,label,img,'button',disabled_img=img if k=='inspect' else band('manual','Manual',136,29,'#16313a','#aeccce'),disabled_img_mods='')
 controls.append(at(dict(type='item',item=key,margin=0),x,501,136,29))
canvas=dict(type='canvas',width=860,height=530,content=controls,margin=0)
nav=buttons('c',[('World','World'),('Age','Age'),('Scope','Status'),('Group','Group'),('Back','< Room'),('Forward','Room >'),('Prev','< Page'),('Next','Page >')])
nav['item_width']=64
side=stack([nav,board('checkstatus',3,512,25),board('checkrow',16,512,25),grid([[item('legend','Pin key',band('legend','Green  Reachable     Gold  Unknown     Red  Blocked     Grey  Clear',512,25))]],512,25)])
atlas=dict(type='array',orientation='horizontal',content=[canvas,side],margin=0)
tabs[3]=tab('Gear and songs',tabs[0]['content']['content'])
tabs[0]=dict(title='Map',content=atlas)
tabs[1],tabs[2],tabs[3]=tabs[3],tabs[1],tabs[2]
def setting(k,title,w):
 return item(k,title,band(k+'on',title,w,32,'#255055','#ffe1a2'),'button',disabled_img=band(k+'off',title,w,32,'#162e38','#a3c9d1'),disabled_img_mods='')
follow=setting('follow','Auto scene',108)
floor=setting('floor','Floor  >',108)
full=setting('allRooms','All rooms',108)
mini=item('mini','Local map','images/map.png')
for ix,color in [(0,'#162f3c'),(1,'#101f2b')]:
 im,a=tile('group'+str(ix),106,36,color)
 a.rectangle((1,1,104,34),outline='#24444d')
 finish('group'+str(ix),im)
roomButtons=[item('room'+str(x),'Select room','images/group0.png','button',disabled_img='images/group1.png',disabled_img_mods='') for x in range(1,41)]
detail=stack([grid([areas[i:i+7] for i in range(0,len(areas),7)],122,35),
 dict(type='array',orientation='horizontal',margin=0,content=[grid([[follow,full,floor]],108,32),board('scene',1,530,32)]),
 dict(type='array',orientation='horizontal',margin=0,content=[stack([grid([[mini]],324,290),board('minititle',1,324,32)]),stack([board('roomheader',1,530,32),grid([roomButtons[n:n+5] for n in range(0,40,5)],106,36)])])])
tabs.insert(1,dict(title='Locations',content=dict(type='array',orientation='horizontal',content=[detail,side],margin=0)))
from regional_maps import layout as map_layout
tabs.insert(1,map_layout(globals(),side,points))
master=stack([dict(type='array',orientation='horizontal',margin=0,content=[grid([[item('head','SOH-EXTREME','images/heading.png')]],700,48),stack([board('status',1,672,24),board('last',1,672,24)])]),dict(type='tabbed',tabs=tabs,margin=0)])
dump('layouts/atlas.json',{'tracker_default':master,'tracker_broadcast':stack([board('stream'),grid(gear),grid(songs,48)])})
dump('items/atlas.json',list(items.values()))
(out/'scripts/buttons.lua').write_text('SOHButtonData='+lua(controls_data)+'\n',encoding='utf8')
(out/'scripts/catalog.lua').write_text('NAMES='+lua(names)+'\nICON_DATA='+lua(icons)+'\nSONGS='+lua(dict(src('songs')))+'\nOPTIONS='+lua({k:v for k,v in src('enums').items()if v})+'\n',encoding='utf8')
(out/'scripts/locations.lua').write_text('LOCATION_NAMES='+lua({int(k):v for k,v in src('locs').items()})+'\n',encoding='utf8')
for k in ['init.lua','atlas.lua','logic.lua','profiles.lua']:
 shutil.copyfile(base/k,out/'scripts'/k)
def zip_pack(path,extra=''):
 with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED,compresslevel=8)as z:
  for p in sorted(out.rglob('*')):
   if p.is_file():
    data=p.read_bytes()
    if p.name=='init.lua':data+=extra.encode()
    z.writestr(p.relative_to(out).as_posix(),data)
zip_pack(base/'SOH-EXTREME-PopTracker.zip')
print('Built',len(items),'elements',len(icons),'icons',len(names),'receipts')
