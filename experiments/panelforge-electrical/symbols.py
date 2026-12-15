"""Electrical layout symbols shared by the drawing, the legend and the DXF block library.

Each symbol is a list of primitives in millimetres, model scale 1:1 (drawn for 1:50 sheets).
Wall devices: origin on the wall face, +y into the room, x along the wall.
Ceiling devices: origin at the device centre.
Primitives: ("line", x1, y1, x2, y2) | ("circle", cx, cy, r, filled) | ("arc", cx, cy, r, a0, a1, filled)
          | ("poly", points, closed, filled) | ("text", x, y, height, string, align)
"""
import math

CEIL = {"lighting_single", "lighting_spot", "exhaust_fan"}   # ceiling-mounted: not snapped to walls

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
