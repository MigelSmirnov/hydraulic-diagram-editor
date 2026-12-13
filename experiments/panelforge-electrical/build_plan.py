#!/usr/bin/env python3
"""PanelForge plan -> aligned plan JSON + electrical layout drawing (DXF, A3 PDF 1:50).

usage: build_plan.py PLAN.pfplan.json WALLS.json CONFIG.json OUT_DIR [DATE]

Model space is millimetres 1:1; devices are block INSERTs; the A3 sheet is a paperspace
layout with a 1:50 viewport. The PDF is drawn from the same primitives, fully vector."""
import json,math,sys,collections,datetime
from pathlib import Path
import ezdxf
from ezdxf.enums import TextEntityAlignment
from reportlab.pdfgen import canvas
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
OUT=Path(sys.argv[4]);OUT.mkdir(parents=True,exist_ok=True)
doc_json=json.load(open(sys.argv[1],encoding='utf8'));plan=doc_json['plan']
W=json.load(open(sys.argv[2],encoding='utf8'));IW,IH=W['size']           # background size in mm
CFG=json.load(open(sys.argv[3],encoding='utf8'));TPX=CFG['mm_per_px']/4   # mm per trace unit
DATE=sys.argv[5] if len(sys.argv)>5 else datetime.date.today().strftime('%d.%m.%Y')
# ---- group edits from the config: extra lines, re-assignment by item id prefix, switch keys
LC=CFG.get('lines',{})
plan['lines']+=[l for l in LC.get('add',[]) if l['id'] not in {x['id'] for x in plan['lines']}]
def by_prefix(pfx):
    hits=[i for i in plan['items'] if i['id'].startswith(pfx)]
    assert len(hits)==1,f'item id prefix {pfx}: {len(hits)} matches'
    return hits[0]
for lid,ids in LC.get('assign',{}).items():
    for pfx in ids:by_prefix(pfx)['lineId']=lid
for pfx,sl in LC.get('switch_lines',{}).items():by_prefix(pfx)['switchLines']=sl
ROOM=LC.get('rooms',{})
LINES={l['id']:l for l in plan['lines']}
CEIL={'lighting_single','lighting_spot','exhaust_fan'}
# ---------------------------------------------------------------- 1. alignment
TOL=60.0
def align(items,key,scale):
    order=sorted(items,key=lambda i:i[key]);groups=[[order[0]]]
    for it in order[1:]:
        same=it.get('blockId') and any(g.get('blockId')==it['blockId'] for g in groups[-1])
        (groups[-1].append(it) if (it[key]-groups[-1][0][key])*scale<=TOL and not same else groups.append([it]))
    for g in groups:
        if len(g)>1:
            m=sum(i[key] for i in g)/len(g)
            for i in g:i[key]=m
orig={i['id']:(i['u'],i['v']) for i in plan['items']}
for kind in (True,False):
    its=[i for i in plan['items'] if (i['type'] in CEIL)==kind]
    align(its,'u',IW);align(its,'v',IH)
blocks=collections.defaultdict(list)
for i in plan['items']:
    if i.get('blockId'):blocks[i['blockId']].append(i)
for g in blocks.values():                      # blocks stay rigid: restore the shared axis
    for k,j in (('u',0),('v',1)):
        if len({orig[i['id']][j] for i in g})==1:
            m=sum(i[k] for i in g)/len(g)
            for i in g:i[k]=m
moved=[(i['type'],round(math.hypot((i['u']-orig[i['id']][0])*IW,(i['v']-orig[i['id']][1])*IH))) for i in plan['items']]
json.dump(doc_json,open(OUT/'plan-aligned.pfplan.json','w'),separators=(',',':'),ensure_ascii=False)
# ---------------------------------------------------------------- 2. geometry helpers
def T(x,y):return (IH-y,IW-x)                 # image mm -> sheet model mm (plan turned as in the app)
walls=[[T(*p) for p in w['pts']] for w in W['walls']]
edges=[(a,b) for w in walls for a,b in zip(w,w[1:]+w[:1])]
def nearest(p):
    best=None
    for k,(a,b) in enumerate(edges):
        dx,dy=b[0]-a[0],b[1]-a[1];L2=dx*dx+dy*dy
        t=max(0,min(1,((p[0]-a[0])*dx+(p[1]-a[1])*dy)/L2))
        q=(a[0]+t*dx,a[1]+t*dy);d=math.hypot(p[0]-q[0],p[1]-q[1])
        if best is None or d<best[0]:best=(d,k,t,q)
    return best
