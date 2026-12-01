"""Hidden-line drawings generated from the saved RevD BReps, without GUI/AI.

Exploded translations and deliberately clipped source shapes are recorded.
The illustrations show proposed parts, never unknown supplier geometry.
"""
import json, math, time, hashlib
from pathlib import Path
from xml.etree import ElementTree as ET
import FreeCAD as App
import Part, TechDraw

ROOT=Path('C:/CES2026')
CAD=ROOT/'output/freecad/head_revD'
OUT=ROOT/'output/head_revD/assets'
OUT.mkdir(parents=True,exist_ok=True)
doc=App.openDocument(str(CAD/'head_fastened_revD.FCStd'))
V=App.Vector
objects={o.Name:o for o in doc.Objects if hasattr(o,'Shape')}
manifest=[]
groups={g['id']:g for g in json.loads((CAD/'build_review.json').read_text())['fastener_groups']}

def item(name,shift=(0,0,0),clip=None):
    source=objects[name].Shape
    shape=source.copy()
    if clip:
        x0,y0,z0,x1,y1,z1=clip
        shape=shape.common(Part.makeBox(x1-x0,y1-y0,z1-z0,V(x0,y0,z0)))
    assert not shape.isNull() and shape.Volume>0,name
    shape.translate(V(*shift))
    return {'name':name,'shape':shape,'shift':list(shift),'clip':clip}

def hw(group,spread=0):
    axis=V(*groups[group]['axis'])
    result=[]
    for name in objects:
        if not name.startswith(group+'_'):continue
        factor={'Bolt':-2,'WasherHead':-1,'WasherNut':1,'Nut':2}[name[len(group)+1:]]
        delta=axis*(spread*factor)
        result.append(item(name,(delta.x,delta.y,delta.z)))
    return result

def orient_hardware(name,group,point,target_axis=(0,0,-1)):
    g=groups[group]
    start=V(*(g['nut_at'] if name.endswith('_Nut') else g['origin']))
    s=objects[name].Shape.copy()
    rot=App.Rotation(V(*g['axis']),V(*target_axis))
    axis,angle=rot.Axis,math.degrees(rot.Angle)
    s.rotate(start,axis,angle);s.translate(V(*point)-start)
    return {'name':name,'shape':s,'shift':None,'clip':None,
        'catalog_reorientation':{'from_point':[start.x,start.y,start.z],
            'to_point':list(point),'target_axis':list(target_axis)}}

def matrix(view):
    forward=V(*view);forward.normalize()
    right=V(0,0,1).cross(forward)
    if right.Length<.001:right=V(1,0,0)
    right.normalize();up=forward.cross(right);up.normalize()
    mat=App.Matrix()
    mat.A11,mat.A12,mat.A13=right.x,right.y,right.z
    mat.A21,mat.A22,mat.A23=up.x,up.y,up.z
    mat.A31,mat.A32,mat.A33=forward.x,forward.y,forward.z
    return mat,right,up

