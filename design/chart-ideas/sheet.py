"""Several drawings on one sheet to look at.  python -I sheet.py out.png a.png b.png ..."""
import sys
from PIL import Image
ims=[Image.open(f).convert("RGB") for f in sys.argv[2:]]
W=1180; ims=[i.resize((W,int(i.height*W/i.width))) for i in ims]
cols=2; rows=[ims[i:i+cols] for i in range(0,len(ims),cols)]
H=sum(max(i.height for i in r)+14 for r in rows); s=Image.new("RGB",(cols*(W+14),H),(180,190,205)); y=0
for r in rows:
    x=0
    for i in r: s.paste(i,(x,y)); x+=W+14
    y+=max(i.height for i in r)+14
s.save(sys.argv[1]); print(s.size)
