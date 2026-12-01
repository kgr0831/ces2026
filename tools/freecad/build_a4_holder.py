"""Build a print-sized A4 perimeter holder with real nominal fasteners.

No supplied actuator/roller geometry is assumed. All printed shapes are our own
proposal. The paper and contact pose are nominal; physical fit/load not tested.
Run headlessly through run_project.py or the exported standalone FreeCAD macro.
"""
from pathlib import Path
from xml.etree import ElementTree as ET
import csv,hashlib,json,math,shutil,sys
import FreeCAD as App
import Part,MeshPart,TechDraw

ROOT=Path('C:/CES2026')
OUT=Path(globals().get('A4_OUTPUT_DIR',str(ROOT/'output/a4_holder')))
OUT.mkdir(parents=True,exist_ok=True)
STL=OUT/'STL';STL.mkdir(exist_ok=True)
DRAW=OUT/'drawings';DRAW.mkdir(exist_ok=True)
helper=OUT/'nominal_fasteners.py'
if not helper.exists():shutil.copy2(ROOT/'tools/freecad/fastener_shapes.py',helper)
sys.path.insert(0,str(OUT))
from nominal_fasteners import bolt,nut,washer,hex_prism,interference,DIMENSIONS,SOURCES
V=App.Vector

defaults={'paper_width_mm':210.0,'paper_height_mm':297.0,'paper_thickness_nominal_mm':.2,
 'outer_margin_x_mm':17.0,'outer_margin_y_mm':17.5,'paper_supported_edge_mm':10.0,
 'frame_thickness_mm':6.0,'split_gap_mm':.4,'foot_height_mm':15.0,
 'fastener_through_diameter_mm':3.8,'captive_nut_af_mm':6.2,'captive_nut_depth_mm':3.2,
 'stop_clearance_mm':.5,'maximum_part_build_xy_mm':180.0}
param_path=OUT/'parameters.json'
P=json.loads(param_path.read_text(encoding='utf-8')) if param_path.exists() else defaults
assert set(P)==set(defaults),'Unknown/missing parameter: restore parameters.json from defaults.'
assert P['paper_width_mm']>100 and P['paper_height_mm']>100
assert 0<P['paper_thickness_nominal_mm']<=.6
assert 3<=P['frame_thickness_mm']<=7 and 14<=P['foot_height_mm']<=18
W=P['paper_width_mm']+2*P['outer_margin_x_mm']
H=P['paper_height_mm']+2*P['outer_margin_y_mm']
T=P['frame_thickness_mm'];GAP=P['split_gap_mm'];FH=P['foot_height_mm']
PX=P['outer_margin_x_mm'];PY=P['outer_margin_y_mm'];PT=P['paper_thickness_nominal_mm']
IW=P['paper_width_mm']-2*P['paper_supported_edge_mm']
IH=P['paper_height_mm']-2*P['paper_supported_edge_mm']
IX=(W-IW)/2;IY=(H-IH)/2
R=P['fastener_through_diameter_mm']/2
assert W/2-GAP/2<=P['maximum_part_build_xy_mm'] and H/2-GAP/2<=P['maximum_part_build_xy_mm']

def box(x,y,z,l,w,h):return Part.makeBox(l,w,h,V(x,y,z))
def cyl(x,y,z,r,h,axis=V(0,0,1)):return Part.makeCylinder(r,h,V(x,y,z),axis)
def union(shapes):
    s=shapes[0]
    for b in shapes[1:]:s=s.fuse(b)
    return s.removeSplitter()
def transform(shape,point=(0,0,0),angle=0):
    s=shape.copy();s.rotate(V(0,0,0),V(0,0,1),angle);s.translate(V(*point));return s
def vector(v):return [v.x,v.y,v.z]
def aligned_nut(at,axis,foot_angle):
    # Rotating the foot also rotates its hex pocket. A hex nut rotated90deg
    # relative to that pocket does not fit even when its across-flats fits.
    current=App.Rotation(V(0,0,1),axis).multVec(V(1,0,0))
    target=App.Rotation(V(0,0,1),foot_angle).multVec(V(1,0,0))
    target=target-axis*target.dot(axis);target.normalize()
    angle=math.degrees(math.atan2(axis.dot(current.cross(target)),current.dot(target)))
    shape=nut(at,axis);shape.rotate(at,axis,angle)
    return shape
def bbox(s):
    b=s.BoundBox;return [b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax]