# ---------------------------------------------------------------- 3. symbols (local: origin on wall, +y into room)
def sock(n,filled=False):
    r=100;p=[('arc',0,0,r,0,180,filled),('line',-r,0,r,0),('line',-r-25,r,r+25,r)]
    for k in range(n):
        x=(k-(n-1)/2)*45;p.append(('line',x,r,x,r+95))
    return p
def switch(n):
    p=[('circle',0,80,40,True)];a=math.radians(55);ux,uy=math.cos(a),math.sin(a);L=190
    ex,ey=ux*L,80+uy*L;p.append(('line',ux*40,80+uy*40,ex,ey))
    for k in range(n):
        bx,by=ex-ux*45*k,ey-uy*45*k;p.append(('line',bx,by,bx+uy*65,by-ux*65))
    return p
def box(t):return [('poly',[(-130,0),(130,0),(130,210),(-130,210)],True,False),('text',0,105,95,t,'c')]
X=110*math.sqrt(.5)
SYM={'socket_single':sock(1),'socket_double':sock(2),'socket_triple':sock(3),'socket_quadruple':sock(4),
 'kitchen_socket':sock(1),'bathroom_socket':sock(1,True),'switch':switch(1),'switch_double':switch(2),
 'washing_machine':box('СМ'),'refrigerator':box('ХЛ'),'air_conditioner':box('КН'),
 'lighting_single':[('circle',0,0,110,False),('line',-X,-X,X,X),('line',-X,X,X,-X)],
 'lighting_spot':[('circle',0,0,75,False),('circle',0,0,28,True)],
 'exhaust_fan':[('circle',0,0,110,False),('poly',[(0,0),(-80,45),(-80,-45)],True,True),('poly',[(0,0),(80,45),(80,-45)],True,True)]}
NAMES={'socket_single':'Розетка одинарная с з/к','socket_double':'Розетка двойная','socket_triple':'Розетка тройная','socket_quadruple':'Розетка четверная',
 'kitchen_socket':'Розетка кухонная (фартук)','bathroom_socket':'Розетка влагозащищённая IP44','switch':'Выключатель одноклавишный','switch_double':'Выключатель двухклавишный',
 'lighting_single':'Светильник потолочный','lighting_spot':'Светильник точечный','exhaust_fan':'Вентилятор вытяжной',
 'washing_machine':'Вывод: стиральная машина','refrigerator':'Вывод: холодильник','air_conditioner':'Вывод: кондиционер'}
def layer_of(it):
    if it['type'] in CEIL or it['type']=='switch':return 'EL_'+(it.get('lineId') or 'NOLINE')
    if it['type']=='switch_double':return 'EL_SWITCH_MULTI'
    return 'EL_APPLIANCES' if it['type'] in('washing_machine','refrigerator','air_conditioner') else 'EL_SOCKETS'
def hexrgb(h):return tuple(int(h[i:i+2],16) for i in (1,3,5))
LAYERS={'WALLS':(20,20,20),'WINDOWS':(70,110,160),'ROOMS':(150,60,60),'DIMENSIONS':(60,60,60),'EL_SOCKETS':(15,110,125),'EL_APPLIANCES':(15,110,125),
 'EL_SWITCH_MULTI':(40,40,40),'EL_NOLINE':(120,120,120),'SHEET':(0,0,0)}
for l in LINES.values():
    c=hexrgb(l['color']);LAYERS['EL_'+l['id']]=tuple(int(v*.82) for v in c);LAYERS['LINK_'+l['id']]=tuple(int(v*.82) for v in c)