def draw(name,items,view=(1,-1,1),arrows=(),labels=(),note=''):
    started=time.monotonic()
    mat,right,up=matrix(view)
    shape=Part.makeCompound([i['shape'] for i in items])
    rotated=shape.copy();rotated.transformShape(mat)
    assert abs(rotated.Volume-shape.Volume)<max(.001,shape.Volume*1e-8)
    bb=rotated.BoundBox
    w=max(bb.XLength,10);h=max(bb.YLength,10)
    pad=max(w,h)*.16
    x0=bb.XMin-pad;y0=-bb.YMax-pad
    w+=2*pad;h+=2*pad
    raw=TechDraw.projectToSVG(rotated,V(0,0,1))
    group=ET.fromstring('<g>'+raw+'</g>')
    for node in group.iter():
        if node.tag.endswith(('path','line','circle','ellipse','polyline')):
            node.set('vector-effect','non-scaling-stroke')
            node.set('stroke-width','1.15')
    root=ET.Element('svg',{'xmlns':'http://www.w3.org/2000/svg','viewBox':f'{x0} {y0} {w} {h}',
        'width':'1200','height':str(round(1200*h/w)),'role':'img'})
    ET.SubElement(root,'title').text=note or name
    ET.SubElement(root,'rect',{'x':str(x0),'y':str(y0),'width':str(w),'height':str(h),'fill':'white'})
    defs=ET.SubElement(root,'defs')
    marker=ET.SubElement(defs,'marker',{'id':'arrow','viewBox':'0 0 10 10','refX':'9','refY':'5',
        'markerWidth':'6','markerHeight':'6','orient':'auto-start-reverse'})
    ET.SubElement(marker,'path',{'d':'M 0 0 L 10 5 L 0 10 z','fill':'#087b9b'})
    root.append(group)
    def xy(p):
        p=V(*p) if not isinstance(p,App.Vector) else p
        return right.dot(p),-up.dot(p)
    for a,b in arrows:
        ax,ay=xy(a);bx,by=xy(b)
        ET.SubElement(root,'line',{'x1':str(ax),'y1':str(ay),'x2':str(bx),'y2':str(by),
            'stroke':'white','stroke-width':'6','vector-effect':'non-scaling-stroke'})
        ET.SubElement(root,'line',{'x1':str(ax),'y1':str(ay),'x2':str(bx),'y2':str(by),
            'stroke':'#087b9b','stroke-width':'2.5','vector-effect':'non-scaling-stroke','marker-end':'url(#arrow)'})
    # Labels sit outside geometry in the padded band; leader endpoints are CAD points.
    for text,p,side,fraction in labels:
        px,py=xy(p)
        lx=x0+w*(.02 if side=='left' else .98)
        ly=y0+h*fraction
        endx=lx+w*(.15 if side=='left' else -.15)
        ET.SubElement(root,'polyline',{'points':f'{px},{py} {endx},{ly} {lx},{ly}',
            'fill':'none','stroke':'#5b6f7b','stroke-width':'.8','vector-effect':'non-scaling-stroke'})
        ET.SubElement(root,'circle',{'cx':str(px),'cy':str(py),'r':str(w/480),
            'fill':'#15576e','stroke':'white','stroke-width':str(w/1000)})
        t=ET.SubElement(root,'text',{'x':str(lx),'y':str(ly-h*.012),
            'font-family':'Arial, sans-serif','font-size':str(w/47),'font-weight':'bold',
            'text-anchor':'start' if side=='left' else 'end','fill':'#15576e',
            'stroke':'white','stroke-width':str(w/250),'paint-order':'stroke'})
        t.text=text
    ET.indent(root)
    target=OUT/(name+'.svg')
    target.write_text(ET.tostring(root,encoding='unicode'),encoding='utf-8')
    manifest.append({'file':target.name,'camera_direction':list(view),'note':note,
        'source_native':'head_fastened_revD.FCStd','items':[{k:v for k,v in i.items() if k!='shape'} for i in items],
        'arrows':[[list(a) if not isinstance(a,App.Vector) else [a.x,a.y,a.z],
                   list(b) if not isinstance(b,App.Vector) else [b.x,b.y,b.z]] for a,b in arrows],
        'projection':'FreeCAD TechDraw projectToSVG, whole compound hidden-line removal',
        'seconds':round(time.monotonic()-started,2)})
    print(json.dumps({'drawing':name,'parts':len(items),'seconds':manifest[-1]['seconds']}))

core=[n for n in objects if not n.startswith(('B00_','B01_','B02_','B03_','B04_','FM','FT'))]
draw('00_head',[item(n) for n in core],note='Full proposed head, base and feet omitted. No actuators/rollers modeled.')
draw('01_fasteners',[
    orient_hardware('P4_Bolt','P4',(0,0,20)),orient_hardware('K4_Bolt','K4',(14,0,20)),
    orient_hardware('P4_Nut','P4',(29,0,12)),orient_hardware('P4_WasherHead','P4',(43,0,12))],
    view=(0,-1,.7),
    labels=[('M3x20',V(0,0,19),'left',.13),('M3x12',V(14,0,15),'left',.88),
            ('M3 nut',V(29,0,11),'right',.66),('M3 washer',V(43,0,12),'right',.20)],
    note='Actual nominal hardware BReps, rigidly reoriented for identification. Length is measured below the head.')
draw('02_sleeve',[item('J04_Lever'),item('S04_PivotSleeve',(8,-13.8564,0))],
    arrows=[((32.25,-6.5,-24),(25.25,5.6,-24))],
    labels=[('S04: 8.4',V(28,-.5,-24),'right',.18),('J04',V(41,24,-24),'left',.86)])
draw('03_pivot',[
    item('F00_IntegralSupportProposal',clip=(8,-1,-40,34,29,-18)),
    item('J04_Lever',clip=(8,-1,-32,34,29,-18)),item('S04_PivotSleeve')]+hw('P4',4),
    view=(1,-2,1.2),
    arrows=[(V(*groups['P4']['origin'])-V(*groups['P4']['axis'])*9,V(*groups['P4']['origin']))],
    labels=[('M3x20',V(*groups['P4']['origin'])-V(*groups['P4']['axis'])*8,'right',.16),
            ('nut + washer',V(*groups['P4']['nut_at'])+V(*groups['P4']['axis'])*8,'left',.82)],
    note='Actual pivot detail, frame/lever cropped to shown XYZ box. Bolt/washer/nut exploded.')