# Four splice feet share the seam bolts with one clamp each. The same foot STL
# is used at all four seams. The frame is raised15mm to protect bolt tips.
joints=[
 {'id':'B','name':'bottom','center':[W/2,8,0],'foot_angle':0,'clamp_hole':0,'clamp_yaw':90,'open_angle_deg':90},
 {'id':'T','name':'top','center':[W/2,H-8,0],'foot_angle':0,'clamp_hole':1,'clamp_yaw':-90,'open_angle_deg':90},
 {'id':'L','name':'left','center':[8,H/2,0],'foot_angle':90,'clamp_hole':1,'clamp_yaw':0,'open_angle_deg':90},
 {'id':'R','name':'right','center':[W-8,H/2,0],'foot_angle':90,'clamp_hole':0,'clamp_yaw':180,'open_angle_deg':90}]
for j in joints:
    rot=App.Rotation(V(0,0,1),j['foot_angle']);c=V(*j['center'])
    j['holes']=[vector(c+rot.multVec(V(x,0,0))) for x in [-10,10]]

frame=box(0,0,0,W,H,T).cut(box(IX,IY,-1,IW,IH,T+2))
for j in joints:
    for x,y,z in j['holes']:frame=frame.cut(cyl(x,y,-1,R,T+2))
# Left and bottom registration surfaces stop short of the sheet by0.5mm in
# the centered reference pose. Right/top remain open to sheet size variation.
stops=[box(PX-2,PY+20,T,1.5,35,2),box(PX-2,H-PY-55,T,1.5,35,2),
       box(PX+20,PY-2,T,35,1.5,2)]
frame=union([frame,*stops])
identification={
 'F01_BL':[(5,5)],
 'F02_BR':[(W-5-3*i,5) for i in range(2)],
 'F03_TL':[(5+3*i,H-5) for i in range(3)],
 'F04_TR':[(W-5-3*i,H-5) for i in range(4)]}
frame=union([frame,*[cyl(x,y,T,.8,.6) for positions in identification.values() for x,y in positions]])
quarters=[('F01_BL',0,0,W/2-GAP/2,H/2-GAP/2),
 ('F02_BR',W/2+GAP/2,0,W/2-GAP/2,H/2-GAP/2),
 ('F03_TL',0,H/2+GAP/2,W/2-GAP/2,H/2-GAP/2),
 ('F04_TR',W/2+GAP/2,H/2+GAP/2,W/2-GAP/2,H/2-GAP/2)]
frame_shapes={name:frame.common(box(x,y,-1,l,w,T+5)).removeSplitter() for name,x,y,l,w in quarters}

foot=box(-23,-8,-FH,46,16,FH)
for x in [-10,10]:
    foot=foot.cut(cyl(x,0,-FH-1,R,FH+2))
    pocket=hex_prism(P['captive_nut_af_mm'],P['captive_nut_depth_mm']+.1,-P['captive_nut_depth_mm'])
    pocket.translate(V(x,0,0));foot=foot.cut(pocket)
foot=foot.removeSplitter()

# A rounded heel avoids pretending that a tilted flat heel can lie inside the
# frame. In the print pose the broad top face faces the bed, with no supports.
heel_center=V(-6,0,2)
clamp=union([box(-8,-6,2,26,12,3),cyl(-6,-5,2,2,10,V(0,1,0)),box(14,-5,0,4,10,2)])
clamp=clamp.cut(cyl(0,0,-1,R,8)).removeSplitter()
# Lowest toe edge atx14:20*sin(theta)+2*(1-cos(theta))=paper thickness.
lo,hi=0,.1
for _ in range(70):
    m=(lo+hi)/2
    if 20*math.sin(m)+2*(1-math.cos(m))<PT:lo=m
    else:hi=m
theta=(lo+hi)/2
tilt=App.Rotation(V(0,1,0),-math.degrees(theta))
def tilt_point(p):return heel_center+tilt.multVec(p-heel_center)
tilted=clamp.copy();tilted.rotate(heel_center,V(0,1,0),-math.degrees(theta))

doc=App.newDocument('A4PaperHolder')
parameters=doc.addObject('App::FeaturePython','DesignParameters')
parameters.addProperty('App::PropertyString','RebuildInstructions','Design')
parameters.RebuildInstructions='Edit parameters.json, then run Regenerate_A4_Holder.FCMacro. This FCStd is the saved assembly, not an automatic expression-driven tree.'
for k,value in P.items():
    parameters.addProperty('App::PropertyLength',k,'Nominal design');setattr(parameters,k,value)