# ---------------------------------------------------------------- 4. place items
placed=[];warn=[]
for it in plan['items']:
    p=T(it['u']*IW,it['v']*IH)
    if it['type'] in CEIL:placed.append(dict(it=it,p=p,rot=0.0,pos=p));continue
    d,k,t,q=nearest(p);a,b=edges[k];L=math.hypot(b[0]-a[0],b[1]-a[1])
    n=((p[0]-q[0])/d,(p[1]-q[1])/d) if d>1 else (-(b[1]-a[1])/L,(b[0]-a[0])/L)
    ex,ey=(b[0]-a[0])/L,(b[1]-a[1])/L
    if abs(n[0]*ex+n[1]*ey)>.3:n=(-(ey),ex) if (-(ey)*(p[0]-q[0])+ex*(p[1]-q[1]))>=0 else (ey,-ex)
    placed.append(dict(it=it,p=p,k=k,s=t*L,L=L,q=q,n=n,d=d))
    if d>450:warn.append(f"{it['type']} далеко от стены ({d:.0f} мм)")
# de-overlap along each wall face
PITCH=225;byface=collections.defaultdict(list)
for o in placed:
    if 'k' in o:byface[(o['k'],round(o['n'][0]),round(o['n'][1]))].append(o)
stacked=0
for g in byface.values():
    g.sort(key=lambda o:o['s'])
    for i in range(1,len(g)):
        if g[i]['s']-g[i-1]['s']<60 and not g[i]['it'].get('blockId'):stacked+=1
    for _ in range(40):
        ok=True
        for i in range(1,len(g)):
            gap=g[i]['s']-g[i-1]['s']
            if gap<PITCH-.5:
                sh=(PITCH-gap)/2;g[i-1]['s']-=sh;g[i]['s']+=sh;ok=False
        if ok:break
    lo=min(o['s'] for o in g);hi=max(o['s'] for o in g);L=g[0]['L']
    sh=(120-lo) if lo<120 and L>300 else ((L-120-hi) if hi>L-120 and L>300 else 0)
    for o in g:
        o['s']+=sh;a,b=edges[o['k']];t=o['s']/o['L']
        o['pos']=(a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t);o['rot']=math.degrees(math.atan2(o['n'][1],o['n'][0]))-90
# ---------------------------------------------------------------- 5. drawing model (primitives)
MODEL=[];PAPER=[]   # (kind, layer, data...)
def xf(pos,rot,x,y):
    c,s=math.cos(math.radians(rot)),math.sin(math.radians(rot));return (pos[0]+x*c-y*s,pos[1]+x*s+y*c)
for w in walls:MODEL.append(('poly','WALLS',w,True,(225,225,225),35))
for x0,y0,x1,y1 in W['windows']:
    c=[T(x0,y0),T(x1,y0),T(x1,y1),T(x0,y1)];MODEL.append(('poly','WINDOWS',c,True,(255,255,255),18))
    if abs(c[0][0]-c[1][0])>abs(c[0][1]-c[1][1]) or True:
        (ax,ay),(bx,by),(cx,cy),(dx,dy)=c
        if abs(x1-x0)>abs(y1-y0):MODEL.append(('line','WINDOWS',((ax+dx)/2,(ay+dy)/2),((bx+cx)/2,(by+cy)/2),18))
        else:MODEL.append(('line','WINDOWS',((ax+bx)/2,(ay+by)/2),((cx+dx)/2,(cy+dy)/2),18))
for num,(x,y) in CFG.get('room_labels',{}).items():
    p=T(x*TPX,y*TPX);MODEL.append(('circle','ROOMS',p,130,False,13));MODEL.append(('text','ROOMS',p,150,str(num),'c'))
for rn in CFG.get('room_names',[]):MODEL.append(('text','ROOMS',T(rn['at'][0]*TPX,rn['at'][1]*TPX),105,rn['text'],'c'))
INSERTS=[]
for o in placed:
    it=o['it'];INSERTS.append((it['type'],layer_of(it),o['pos'],o['rot']))
    lab=None
    if it['type']=='switch_double':
        sl=it.get('switchLines') or {};lab='/'.join((sl.get(k) or '?').replace('L','') for k in('left','right'))
    elif it['type'] in CEIL or it['type']=='switch':lab=(it.get('lineId') or '?').replace('L','')
    if lab:
        lp=(o['pos'][0]+150,o['pos'][1]+120) if it['type'] in CEIL else xf(o['pos'],o['rot'],-150,300)
        MODEL.append(('text',layer_of(it),lp,100,lab,'c'))
