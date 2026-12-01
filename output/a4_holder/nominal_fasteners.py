"""Nominal M3 geometry and the project's head fastener schedule.

Dimensions from manufacturer drawings to DIN912/ISO4762, DIN934 and ISO7089.
Actual ordered fasteners have not been measured. Threads, fillets and tolerances
are deliberately excluded; this module proves neither thread fit nor strength.
"""
import math
import FreeCAD as App
import Part

V=App.Vector
DIMENSIONS={'thread_major':3,'pitch':.5,'head_diameter':5.5,'head_height':3,
    'socket_af':2.5,'socket_depth':1.3,'nut_af':5.5,'nut_height':2.4,
    'washer_id':3.2,'washer_od':7,'washer_thickness':.5}
SOURCES={
 'bolt':'https://www.accu.co.uk/metric-cap-head-screws/3820-SSCF-M3-12-A2',
 'nut':'https://www.accu.co.uk/api/product-datasheet?id=268686',
 'washer':'https://marketplacemedia.witglobal.net/source/marketplace/stmedia/wuerth/documents/documents/std.lang.all/29208645.pdf',
 'scope':'Nominal envelope dimensions, not confirmation of the supplied parts or their material.'}

def hex_prism(af,h,z=0):
    r=af/math.sqrt(3)
    pts=[V(r*math.cos(i*math.pi/3),r*math.sin(i*math.pi/3),z) for i in range(6)]
    return Part.Face(Part.makePolygon(pts+[pts[0]])).extrude(V(0,0,h))

def placed(shape,origin,axis):
    result=shape.copy()
    result.Placement=App.Placement(origin,App.Rotation(V(0,0,1),axis))
    return result

def bolt(length,under_head,axis):
    shape=Part.makeCylinder(1.5,length)
    shape=shape.fuse(Part.makeCylinder(2.75,3,V(0,0,-3)))
    shape=shape.cut(hex_prism(2.5,1.31,-3.01)).removeSplitter()
    return placed(shape,under_head,axis)

def nut(at,axis):
    shape=hex_prism(5.5,2.4).cut(Part.makeCylinder(1.5,3,V(0,0,-.3)))
    return placed(shape,at,axis)

def washer(at,axis):
    shape=Part.makeCylinder(3.5,.5).cut(Part.makeCylinder(1.6,1,V(0,0,-.2)))
    return placed(shape,at,axis)

def interference(a,b):
    if not a.BoundBox.intersect(b.BoundBox):return 0.0
    return a.common(b).Volume