objects=[];printed=[];hardware=[];printing=[];fastener_records=[]
def feature(name,shape,kind,part_type):
    assert shape.isValid() and len(shape.Solids)==1 and shape.Volume>0,name
    o=doc.addObject('PartDesign::Feature',name);o.Shape=shape
    for prop,val in [('Kind',kind),('PartType',part_type),('Evidence','Own A4 fixture proposal; actual print fit and load not measured'),
        ('Release','PRINTABLE FIT-CHECK PROTOTYPE; not a complete embosser or qualified load-bearing head mount')]:
        o.addProperty('App::PropertyString',prop,'Traceability');setattr(o,prop,val)
    objects.append(o)
    (printed if kind=='printed' else hardware if kind=='hardware' else []).append(o)
    return o
def print_shape(name,shape,count,rotate_top_down=False):
    s=shape.copy()
    if rotate_top_down:s.rotate(V(0,0,0),V(1,0,0),180)
    b=s.BoundBox;s.translate(V(-b.XMin,-b.YMin,-b.ZMin))
    assert s.BoundBox.XLength<=P['maximum_part_build_xy_mm'] and s.BoundBox.YLength<=P['maximum_part_build_xy_mm']
    target=STL/(name+'.stl')
    MeshPart.meshFromShape(Shape=s,LinearDeflection=.04,AngularDeflection=.12,Relative=False).write(str(target))
    printing.append({'file':target.name,'quantity':count,'bbox_mm':bbox(s),'source_volume_mm3':shape.Volume,
        'orientation':'Broad top face down' if rotate_top_down else 'Flat underside down',
        'units':'mm','scale_percent':100,'supports_designed_out':True})
for name,s in frame_shapes.items():
    feature(name,s,'printed','A4 quarter frame');print_shape(name+'_print1',s,1)
print_shape('S01_SpliceFoot_print4',foot,4)
print_shape('C01_ToeClamp_print4',clamp,4,True)

for j in joints:
    yaw=App.Rotation(V(0,0,1),j['clamp_yaw'])
    feature('S_'+j['id']+'_SpliceFoot',transform(foot,j['center'],j['foot_angle']),'printed','Splice foot')
    hx,hy,hz=j['holes'][j['clamp_hole']];origin=V(hx,hy,T)
    cs=tilted.copy();cs.rotate(V(0,0,0),V(0,0,1),j['clamp_yaw']);cs.translate(origin)
    feature('C_'+j['id']+'_ToeClamp',cs,'printed','Tilting swing clamp')
    for index,hole in enumerate(j['holes']):
        x,y,z=hole;is_clamp=index==j['clamp_hole']
        if is_clamp:
            normal=yaw.multVec(tilt.multVec(V(0,0,1)));axis=-normal
            under=origin+yaw.multVec(tilt_point(V(0,0,5)))+normal*.5
            # Nominal tilted nut touches the frame underside at its highest edge.
            # A small edge contact is appropriate only to a light paper clamp.
            prototype=nut(V(0,0,0),axis)
            maxz=prototype.BoundBox.ZMax
            travel=(under.z+maxz)/(-axis.z)
            at=under+axis*travel
        else:
            axis=V(0,0,-1);under=V(x,y,T+.5);at=V(x,y,0)
        gid=j['id']+str(index+1)
        for suffix,s,type_name in [('Bolt',bolt(20,under,axis),'M3x20'),('Nut',aligned_nut(at,axis,j['foot_angle']),'M3 nut'),
            ('Washer',washer(under,axis),'M3 washer')]:
            o=feature('H_'+gid+'_'+suffix,s,'hardware',type_name)
            o.addProperty('App::PropertyString','JointID','Fastener');o.JointID=gid
        fastener_records.append({'id':gid,'joint':j['id'],'clamp':is_clamp,'under_head_xyz_mm':vector(under),
            'inward_axis':vector(axis),'nut_start_xyz_mm':vector(at),'nominal_bolt_length_mm':20})
