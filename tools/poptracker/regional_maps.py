"""The area tab bar and the shared 43 x 20 spatial hit grid."""
import shutil

# Each row has the same width. Indexes match atlas_map.points.
STRIP=[
 [(13,'Kokiri'),(14,'Lost Woods'),(15,'Meadow'),(16,'Field'),(20,'Ranch'),(17,'Market'),(18,'Castle'),(19,'Temple of Time'),(21,'Kakariko')],
 [(22,'Graveyard'),(23,'DM Trail'),(24,'Goron City'),(25,'Crater'),(26,'River'),(27,'Domain'),(28,'Fountain'),(29,'Lake Hylia'),(30,'Valley')],
 [(31,'Fortress'),(33,'Wasteland'),(34,'Colossus'),(32,'Hideout'),(1,'Deku Tree'),(2,'Dodongo'),(3,'Jabu Jabu'),(4,'Forest'),(5,'Fire')],
 [(6,'Water'),(7,'Spirit'),(8,'Shadow'),(9,'Well'),(10,'Ice Cavern'),(12,'Training'),(11,"Ganon's"),(35,'Other'),(0,'All Hyrule')]
]
def layout(api,side,points):
 out,base,src,lua,tile,font,finish,item,grid,stack,board,at,setting=[api[f]for f in 'out base src lua tile font finish item grid stack board at setting'.split()]
 data=src('survey')
 packed={int(i):((r+1)*10+how)*1000000+y*1000+x for i,(x,y,how,r) in data.items()}
 (out/'scripts/survey.lua').write_text('SURVEY='+lua(packed)+'\n',encoding='utf8')
 shutil.copytree(base/'art/plans',out/'images/plans',dirs_exist_ok=True)
 shutil.copyfile(base/'cells.lua',out/'scripts/cells.lua')
 def button(i,label,sel):
  dng=i<=12 or i==32
  bg,fg=('#245348','#e2fff4') if sel else (('#272739','#f9d59b') if dng else ('#122e3c','#b6dfdc'))
  if i==0:bg,fg='#20394a','#efdfaf'
  im,draw=tile('',95,25,'#091b27')
  draw.rounded_rectangle((1,1,93,23),radius=3,fill=bg)
  sz=12
  while draw.textlength(label,font=font(sz))>89:sz-=1
  draw.text((47,11),label,anchor='mm',fill=fg,font=font(sz))
  if sel:draw.line((4,22,90,22),fill='#59f9b5',width=2)
  return finish('region'+str(i)+'_'+str(int(sel)),im)
 rows=[]
 for row in STRIP:
  rows.append([item('region'+str(i),points[i-1][0] if i else 'Back to Hyrule',button(i,label,1),'button',disabled_img=button(i,label,0),disabled_img_mods='')for i,label in row])
 for state,col in [('go','#38f882'),('stop','#f05658'),('done','#87939b'),('wait','#ffce52')]:
  for sel in range(2):
   im,dr=tile('',20,20,(0,0,0,0))
   dr.rounded_rectangle((0,0,19,19),radius=3,fill='#061721',outline='#ffffff' if sel else '#0c202c',width=2)
   dr.rectangle((3,3,16,16),fill=col)
   dr.line((3,3,16,3),fill='#f6ffff')
   for count in range(1,52):
    icon=im.copy()
    if count>1:
     from PIL import ImageDraw
     label=str(count) if count<51 else '+'
     ImageDraw.Draw(icon).text((9.5,9),label,font=font(11 if count<10 else 9),fill='#06101c',anchor='mm')
    finish('local'+state+str(sel)+'_'+str(count),icon)
 finish('emptyCell',tile('',20,20,(0,0,0,0))[0])
 controls=[at(dict(type='item',item=item('planBase','Regional map','images/plans/p13_0.png'),margin=0),0,0,860,400)]
 for i in range(860):
  controls.append(at(dict(type='item',item='mapcell'+str(i+1),margin=0),i%43*20,i//43*20,20,20))
 scene=dict(type='canvas',width=860,height=400,content=controls,margin=0)
 buttons=[]
 for c,t in [('planShow','All checks'),('planLoose','Unpinned'),('planZoom','Zoom 2x'),('planFollow','Auto scene')]:
  buttons.append(setting(c,t,100))
 arrows=[]
 for key,delta in [('Left',(-1,0)),('Up',(0,-1)),('Down',(0,1)),('Right',(1,0))]:
  imgs=[]
  for enabled in (0,1):
   im,pen=tile('',36,30,'#0b1a25')
   color='#9af4d0' if enabled else '#405465'
   pen.rounded_rectangle((1,2,34,27),4,fill='#204448' if enabled else '#132733',outline=color)
   dx,dy=delta
   def point(x,y):
    return 18+x*dx-y*dy,15+x*dy+y*dx
   pen.line([point(-6,0),point(6,0)],fill=color,width=2)
   pen.line([point(0,-6),point(6,0),point(0,6)],fill=color,width=2)
   imgs.append(finish('pan'+key+str(enabled),im))
  arrows.append(item('pan'+key,'Pan '+key.lower()+' at 2x',imgs[1],'button',disabled_img=imgs[0]))
 nav=dict(type='array',orientation='horizontal',margin=0,content=[board('planTitle',1,316,30),grid([arrows],36,30),grid([buttons],100,30)])
 return dict(title='Area maps',content=dict(type='array',orientation='horizontal',margin=0,content=[stack([grid(rows,95,25),nav,scene]),side]))