# links: shortest tree inside each lighting group, then manual edits from the config
nodes=collections.defaultdict(dict);NODE={}
for o in placed:
    it=o['it'];light=it['type'] in CEIL;c=o['pos'] if light else xf(o['pos'],o['rot'],0,80)
    if it['type']=='switch_double':lids=sorted({v for v in (it.get('switchLines') or {}).values() if v})
    elif light or it['type']=='switch':lids=[it['lineId']] if it.get('lineId') else []
    else:lids=None
    NODE[it['id']]=dict(id=it['id'],pos=c,kind='s' if lids is None else ('l' if light else 'w'),lines=lids or [])
    for v in lids or []:nodes[v][it['id']]=(c,light)
LINKS=[]                                   # (line, id_a, id_b)
for lid,ns in nodes.items():
    ids=list(ns)
    if len(ids)<2 or not any(ns[i][1] for i in ids):continue
    intree=[next(i for i in ids if ns[i][1])];rest=[i for i in ids if i not in intree]
    while rest:
        d,i,j=min((math.dist(ns[i][0],ns[j][0])+(0 if ns[i][1] else 1e5),i,j) for i in intree for j in rest)
        LINKS.append((lid,i,j));intree.append(j);rest.remove(j)
def full(pfx):
    hits=[k for k in NODE if k.startswith(pfx)];assert len(hits)==1,f'link edit: id prefix {pfx} has {len(hits)} matches';return hits[0]
LE=CFG.get('links',{})
for pa,pb in LE.get('remove',[]):
    ia,ib=full(pa),full(pb);n=len(LINKS);LINKS=[l for l in LINKS if {l[1],l[2]}!={ia,ib}]
    assert len(LINKS)<n,f'link edit: no link {pa} - {pb} to remove'
for pa,pb in LE.get('add',[]):
    ia,ib=full(pa),full(pb);common=[v for v in NODE[ia]['lines'] if v in NODE[ib]['lines']]
    assert common,f'link edit: {pa} and {pb} share no lighting group'
    if not any({l[1],l[2]}=={ia,ib} for l in LINKS):LINKS.append((common[0],ia,ib))
for pa,pb in LE.get('flip',[]):             # bend the arc to the other side = swap its ends
    ia,ib=full(pa),full(pb);n=[k for k,l in enumerate(LINKS) if {l[1],l[2]}=={ia,ib}]
    assert n,f'link edit: no link {pa} - {pb} to flip'
    LINKS[n[0]]=(LINKS[n[0]][0],LINKS[n[0]][2],LINKS[n[0]][1])
for lid,i,j in LINKS:
    a,b=NODE[i]['pos'],NODE[j]['pos'];L=math.dist(a,b);h=.12*L;nx,ny=-(b[1]-a[1])/L,(b[0]-a[0])/L;pts=[]
    for k in range(17):
        t=k/16;pts.append((a[0]+(b[0]-a[0])*t+nx*h*4*t*(1-t),a[1]+(b[1]-a[1])*t+ny*h*4*t*(1-t)))
    MODEL.append(('dash','LINK_'+lid,pts,13))
json.dump({'nodes':[dict(n,pos=[round(v) for v in n['pos']]) for n in NODE.values()],'links':[list(l) for l in LINKS],
 'colors':{l['id']:l['color'] for l in plan['lines']}},open(OUT/'links.json','w'),ensure_ascii=False)