paper=box(PX,PY,T,P['paper_width_mm'],P['paper_height_mm'],PT)
po=feature('REFERENCE_A4_Paper',paper,'reference','A4 paper reference, not a printed part')
po.addProperty('App::PropertyString','ThicknessNote','Traceability');po.ThicknessNote='Nominal0.2mm display/contact study; actual paper thickness not measured.'
doc.recompute()
physical=[o for o in objects if o.Kind!='reference']
clashes=[]
for i,a in enumerate(physical):
    for b in physical[i+1:]:
        volume=interference(a.Shape,b.Shape)
        if volume>.002:clashes.append({'a':a.Name,'b':b.Name,'volume_mm3':volume})
paper_clashes=[{'part':o.Name,'volume_mm3':interference(o.Shape,paper)} for o in physical if interference(o.Shape,paper)>.002]
contacts=[]
for j in joints:
    c=doc.getObject('C_'+j['id']+'_ToeClamp')
    gap,points,_=c.Shape.distToShape(paper)
    contacts.append({'clamp':j['id'],'paper_gap_mm':gap,'contact_point_xyz_mm':vector(points[0][0])})
native=OUT/'A4_holder_assembly.FCStd';step=OUT/'A4_holder_assembly.step'
doc.saveAs(str(native));Part.export(physical,str(step))
param_path.write_text(json.dumps(P,ensure_ascii=False,indent=2),encoding='utf-8')

# A small first-print coupon checks real fit before the full frame is printed.
coupon=box(0,0,0,60,26,6).cut(box(-1,-1,-1,3,3,8))
coupon_holes=[]
for x,d,af in [(10,3.4,5.8),(30,3.6,6.0),(50,3.8,6.2)]:
    coupon=coupon.cut(cyl(x,7,-1,d/2,8))
    coupon=coupon.cut(cyl(x,18,-1,1.9,8))
    trap=hex_prism(af,3.3,2.8);trap.translate(V(x,18,0));coupon=coupon.cut(trap)
    coupon_holes.append({'x_mm':x,'round_hole_y_mm':7,'round_diameter_mm':d,'nut_y_mm':18,'nut_af_mm':af})
print_shape('FIT_FIRST_M3_coupon_print1',coupon.removeSplitter(),1)

manifest=[]
def draw(name,parts,view=(1,-1,1),note=''):
    f=V(*view);f.normalize();r=V(0,0,1).cross(f)
    if r.Length<.001:r=V(1,0,0)
    r.normalize();u=f.cross(r);u.normalize()
    matrix=App.Matrix()
    matrix.A11,matrix.A12,matrix.A13=r.x,r.y,r.z
    matrix.A21,matrix.A22,matrix.A23=u.x,u.y,u.z
    matrix.A31,matrix.A32,matrix.A33=f.x,f.y,f.z
    source=Part.makeCompound([s for _,s in parts]);s=source.copy();s.transformShape(matrix)
    bb=s.BoundBox;pad=max(bb.XLength,bb.YLength)*.09+2
    x=bb.XMin-pad;y=-bb.YMax-pad;w=bb.XLength+2*pad;h=bb.YLength+2*pad
    g=ET.fromstring('<g>'+TechDraw.projectToSVG(s,V(0,0,1))+'</g>')
    for n in g.iter():
        if n.tag.endswith(('path','line','circle','ellipse','polyline')):
            n.set('vector-effect','non-scaling-stroke');n.set('stroke-width','1.1')
    svg=ET.Element('svg',{'xmlns':'http://www.w3.org/2000/svg','viewBox':f'{x} {y} {w} {h}','width':'1400','height':str(round(1400*h/w))})
    ET.SubElement(svg,'title').text=note
    ET.SubElement(svg,'rect',{'x':str(x),'y':str(y),'width':str(w),'height':str(h),'fill':'white'})
    svg.append(g)
    target=DRAW/(name+'.svg');ET.indent(svg);target.write_text(ET.tostring(svg,encoding='unicode'),encoding='utf-8')
    manifest.append({'file':target.name,'view':list(view),'parts':[n for n,_ in parts],'note':note,
        'source':'Saved FreeCAD BReps, whole compound hidden-line projection'})
def copies(items,shift):
    result=[]
    for name,s in items:
        c=s.copy();c.translate(V(*shift));result.append((name,c))
    return result