def schedule(coords,toggle_rotation=0,guide_half_y=24,toggle_anchor_z=42,include_base=False,seat_captive_nuts=False,counterbalance_heads_outward=False):
    """Each record uses the under-head face and inward bolt-axis direction."""
    groups=[]
    def add(name,length,origin,axis,nut_at,far_washer=None,role='fixed',stage='frame'):
        groups.append({'id':name,'length':length,'origin':origin,'axis':axis,
            'nut_at':nut_at,'far_washer':far_washer,'role':role,'stage':stage})
    for row in coords:
        n=int(row['dot']);z=float(row['tier_z'])
        pp=V(float(row['pivot_x']),float(row['pivot_y']),z)
        ip=V(float(row['input_x']),float(row['input_y']),z)
        u=ip-pp;u.normalize();ax=V(-u.y,u.x,0)
        add(f'P{n}',20,pp-ax*7.7,ax,pp+ax*7.7,pp+ax*7.2,stage=f'pivot_row{(n-1)%3}')
        out=V(-3.2 if n<=3 else 3.2,float(row['cad_y']),z)
        xy=out+u*11
        add(f'K{n}',12,xy+V(0,0,5.5),V(0,0,-1),xy+V(0,0,-2.4 if seat_captive_nuts else -2.6),
            role=f'lever{n}',stage=f'keeper_row{(n-1)%3}')
    for i,(x,y) in enumerate([(-18,-guide_half_y),(-18,guide_half_y),(18,-guide_half_y),(18,guide_half_y)],1):
        add(f'G{i}',20,V(x,y,.5),V(0,0,-1),V(x,y,-15.8 if seat_captive_nuts else -16),stage='guides_before_carrier')
    for i,y in enumerate([-24,24],1):
        add(f'BR{i}',12,V(0,y,60.5),V(0,0,-1),V(0,y,53.8 if seat_captive_nuts else 53.4),stage='top_bridge')
        direction=-1 if counterbalance_heads_outward and i==2 else 1
        add(f'CW{i}',20,V(33,y-direction*7.7,8.2),V(0,direction,0),V(33,y+direction*7.7,8.2),
            V(33,y+direction*7.2,8.2),stage='counterbalance_before_carrier')
        for letter,by in [('A',y-8),('B',y+8)]:
            add(f'WC{i}{letter}',12,V(73,by,36.7),V(0,0,-1),V(73,by,30.8 if seat_captive_nuts else 30.6),
                role=f'balance{i}',stage='weight_cover')
    sep=2*math.sqrt(225-.6**2);bz=toggle_anchor_z-sep;kz=toggle_anchor_z-sep/2
    rotation=App.Rotation(V(0,0,1),toggle_rotation)
    def tv(p):return rotation.multVec(p)
    add('TA',20,tv(V(0,-7.5,toggle_anchor_z)),tv(V(0,1,0)),tv(V(0,3.1,toggle_anchor_z)),tv(V(0,2.6,toggle_anchor_z)),stage='upper_toggle')
    add('TB',20,tv(V(0,-3.1,bz)),tv(V(0,1,0)),tv(V(0,7.5,bz)),tv(V(0,7,bz)),role='die',stage='lower_toggle')
    add('TK',20,tv(V(.6,-4.9,kz)),tv(V(0,1,0)),tv(V(.6,4.9,kz)),tv(V(.6,4.4,kz)),role='knee',stage='knee')
    if include_base:
        for i,(x,y) in enumerate([(-50,-44),(-50,44),(50,-44),(50,44)],1):
            add(f'FM{i}',20,V(x,y,-131.5),V(0,0,-1),V(x,y,-141.5),V(x,y,-141),stage='base_underside')
        for i,(x,y) in enumerate([(-140,-100),(-140,100),(220,-100),(220,100)],1):
            add(f'FT{i}',20,V(x,y,-134.5),V(0,0,-1),V(x,y,-141),stage='feet')
    return groups

def populate(doc,groups):
    """Return individual parts plus source records. Every object is one solid."""
    parts=[]
    for g in groups:
        members=[('Bolt',bolt(g['length'],g['origin'],g['axis']),f"M3x{g['length']}"),
                 ('Nut',nut(g['nut_at'],g['axis']),'M3 nut'),
                 ('WasherHead',washer(g['origin'],g['axis']),'M3 washer')]
        if g['far_washer'] is not None:
            members.append(('WasherNut',washer(g['far_washer'],g['axis']),'M3 washer'))
        for member,shape,item in members:
            assert shape.isValid() and len(shape.Solids)==1,(g['id'],member)
            o=doc.addObject('PartDesign::Feature',g['id']+'_'+member)
            o.Shape=shape
            for prop,value in [('Kind','hardware_nominal'),('GroupID',g['id']),('MotionRole',g['role']),
                ('PartType',item),('Evidence','Nominal standard envelope; supplied fasteners not measured'),
                ('Release','REVIEW ONLY - NO FABRICATION APPROVAL')]:
                o.addProperty('App::PropertyString',prop,'Fastener');setattr(o,prop,value)
            # No ViewObject is available in the separate headless process.
            parts.append(o)
    return parts

def serial_group(g):
    return {k:([v.x,v.y,v.z] if isinstance(v,App.Vector) else v) for k,v in g.items()}