draw('04_keeper',[
    item('J04_Lever',clip=(3,-2,-32,29,24,-17)),
    item('H04_LFormPunch',clip=(0,-2,-32,9,7,-13)),item('K04_RemovableKeeper',(0,0,9))]+
    [item('K4_Bolt',(0,0,15)),item('K4_WasherHead',(0,0,12)),item('K4_Nut',(0,0,-5))],
    arrows=[((12.73,7.9,-6),(12.73,7.9,-17)),((12.73,7.9,-32),(12.73,7.9,-27))],
    labels=[('K04',V(13,8,-10),'right',.25),('H04: cut view',V(4,2.4,-23.8),'left',.45),
            ('nut first',V(12.73,7.9,-31.4),'right',.92)],note='Rod upper shaft omitted; keeper raised9, bolt15, washer12 and nut lowered5mm.')

forkdoc=App.openDocument(str(CAD/'nut_loading_fork_fit_check.FCStd'))
fork=next(o.Shape.copy() for o in forkdoc.Objects if hasattr(o,'Shape'))
# Exact same orientation and loading pose used in independent validation.
angle=30
fork.rotate(V(0,0,0),V(0,0,1),angle)
fork.translate(V(float(groups['K4']['nut_at'][0]),float(groups['K4']['nut_at'][1]),-31.0))
draw('05_nut_fork',[
    item('J04_Lever',clip=(3,-2,-40,44,35,-17)),item('K4_Nut',(0,0,-.2)),
    {'name':'PLA nut fork','shape':fork,'shift':None,'clip':None}],
    view=(1,-2,-.6),labels=[('PLA fork',V(28,16,-30),'right',.25),('M3 nut',V(12.73,7.9,-27),'left',.70)],
    note='Underside view. Low-load loading tool is removed after engaging the bolt; no printed wrench torque claim.')
draw('05b_fork_only',[item('K4_Nut',(0,0,-.2)),
    {'name':'PLA nut fork','shape':fork,'shift':None,'clip':None}],view=(1,-1,1),
    labels=[('M3 nut',V(12.73,7.9,-27),'left',.20),('PLA fork',V(28,16,-30),'right',.85)],
    note='Nut resting on loading fork, lever hidden to reveal placement. Tool shape is the saved fit-check BRep.')
App.closeDocument(forkdoc.Name)

for row,dots in enumerate([(1,4),(2,5),(3,6)]):
    selected=['F00_IntegralSupportProposal']
    for n in range(1,7):
        if (n-1)%3<=row:selected += [f'J{n:02}_Lever',f'S{n:02}_PivotSleeve',f'H{n:02}_LFormPunch',f'K{n:02}_RemovableKeeper']+[x for x in objects if x.startswith((f'P{n}_',f'K{n}_'))]
    draw(f'06_row{row+1}',[item(n) for n in selected],view=(1,-1,.6),
        note=f'Stage after installing rows1 through{row+1}; guides, actuator interfaces and base omitted.')

guideclip=(10,-46,-26,26,-30,7)
draw('07_guide_corner',[
    item('F00_IntegralSupportProposal',clip=guideclip),
    item('G01_LowerGuide',(0,0,8),guideclip),item('G05_GuideSpacer7mm',(0,0,14)),
    item('G02_BedAndPrintedSlideRails',(0,0,24),guideclip)]+hw('G3',0),
    view=(1,-1,.65),arrows=[((21,-38,24),(21,-38,7))],
    labels=[('G02: 3',V(22,-38,23),'right',.12),('G05: 7',V(18,-38,7),'left',.42),
            ('G01: 3',V(22,-38,-4),'right',.68),('nut first',V(18,-38,-17),'left',.90)],
    note='One real guide corner, cropped. Lower guide+8, spacer+14, bed+24mm; final bolt shown beside stack.')
draw('08_guides',[item('G01_LowerGuide')]+[item(f'G{i:02}_GuideSpacer7mm') for i in range(3,7)]+[
    item('G02_BedAndPrintedSlideRails',(0,0,17))],
    arrows=[((0,-40,16),(0,-40,0))],note='Upper bed lifted17mm. Four7mm spacers rest on lower guide. Actual outer dimensions50x96.')