# overall dimensions (from the traced wall model)
xs=[p[0] for w in walls for p in w];ys=[p[1] for w in walls for p in w]
x0,x1,y0=min(xs),max(xs),min(ys);ymain,ytop=min(ys),max(ys)
DIMS=[((x0,y0),(x1,y0),-420,'h'),((x0,ymain),(x0,ytop),-420,'v')]
# ---------------------------------------------------------------- 6. sheet (paper mm, A3 landscape)
SC=50.0;OX,OY=38.0,112.0
def M2P(p):return (OX+p[0]/SC,OY+p[1]/SC)
P=PAPER
P.append(('poly','SHEET',[(20,5),(415,5),(415,292),(20,292)],True,None,50))
LX=262;P.append(('line','SHEET',(LX,5),(LX,292),25))
P.append(('text','SHEET',(LX+5,283),4.2,'Условные обозначения','l'))
cnt=collections.Counter(i['type'] for i in plan['items']);y=274
LEG=[]
for t in ['socket_single','socket_double','socket_triple','socket_quadruple','kitchen_socket','bathroom_socket','switch','switch_double','lighting_single','lighting_spot','exhaust_fan','washing_machine','refrigerator','air_conditioner']:
    if not cnt[t]:continue
    LEG.append((t,(LX+12,y-(1.2 if t not in CEIL else -1.5))));P.append(('text','SHEET',(LX+22,y),2.9,NAMES[t],'l'));P.append(('text','SHEET',(410,y),2.9,f'{cnt[t]} шт.','r'));y-=8.4
y-=1;P.append(('line','SHEET',(LX,y+3),(415,y+3),18));y-=4
P.append(('text','SHEET',(LX+5,y),4.2,'Группы освещения','l'));y-=7.5
P.append(('text','SHEET',(LX+5,y),2.6,'Гр.','l'));P.append(('text','SHEET',(LX+28,y),2.6,'Помещение','l'));P.append(('text','SHEET',(LX+68,y),2.6,'Свет.','l'));P.append(('text','SHEET',(LX+90,y),2.6,'Вент.','l'));P.append(('text','SHEET',(LX+112,y),2.6,'Клавиши','l'));y-=2
P.append(('line','SHEET',(LX+4,y),(411,y),13));y-=5
keys=collections.Counter()
for i in plan['items']:
    if i['type']=='switch' and i.get('lineId'):keys[i['lineId']]+=1
    if i['type']=='switch_double':
        for v in (i.get('switchLines') or {}).values():keys[v or 'none']+=1
for lid,l in LINES.items():
    nl=sum(1 for i in plan['items'] if i.get('lineId')==lid and i['type'].startswith('lighting'));nf=sum(1 for i in plan['items'] if i.get('lineId')==lid and i['type']=='exhaust_fan')
    P.append(('rect','LINK_'+lid,(LX+5,y-.6),(8,3)));P.append(('text','SHEET',(LX+15,y),2.9,lid,'l'))
    P.append(('text','SHEET',(LX+28,y),2.9,ROOM.get(lid,'–'),'l'));P.append(('text','SHEET',(LX+71,y),2.9,str(nl),'l'));P.append(('text','SHEET',(LX+93,y),2.9,str(nf) if nf else '–','l'));P.append(('text','SHEET',(LX+117,y),2.9,str(keys[lid]),'l'));y-=5.6
y-=1;P.append(('line','SHEET',(LX,y+3),(415,y+3),18));y-=4
P.append(('text','SHEET',(LX+5,y),4.2,'Примечания','l'));y-=7
nosock=sum(1 for i in plan['items'] if i['type'] not in CEIL and 'switch' not in i['type'] and not i.get('lineId'))
NOTES=[f"Привязка: подложка плана, {CFG['mm_per_px']} мм/пикс. Размеры ±50 мм,",'уточнить по месту.',
 'Настенные приборы посажены на ближайшую грань стены;','стоявшие «стопкой» разведены вдоль стены.']