draw('01_assembly_isometric',[(o.Name,o.Shape) for o in physical],note='Complete A4 holder; paper hidden. Actual proposed BReps, no embossing head modeled.')
draw('02_loaded_top',[(o.Name,o.Shape) for o in objects],(0,0,1),'A4 sheet in position; frame under paper naturally occluded.')
draw('03_frame_top',[(o.Name,o.Shape) for o in physical],(0,0,1),'Paper hidden to reveal the190x277 opening and four seam feet.')
exploded=[]
for o in physical:
    s=o.Shape.copy()
    if o.Name.startswith('F0'):
        b=s.BoundBox;s.translate(V(-5 if b.Center.x<W/2 else 5,-5 if b.Center.y<H/2 else 5,12))
    elif o.Name.startswith('S_'):s.translate(V(0,0,-15))
    elif o.Name.startswith('C_'):s.translate(V(0,0,28))
    elif o.Name.endswith('_Nut'):s.translate(V(0,0,-15))
    else:s.translate(V(0,0,38))
    exploded.append((o.Name,s))
draw('04_exploded',exploded,note='Frame quarters separated5mm XY and12mm up; feet/nuts15mm down, clamps28mm up, bolts/washers38mm up. Exploded distances are not assembly gaps.')
clipbox=box(W/2-30,-2,-FH-1,60,34,T+22)
detail=[(o.Name,o.Shape.common(clipbox)) for o in physical if o.Shape.BoundBox.intersect(clipbox.BoundBox)]
detail=[(n,s) for n,s in detail if not s.isNull() and s.Volume>0]
draw('05_joint_close',detail,(1,-1,.65),'Bottom seam close view. Actual frame cropped around the joint; rounded heel and captive nuts included.')
j=joints[0];fobj=doc.getObject('S_B_SpliceFoot')
nutloads=[(o.Name,o.Shape) for o in hardware if o.JointID.startswith('B') and o.Name.endswith('_Nut')]
draw('06_nuts_before_frame',[(fobj.Name,fobj.Shape)]+copies(nutloads,(0,0,8)),(1,-1,1.2),'Insert the two M3 nuts into each foot before covering it with the frame. Nuts drawn8mm above final seats.')

# Exact open geometry used again by independent saved-file validation.
open_shapes={}
for o in physical:
    s=o.Shape.copy()
    if o.Name.startswith('C_'):
        jid=o.Name[2];j=next(j for j in joints if j['id']==jid);pivot=V(*j['holes'][j['clamp_hole']])
        s.translate(V(0,0,1));s.rotate(pivot,V(0,0,1),j['open_angle_deg'])
    elif o.Kind=='hardware' and o.PartType in ['M3x20','M3 washer']:
        fr=next(f for f in fastener_records if f['id']==o.JointID)
        if fr['clamp']:s.translate(-V(*fr['inward_axis'])*2)
    open_shapes[o.Name]=s
draw('07_open_clamps_top',list(open_shapes.items()),(0,0,1),'Loosen four clamp bolts2mm along their axes, lift clamps1mm and turn90degrees counterclockwise seen from above, AWAY from each neighboring seam bolt. Each frame quarter retains one tight bolt. The sheet lowers vertically.')
draw('08_clamp_print_pose',[('C01_ToeClamp',transform(clamp))],(1,-1,.8),'Unloaded printed clamp geometry. Exported STL has its broad top face down on the build plate.')
draw('09_fit_coupon',[('FIT_FIRST',coupon)],(1,-1,1),'First-print fit coupon. Round holes3.4/3.6/3.8 and hex pocketsAF5.8/6.0/6.2, identified by X10/30/50.')

# Human-readable plan is a dimension drawing, not a1:1 drilling template.
body=f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-40 -35 {W+95} {H+90}"><rect x="0" y="0" width="{W}" height="{H}" fill="white" stroke="#183d4a"/><rect x="{IX}" y="{IY}" width="{IW}" height="{IH}" fill="#eef5f6" stroke="#183d4a"/><rect x="{PX}" y="{PY}" width="{P["paper_width_mm"]}" height="{P["paper_height_mm"]}" fill="none" stroke="#b56b24" stroke-dasharray="4 2"/>'
for j in joints:
    for x,y,z in j['holes']:body+=f'<circle cx="{x}" cy="{y}" r="{R}" fill="none" stroke="#183d4a"/>'
