"""Export the 4:3 portfolio cover from the same case snapshot as the film."""
import json,sys
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont

here=Path(__file__).resolve().parent
story=json.loads((here/'story-data.js').read_text().removeprefix('window.STORY = ').removesuffix(';\n'))
run=story['workflow']['latest'];case=story['ticket']
policy=next(e for e in run['evidence'] if e['kind']=='policy')
ledger=next(e for e in run['evidence'] if e['kind']=='billing_fact')
ink='#2e2a26';paper='#f4efe4';white='#fbf8f1';gold='#f6c555';rule='#b8ad99'
im=Image.new('RGB',(1000,750),paper);d=ImageDraw.Draw(im)
def font(sz,heavy=False):
    return ImageFont.truetype('/System/Library/Fonts/Avenir Next.ttc',sz,index=0 if heavy else 5)
def txt(x,y,s,sz,heavy=False,fill=ink):
    d.text((x,y),s,font=font(sz,heavy),fill=fill,anchor='lm')
txt(45,50,'Relay',42,True)
pill=d.textbbox((45,50),'Relay',font=font(42,True),anchor='lm')[2]+10
desk=d.textbbox((0,49),'Desk',font=font(39,True),anchor='lm')
d.rounded_rectangle((pill,21,pill+16+desk[2]-desk[0],78),6,fill=ink);txt(pill+8-desk[0],49,'Desk',39,True,white)
txt(734,49,'SUPPORT OPERATIONS',20,True)
d.line((45,106,955,106),fill=ink,width=3)
txt(46,179,'A BILLING CASE',21,True)
txt(42,265,'Was Maya',82,True);txt(42,356,'charged',82,True);txt(42,447,'twice?',82,True)
txt(47,569,'An evidence-led support desk',27)
for y,tag,title,note in [(170,policy['id'],'Policy','Check both payment entries.'),(343,ledger['id'],'Ledger','One captured. One pending.')]:
    d.rectangle((513,y+8,956,y+152),fill='#d8c9ab')
    d.rectangle((505,y,947,y+144),fill=white,outline=ink,width=2)
    txt(526,y+28,tag,19,True);txt(524,y+74,title,40,True);txt(526,y+118,note,24)
d.rectangle((505,523,947,590),fill=gold,outline=ink,width=2)
txt(524,556,'Human-reviewed handoff',29,True)
d.line((45,638,955,638),fill=ink,width=2)
txt(46,688,case['id']+'   /   '+run['recommendation']['queue'],24,True)
im.save(Path(sys.argv[1]))