draw('09_weight',[item('W01_RockerAndEmptyWeightCup'),item('W01_CupCover',(0,0,16))]+
    [item(n,(0,0,22 if n.endswith('Bolt') else 19 if n.endswith('WasherHead') else 0)) for n in objects if n.startswith(('WC1A_','WC1B_'))],
    view=(1,-1,1.1),arrows=[((73,-38,29.5),(73,-32,29.5)),((73,-10,29.5),(73,-16,29.5))],
    labels=[('lid +16',V(73,-24,51),'right',.12),('2 x M3x12',V(73,-32,58),'left',.15),
            ('nut windows',V(73,-32,29.5),'right',.80)],
    note='Empty weight cup. Nuts go through outside windows before cover bolts. No arbitrary payload quantity.')
draw('10_balance_pivot',[
    item('G02_BedAndPrintedSlideRails',clip=(23,-34,-3,44,-14,19)),
    item('W01_RockerAndEmptyWeightCup',clip=(22,-34,-1,44,-14,19)),
    item('W01_PivotSleeve')]+hw('CW1',4),view=(1,-2,1),
    labels=[('head outward',V(33,-39.7,8.2),'left',.14),('sleeve8.4',V(33,-24,8.2),'right',.88)],
    note='Real counterbalance pivot detail. Unit2 has reversed bolt direction so both heads face outside.')
draw('10b_balance_pivot2',[
    item('G02_BedAndPrintedSlideRails',clip=(23,14,-3,44,34,19)),
    item('W02_RockerAndEmptyWeightCup',clip=(22,14,-1,44,34,19)),
    item('W02_PivotSleeve')]+hw('CW2',4),view=(1,2,1),
    labels=[('head outward',V(33,39.7,8.2),'left',.14),('sleeve8.4',V(33,24,8.2),'right',.88)],
    note='Opposite side, real unit2 BReps and reversed M3x20 direction. Frame/rocker cropped around the pivot.')

for slug,anchor,own,link,sleeve in [('11_lower_toggle','TB','D01_MovingDieCarrier','T02_LowerToggleLink','TS_B_PivotSleeve'),
                                  ('12_upper_toggle','TA','F01_ToggleBridgeAndStops','T01_UpperToggleLink','TS_A_PivotSleeve')]:
    draw(slug,[item(own),item(link),item(sleeve)]+hw(anchor,5),view=(1,-1,.7),
        arrows=[(V(*groups[anchor]['origin'])-V(*groups[anchor]['axis'])*10,V(*groups[anchor]['origin']))],
        labels=[(sleeve.split('_')[0]+'_'+sleeve.split('_')[1]+': 4.6',objects[sleeve].Shape.BoundBox.Center,'right',.85),
                ('M3x20',V(*groups[anchor]['origin'])-V(*groups[anchor]['axis'])*10,'left',.15)],
        note='Standalone subassembly before installing on rails; bolt and two washers/nut exploded along real X axis.')
draw('13_knee',[item('T01_UpperToggleLink'),item('T02_LowerToggleLink'),item('TS_K_PivotSleeve')]+hw('TK',5),
    view=(1,-1,.4),labels=[('TS_K: 8.8',V(0,.6,28.012),'right',.86),
        ('M3x20',V(14.9,.6,28.012),'left',.15)],note='Sleeve through both link eyes. Clamp contacts sleeve, not rotating link faces.')
upper=[n for n in core if n.startswith(('G','W','D','T','F01','BR','CW','WC'))]
draw('14_upper_complete',[item(n) for n in upper],view=(1,-1,1),note='Completed upper mechanism. Actual fasteners included; upper motor/coil drive interface unresolved.')

footclip=(-150,-110,-160,-124,-84,-128)
draw('15_foot',[item('B01_CaptiveNutFoot15mm'),item('FT1_Nut',(0,0,7))],view=(1,-1,1.2),
    arrows=[((-140,-100,-135),(-140,-100,-141))],
    labels=[('nut first',V(-140,-100,-134),'left',.15),('foot:15',V(-135,-100,-149),'right',.86)])
draw('16_base_foot',[
    item('B00_ProposedBase380x220x6',clip=footclip),item('B01_CaptiveNutFoot15mm')]+hw('FT1',4),view=(1,-1,-.2),
    labels=[('M3x20',V(-140,-100,-126.5),'left',.12),('wood:6',V(-128,-100,-138),'right',.50),
            ('foot:15',V(-136,-100,-150),'right',.90)],note='Corner of actual base only; bolt/washer exploded, nut already captive. Bottom screw-tip clearance1.5mm nominal.')