body+=f'<path d="M0 -7V-22 M{W} -7V-22 M0 -16H{W} M-7 0H-24 M-7 {H}H-24 M-17 0V{H}" fill="none" stroke="#176979"/><text x="{W/2}" y="-21" text-anchor="middle" font-size="10">{W:g} mm</text><text x="-24" y="{H/2}" transform="rotate(-90 -24 {H/2})" text-anchor="middle" font-size="10">{H:g} mm</text><text x="{W/2}" y="{H/2-10}" text-anchor="middle" font-size="10">OPEN {IW:g} x {IH:g} mm</text><text x="{W/2}" y="{H/2+10}" text-anchor="middle" font-size="10">A4 {P["paper_width_mm"]:g} x {P["paper_height_mm"]:g} mm</text><text x="0" y="{H+20}" font-size="9">Frame T{T:g}; seam gap{GAP:g}; feet{FH:g}; bores diameter{2*R:g} mm</text><text x="0" y="{H+36}" font-size="9">DIMENSION REVIEW / NOT A1:1 TEMPLATE / PAPER IS NOT PERFORATED</text></svg>'
(DRAW/'10_dimensions.svg').write_text(body,encoding='utf-8')

report={'revision':'A4 holder prototype1','purpose':'Independent static A4 paper holder for one-dot trials; not an automatic feed or an embossing head mount',
 'paper_nominal_mm':[P['paper_width_mm'],P['paper_height_mm'],PT],'paper_origin_xyz_mm':[PX,PY,T],
 'overall_mm':[W,H,T],'opening_mm':[IW,IH],'paper_supported_margin_mm':P['paper_supported_edge_mm'],
 'seam_gap_mm':GAP,'clamp_tilt_deg':math.degrees(theta),'parameters':P,'joints':joints,'fasteners':fastener_records,
 'physical_part_count':len(physical),'printed_assembly_parts':len(printed),'hardware_parts':len(hardware),
 'hardware_quantities':{'M3x20':8,'M3 nut':8,'M3 washer':8},'print_files':printing,
 'frame_identification_dot_counts':{name:len(points) for name,points in identification.items()},
 'static_collisions':clashes,'paper_collisions':paper_clashes,'nominal_paper_contacts':contacts,
 'coupon_holes':coupon_holes,'drawing_manifest':manifest,
 'native_sha256':hashlib.sha256(native.read_bytes()).hexdigest(),'step_sha256':hashlib.sha256(step.read_bytes()).hexdigest(),
 'nominal_hardware_dimensions':DIMENSIONS,'nominal_hardware_sources':SOURCES,
 'physical_print_fit_verified':False,'clamping_force_or_stiffness_verified':False,
 'new_components_purchased':False,'hosted_CAD_API_used':False,
 'geometry_editing':'Native saved solids can be edited in FreeCAD. To change generating dimensions, edit parameters.json and rerun the included macro; property values alone do not regenerate this snapshot.'}
(OUT/'build_report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
with (OUT/'parts.csv').open('w',encoding='utf-8-sig',newline='') as f:
    writer=csv.writer(f);writer.writerow(['name','type','quantity','source'])
    for item in printing:writer.writerow([item['file'],'PLA print',item['quantity'],'Own model; mm,100percent'])
    for name,count in report['hardware_quantities'].items():writer.writerow([name,'existing hardware',count,'Order inventory; actual fit unverified'])
source=ROOT/'tools/freecad/build_a4_holder.py'
if source.is_file():
    macro="""from pathlib import Path
import FreeCAD as App
_active_name=getattr(App.ActiveDocument,'FileName','') if App.ActiveDocument else ''
if _active_name and Path(_active_name).name=='A4_holder_assembly.FCStd':
    A4_OUTPUT_DIR=str(Path(_active_name).resolve().parent)
    App.closeDocument(App.ActiveDocument.Name)
elif '__file__' in globals() and Path(__file__).suffix.lower()=='.fcmacro':
    A4_OUTPUT_DIR=str(Path(__file__).resolve().parent)
else:
    raise RuntimeError('Open A4_holder_assembly.FCStd from this folder first, then run the macro.')
"""+source.read_text(encoding='utf-8')
    (OUT/'Regenerate_A4_Holder.FCMacro').write_text(macro,encoding='utf-8')
App.closeDocument(doc.Name)
print(json.dumps({'output':str(OUT),'physical_parts':len(physical),'printed_parts':len(printed),'static_collisions':clashes,
    'paper_collisions':paper_clashes,'paper_contacts':contacts,'STL_files':len(printing),'max_print_xy':max(max(p['bbox_mm'][3]-p['bbox_mm'][0],p['bbox_mm'][4]-p['bbox_mm'][1]) for p in printing)},ensure_ascii=False))