if nosock:NOTES.append(f'Розетки и выводы без группы: {nosock} шт.')
if keys['none']:NOTES.append(f"Клавиш выключателей без группы: {keys['none']}.")
NOTES+=CFG.get('notes',[])+['Цифра у прибора — номер группы освещения.']
for n in NOTES:P.append(('text','SHEET',(LX+5,y),2.5,'· '+n if n[0].isupper() else '  '+n,'l'));y-=4.6
# title block
P.append(('line','SHEET',(LX,30),(415,30),25));P.append(('line','SHEET',(350,5),(350,30),18));P.append(('line','SHEET',(350,17.5),(415,17.5),18))
TT=CFG.get('title',['План расположения','электрооборудования'])
P.append(('text','SHEET',(LX+5,21),4.6,TT[0],'l'));P.append(('text','SHEET',(LX+5,13.5),4.6,TT[-1] if len(TT)>1 else '','l'))
P.append(('text','SHEET',(LX+5,7.5),2.4,'Источник: план PanelForge · черновик','l'))
P.append(('text','SHEET',(354,22),3.6,'М 1:50   А3','l'));P.append(('text','SHEET',(354,9.5),3.6,DATE,'l'))
# ---------------------------------------------------------------- 7. DXF backend
dxf=ezdxf.new('R2010',setup=True);dxf.header['$INSUNITS']=4;dxf.header['$LTSCALE']=50
dxf.styles.new('CYR',dxfattribs={'font':'arial.ttf'})
for name,c in LAYERS.items():
    ly=dxf.layers.new(name);ly.rgb=c
    if name.startswith('LINK_'):ly.dxf.linetype='DASHED'
msp=dxf.modelspace()
def emit(sp,prim,scale=1.0,pos=(0,0),rot=0.0,layer=None,block=False):
    k=prim[0]
    if k=='line':sp.add_line(prim[1:3],prim[3:5],dxfattribs={'layer':'0'})
    elif k=='circle':
        sp.add_circle(prim[1:3],prim[3],dxfattribs={'layer':'0'})
        if prim[4]:
            h=sp.add_hatch(dxfattribs={'layer':'0'});h.paths.add_edge_path().add_arc(prim[1:3],prim[3],0,360)
    elif k=='arc':
        sp.add_arc(prim[1:3],prim[3],prim[4],prim[5],dxfattribs={'layer':'0'})
        if prim[6]:
            h=sp.add_hatch(dxfattribs={'layer':'0'});ep=h.paths.add_edge_path();ep.add_arc(prim[1:3],prim[3],prim[4],prim[5]);ep.add_line((prim[1]-prim[3],prim[2]),(prim[1]+prim[3],prim[2]))
    elif k=='poly':
        sp.add_lwpolyline(prim[1],close=prim[2],dxfattribs={'layer':'0'})
        if prim[3]:sp.add_hatch(dxfattribs={'layer':'0'}).paths.add_polyline_path(prim[1],is_closed=True)
    elif k=='text':sp.add_text(prim[4],height=prim[3],dxfattribs={'layer':'0','style':'CYR'}).set_placement(prim[1:3],align=TextEntityAlignment.MIDDLE_CENTER)
for t,prims in SYM.items():
    b=dxf.blocks.new('EL_'+t.upper())
    for pr in prims:emit(b,pr)
def dxf_prims(sp,prims):
    for pr in prims:
        k,ly=pr[0],pr[1]
        if k=='poly':
            e=sp.add_lwpolyline(pr[2],close=pr[3],dxfattribs={'layer':ly,'lineweight':pr[5]})
            if ly=='WALLS':
                h=sp.add_hatch(dxfattribs={'layer':ly});h.rgb=(200,200,200);h.paths.add_polyline_path(pr[2],is_closed=True)
        elif k=='line':sp.add_line(pr[2],pr[3],dxfattribs={'layer':ly,'lineweight':pr[4]})
        elif k=='dash':sp.add_lwpolyline(pr[2],dxfattribs={'layer':ly})
        elif k=='circle':sp.add_circle(pr[2],pr[3],dxfattribs={'layer':ly})
        elif k=='rect':
            (x,y),(w,h)=pr[2],pr[3];hh=sp.add_hatch(dxfattribs={'layer':ly});hh.paths.add_polyline_path([(x,y),(x+w,y),(x+w,y+h),(x,y+h)],is_closed=True)
        elif k=='text':
            al={'c':TextEntityAlignment.MIDDLE_CENTER,'l':TextEntityAlignment.LEFT,'r':TextEntityAlignment.RIGHT}[pr[5]]
            sp.add_text(pr[4],height=pr[3],dxfattribs={'layer':ly,'style':'CYR'}).set_placement(pr[2],align=al)