draw('17_base_frame',[
    item('B00_ProposedBase380x220x6',clip=(-62,-56,-151,-38,-32,-128)),
    item('F00_IntegralSupportProposal',clip=(-62,-56,-136,-38,-32,-128))]+hw('FM1',4),view=(1,-1,.7),
    labels=[('frame:3',V(-53,-44,-133),'right',.25),('wood:6',V(-53,-44,-138),'right',.62),
        ('M3x20 + 2 washers',V(-50,-44,-123.5),'left',.12)],note='Frame-to-base detail cropped from real BReps. Through bolt, washer on each side, exposed nut accessible below.')
draw('18_base_top',[item('B00_ProposedBase380x220x6')]+[item(n) for n in objects if n.startswith(('B01_','B02_','B03_','B04_'))],
    view=(0,0,1),note='Top view of proposed380x220 base. Eight existing geometry holes only; final feed/electronics holes not released.')
draw('19_full',[item(n) for n in objects],view=(1,-1,.75),note='All169 nominal solids in final positions. Incomplete printer: actuators and feed excluded.')

base_upper=[n for n in upper if n.startswith(('G','W','CW','WC'))]
base_upper+=['BR1_Nut','BR2_Nut']
lower_assembly=['D01_MovingDieCarrier','T02_LowerToggleLink','TS_B_PivotSleeve']+[n for n in objects if n.startswith('TB_')]
top_assembly=['F01_ToggleBridgeAndStops','T01_UpperToggleLink','TS_A_PivotSleeve']+[n for n in objects if n.startswith('TA_')]
draw('21_carrier_insert',[item(n) for n in base_upper]+[item(n,(0,0,20)) for n in lower_assembly],
    arrows=[((-18,-15,20.2),(-18,-15,.2))],
    note='Actual lower-link/carrier subassembly raised20mm on its verified vertical insertion path. Upper bridge absent.')
draw('22_bridge_insert',[item(n) for n in base_upper+lower_assembly]+[item(n,(0,0,16)) for n in top_assembly],
    arrows=[((14,-28,66),(14,-28,50))],
    note='Actual bridge/upper-link subassembly raised16mm on verified path. BR nuts preloaded; BR bolts and knee fasteners absent.')

def posed_toggle(k):
    h0=math.sqrt(225-.6**2);h=math.sqrt(225-k*k)
    dz=2*(h0-h);dk=V(0,k-.6,h0-h)
    selected=['D01_MovingDieCarrier','F01_ToggleBridgeAndStops','T01_UpperToggleLink','T02_LowerToggleLink',
        'TS_A_PivotSleeve','TS_B_PivotSleeve','TS_K_PivotSleeve']+[n for n in objects if n.startswith(('TA_','TB_','TK_'))]
    result=[]
    for n in selected:
        rec=item(n);s=rec['shape']
        if n.startswith(('D01_','TS_B_','TB_')):s.translate(V(0,0,dz))
        elif n.startswith(('TS_K_','TK_')):s.translate(dk)
        elif n=='T01_UpperToggleLink':
            rot=App.Rotation(V(0,.6,-h0),V(0,k,-h))
            s.rotate(V(2.2,0,43),rot.Axis,math.degrees(rot.Angle))
        elif n=='T02_LowerToggleLink':
            rot=App.Rotation(V(0,.6,h0),V(0,k,h))
            s.translate(V(0,0,dz));s.rotate(V(-2.2,0,43-2*h),rot.Axis,math.degrees(rot.Angle))
        rec['pose']={'knee_y_mm':k,'die_z_shift_mm':dz};result.append(rec)
    return result
draw('23_closed',posed_toggle(.6),view=(1,0,0),
    labels=[('Y=+0.6',V(0,.6,43-math.sqrt(225-.6**2)),'right',.55)],
    note='Side orthographic view, actual closed pose. Guides/balances hidden; no change of part scale.')
draw('24_open',posed_toggle(-5),view=(1,0,0),
    labels=[('Y=-5.0',V(0,-5,43-math.sqrt(225-25)),'left',.55)],
    note='Same actual parts and camera in open pose. Guides/balances hidden. Parts retain true dimensions.')

result={'native':'head_fastened_revD.FCStd','drawings':manifest,'count':len(manifest),
    'native_sha256':hashlib.sha256((CAD/'head_fastened_revD.FCStd').read_bytes()).hexdigest(),
    'AI_image_generation':False,'unknown_factory_parts_drawn':False,
    'scope':'Actual BRep hidden-line projections; exploded positions/crops recorded; no manufacturing approval.'}
(OUT.parent/'drawing_manifest.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
App.closeDocument(doc.Name)
print(json.dumps({'drawings':len(manifest),'manifest':str(OUT.parent/'drawing_manifest.json')}))