dxf_prims(msp,MODEL)
for t,ly,pos,rot in INSERTS:msp.add_blockref('EL_'+t.upper(),pos,dxfattribs={'layer':ly,'rotation':rot})
dxf.dimstyles.new('EL_50',dxfattribs={'dimtxt':125,'dimasz':100,'dimexo':75,'dimexe':75,'dimgap':40,'dimdec':0,'dimtad':1,'dimtxsty':'CYR'})
for a,b,off,o in DIMS:
    base=((a[0]+b[0])/2,a[1]+off) if o=='h' else (a[0]+off,(a[1]+b[1])/2)
    msp.add_linear_dim(base=base,p1=a,p2=b,angle=0 if o=='h' else 90,dimstyle='EL_50',dxfattribs={'layer':'DIMENSIONS'}).render()
sheet=dxf.layouts.new('A3_1_50');sheet.page_setup(size=(420,297),margins=(0,0,0,0),units='mm')
vw,vh=238,200;vc=(22+vw/2,90+vh/2)
sheet.add_viewport(center=vc,size=(vw,vh),view_center_point=((vc[0]-OX)*SC,(vc[1]-OY)*SC),view_height=vh*SC,status=2)
dxf_prims(sheet,PAPER)
for t,pos in LEG:sheet.add_blockref('EL_'+t.upper(),pos,dxfattribs={'layer':'EL_SOCKETS','xscale':1/SC,'yscale':1/SC})
dxf.saveas(OUT/'electrical_plan_A3_1_50.dxf')
chk=ezdxf.readfile(OUT/'electrical_plan_A3_1_50.dxf');assert len(chk.modelspace().query('INSERT'))==len(plan['items'])
# ---------------------------------------------------------------- 8. PDF backend (vector, true 1:50)
import matplotlib.font_manager as fm   # any Cyrillic TTF; DejaVu ships with matplotlib
pdfmetrics.registerFont(TTFont('DV',fm.findfont('DejaVu Sans')))
c=canvas.Canvas(str(OUT/'electrical_plan_A3_1_50.pdf'),pagesize=(420*mm,297*mm));c.setTitle(' '.join(TT)+' 1:50')
def col(ly):
    r,g,b=LAYERS[ly];c.setStrokeColorRGB(r/255,g/255,b/255);c.setFillColorRGB(r/255,g/255,b/255)
def path(pts,close=False,fill=None,lw=.18,dash=None):
    c.setLineWidth(lw*mm);c.setDash(dash or [])
    p=c.beginPath();p.moveTo(pts[0][0]*mm,pts[0][1]*mm)
    for q in pts[1:]:p.lineTo(q[0]*mm,q[1]*mm)
    if close:p.close()
    c.drawPath(p,stroke=1,fill=1 if fill else 0);c.setDash([])
def text(pos,h,s,al):
    c.setFont('DV',h*mm/0.72);x,y=pos[0]*mm,pos[1]*mm
    if al=='c':c.drawCentredString(x,y-h*mm*.36,s)
    elif al=='r':c.drawRightString(x,y,s)
    else:c.drawString(x,y,s)
def arcpts(cx,cy,r,a0,a1,n=40):return [(cx+r*math.cos(math.radians(a0+(a1-a0)*i/n)),cy+r*math.sin(math.radians(a0+(a1-a0)*i/n))) for i in range(n+1)]
def pdf_prims(prims,tr,s):
    for pr in prims:
        k,ly=pr[0],pr[1];col(ly)
        if k=='poly':
            if pr[4]:c.setFillColorRGB(*[v/255 for v in pr[4]])
            path([tr(p) for p in pr[2]],pr[3],pr[4],pr[5]/100)
        elif k=='line':path([tr(pr[2]),tr(pr[3])],lw=pr[4]/100)
        elif k=='dash':path([tr(p) for p in pr[2]],lw=.2,dash=[1.6*mm,1.1*mm])
        elif k=='circle':
            c.setFillColorRGB(1,1,1);path([tr(p) for p in arcpts(*pr[2],pr[3],0,360)],True,True,.13)
        elif k=='rect':(x,y),(w,h)=pr[2],pr[3];c.rect(x*mm,y*mm,w*mm,h*mm,stroke=0,fill=1)
        elif k=='text':
            if ly=='ROOMS' and len(pr[4])>2:      # room name: white plate so links do not strike it through
                q=tr(pr[2]);w=pdfmetrics.stringWidth(pr[4],'DV',pr[3]*s*mm/0.72)/mm+1;h=pr[3]*s*1.5
                c.setFillColorRGB(1,1,1);c.rect((q[0]-w/2)*mm,(q[1]-h/2)*mm,w*mm,h*mm,stroke=0,fill=1);col(ly)
            text(tr(pr[2]),pr[3]*s,pr[4],pr[5])
def pdf_symbol(t,ly,pos,rot,s,o=lambda p:p):
    col(ly);tr=lambda x,y:o(xf(pos,rot,x*s,y*s));lw=.25
    for pr in SYM[t]:
        k=pr[0]
        if k=='line':path([tr(*pr[1:3]),tr(*pr[3:5])],lw=lw)
        elif k=='circle':
            if not pr[4]:c.setFillColorRGB(1,1,1)
            path([tr(*p) for p in arcpts(pr[1],pr[2],pr[3],0,360)],True,True,lw);col(ly)
        elif k=='arc':
            if not pr[6]:c.setFillColorRGB(1,1,1)
            path([tr(*p) for p in arcpts(pr[1],pr[2],pr[3],pr[4],pr[5])],True,True,lw);col(ly)
        elif k=='poly':
            if not pr[3]:c.setFillColorRGB(1,1,1)
            path([tr(*p) for p in pr[1]],pr[2],True,lw);col(ly)
        elif k=='text':text(o(xf(pos,rot,pr[1]*s,pr[2]*s)),pr[3]*s/SC if o is not IDT else pr[3]*s,pr[4],'c')
IDT=lambda p:p
pdf_prims([p for p in MODEL if p[1] in('WALLS','WINDOWS')],M2P,1/SC)
pdf_prims([p for p in MODEL if p[0]=='dash'],M2P,1/SC)
for t,ly,pos,rot in INSERTS:pdf_symbol(t,ly,pos,rot,1.0,M2P)
pdf_prims([p for p in MODEL if p[1] not in('WALLS','WINDOWS') and p[0]!='dash'],M2P,1/SC)
col('DIMENSIONS')
for a,b,off,o in DIMS:
    if o=='h':
        A,B=M2P((a[0],a[1]+off)),M2P((b[0],a[1]+off));path([A,B],lw=.13)
        for e,q in((a,A),(b,B)):path([M2P(e),(q[0],q[1]-1.5)],lw=.13);path([(q[0]-1,q[1]-1),(q[0]+1,q[1]+1)],lw=.25)
        text(((A[0]+B[0])/2,A[1]+2.6),2.6,f'{abs(b[0]-a[0]):.0f}','c')
    else:
        A,B=M2P((a[0]+off,a[1])),M2P((a[0]+off,b[1]));path([A,B],lw=.13)
        for e,q in((a,A),(b,B)):path([M2P(e),(q[0]-1.5,q[1])],lw=.13);path([(q[0]-1,q[1]-1),(q[0]+1,q[1]+1)],lw=.25)
        c.saveState();c.translate((A[0]-2.6)*mm,(A[1]+B[1])/2*mm);c.rotate(90);text((0,0),2.6,f'{abs(b[1]-a[1]):.0f}','c');c.restoreState()
pdf_prims(PAPER,IDT,1.0)
for t,pos in LEG:pdf_symbol(t,'EL_SOCKETS' if t not in CEIL and 'switch' not in t else 'SHEET',pos,0,1/SC,IDT)
c.showPage();c.save()
rep={'items':len(plan['items']),'aligned_items':sum(1 for _,m in moved if m>0),'max_shift_mm':max(m for _,m in moved),'stacked_pairs_spread':stacked,
 'wall_distance_mm':{'median':sorted(o['d'] for o in placed if 'd' in o)[len([o for o in placed if 'd' in o])//2],'max':max(o['d'] for o in placed if 'd' in o)},
 'warnings':warn,'overall_mm':[round(x1-x0),round(ytop-ymain)]}
json.dump(rep,open(OUT/'report.json','w'),ensure_ascii=False,indent=1);print(json.dumps(rep,ensure_ascii=False))
