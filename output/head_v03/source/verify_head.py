"""Collision checks, fit measurements, assembly access and file round-trips."""
import itertools
import json
import math
import csv
from pathlib import Path

import FreeCAD as App
import Import
import Mesh
import Part
from build_head import (ARM, INDICES, PIN, SIDES, TRAVEL, V, X, XPOS, Z, box,
                        copy_move, cyl, export_pose, oriented, ring, slider_id, tier)

VOL_TOL = 0.00001
DIST_TOL = 0.00001


def bounds(s):
    b=s.BoundBox
    return (b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax)


def union_bounds(a,b):
    return tuple(min(a[k],b[k]) for k in range(3))+tuple(max(a[k],b[k]) for k in range(3,6))


def bound_gap(a,b):
    return math.sqrt(sum(max(0,a[k]-b[k+3],b[k]-a[k+3])**2 for k in range(3)))


def overlap(a,b):
    u,v=bounds(a),bounds(b)
    if any(min(u[k+3],v[k+3])-max(u[k],v[k])<=1.e-7 for k in range(3)):
        return 0.
    return abs(a.common(b).Volume)


def gap(a,b):
    return a.distToShape(b)[0]


def round4(v):
    return round(v,4)


def gap_for(a,targets):
    best=float("inf"); pair=""
    for bound,name,sh in sorted((bound_gap(bounds(a),bounds(sh)),n,sh) for n,sh in targets.items()):
        if bound>best+1.e-6:break
        value=gap(a,sh)
        if value<best:best,pair=value,name
    return round4(best),pair


def moved_shape(sh,mode,stroke,q):
    if mode=="fixed":return sh
    if mode=="output":return copy_move(sh,z=-q)
    if mode=="input":return copy_move(sh,z=-stroke)
    b=sh.BoundBox
    ro=b.XLength/2
    ri=min(f.Surface.Radius for f in sh.Faces if f.Surface.TypeId=="Part::GeomCylinder")
    s=ring(ro,ri,b.ZMin-(q if mode=="drive_spring" else 0),b.ZMax-stroke)
    return copy_move(s,(b.XMin+b.XMax)/2,(b.YMin+b.YMax)/2)


def expected_contact(a,b,meta):
    ka=a.split("_",1)[-1]; kb=b.split("_",1)[-1]
    if "paper_REFERENCE" in (a,b) and (ka=="pin" or kb=="pin"):
        return "paper"
    if (a.endswith("_bracket") and b.endswith("_slider") and b.startswith(a.split("_")[0]) or
        b.endswith("_bracket") and a.endswith("_slider") and a.startswith(b.split("_")[0])):
        return "bracket stop"
    if meta[a]["channel"] is None or meta[a]["channel"]!=meta[b]["channel"]:return ""
    return {frozenset(("yoke","fork_bolt")):"slot",
            frozenset(("return_spring","shaft")):"spring seat",
            frozenset(("return_spring","body")):"spring seat",
            frozenset(("drive_spring","follower")):"spring seat",
            frozenset(("drive_spring","yoke")):"spring seat"}.get(frozenset((ka,kb)),"")


def inspect_geometry(p,shapes,meta):
    initial=[]
    for a,b in itertools.combinations(shapes,2):
        vol=overlap(shapes[a],shapes[b])
        if vol>VOL_TOL:initial.append([a,b,round(vol,6)])
    rows=[]
    for side,i in itertools.product(SIDES,INDICES):
        ch=f"{side}{i}"
        modes={k:m["motion"] if m["channel"]==ch else "fixed" for k,m in meta.items()}
        active=[k for k in shapes if modes[k]!="fixed"]
        shifts=[0.,2.,p["study_stroke"]]
        selected_cache={}
        def pose(k,s):
            if k not in active:return shapes[k]
            q=min(s,TRAVEL)
            # Reuse the output geometry throughout the dead-travel phase.
            key=(k,q if modes[k]=="output" else s)
            if key not in selected_cache:
                selected_cache[key]=moved_shape(shapes[k],modes[k],s,q)
            return selected_cache[key]
        hits=[];unresolved=[]; checks=0; intervals=0
        contact_count={};seen_hits=set()
        def physical_check(a,b,s):
            nonlocal checks
            checks+=1
            hit=overlap(pose(a,s),pose(b,s))
            if hit>VOL_TOL and (a,b,s) not in seen_hits:
                hits.append([a,b,s,round(hit,6)]);seen_hits.add((a,b,s))
            return hit
        def endspeed(k,segment):
            # Hausdorff speed bound along Z, per unit of input travel.
            if modes[k]=="fixed":return (0,0)
            out=1 if segment==0 else 0
            if modes[k]=="output":return (out,out)
            if modes[k]=="input":return (1,1)
            return (0,1) if modes[k]=="return_spring" else (out,1)
        def continuous(a,b,lo,hi,speed):
            nonlocal intervals
            intervals+=1
            u=union_bounds(bounds(pose(a,lo)),bounds(pose(a,hi)))
            v=union_bounds(bounds(pose(b,lo)),bounds(pose(b,hi)))
            if bound_gap(u,v)>DIST_TOL:return
            mid=round((lo+hi)/2,9)
            d=gap(pose(a,mid),pose(b,mid))
            if d>speed*(hi-lo)/2+DIST_TOL:return
            if physical_check(a,b,mid)>VOL_TOL:return
            if (hi-lo)<.009:
                unresolved.append([a,b,lo,hi,round(d,6)]);return
            continuous(a,b,lo,mid,speed)
            continuous(a,b,mid,hi,speed)
        for a,b in itertools.combinations(shapes,2):
            ma,mb=modes[a],modes[b]
            if ma==mb and ma in ("fixed","input","output"):continue
            ua=union_bounds(bounds(pose(a,0)),bounds(pose(a,shifts[-1])))
            ub=union_bounds(bounds(pose(b,0)),bounds(pose(b,shifts[-1])))
            if bound_gap(ua,ub)>.001:continue
            reason=expected_contact(a,b,meta)
            if reason:
                contact_count[reason]=contact_count.get(reason,0)+1
                # These interfaces are checked at 0.25 mm and by the explicit
                # stop, slot, paper and concentric spring-seat dimensions below.
                if reason!="paper":
                    for tick in range(math.ceil(shifts[-1]*4)+1):
                        physical_check(a,b,min(tick/4,shifts[-1]))
                continue
            for j,(lo,hi) in enumerate(zip(shifts,shifts[1:])):
                va,vb=endspeed(a,j),endspeed(b,j)
                # Subtract a common rigid translation; ring endpoints may move
                # independently, within the convex interval of their velocities.
                speed=max(abs(x-y) for x in va for y in vb)
                if physical_check(a,b,lo)>VOL_TOL or physical_check(a,b,hi)>VOL_TOL:continue
                if speed>0:continuous(a,b,lo,hi,speed)
        # Measured distances, with nearest part names. Endpoints and intermediate
        # output positions are included; the continuous pass above covers contact.
        local_pins={k:s for k,s in shapes.items() if k.endswith("_pin") and not k.startswith(ch+"_")}
        other_sliders={k:s for k,s in shapes.items() if k.endswith("_slider") and not k.startswith(ch+"_")}
        minima={}
        def min_over(key,part,others):
            vals=[(*gap_for(pose(ch+"_"+part,t/4),others),t/4) for t in range(9)]
            minima[key]=list(min(vals))
        min_over("slider_to_other_pin_mm","slider",local_pins)
        min_over("slider_to_other_slider_mm","slider",other_sliders)
        min_over("glue_to_other_slider_mm","glue_LIMIT",other_sliders)
        min_over("glue_to_other_pin_mm","glue_LIMIT",local_pins)
        min_over("glue_to_pin_guide_mm","glue_LIMIT",{"pin_guide":shapes["pin_guide"]})
        zmax=shapes["paper_REFERENCE"].BoundBox.ZMax
        tip=shapes[ch+"_pin"].BoundBox
        minis=shapes[ch+"_slider"]; gd=shapes[ch+"_guide"]
        mouth=ARM[tier(side,i)-1]
        x,y=PIN[i-1]
        px,py=(x,y) if side=="front" else (-x,-y)
        # Intersect the solid with a line down the socket axis. The first vertex
        # must be the blind end; the line above it exits at the cap's outer face.
        probe=Part.makeLine(V(px,py,mouth-.4),V(px,py,mouth+4.4))
        zcuts=sorted(v.Point.z for v in minis.section(probe).Vertexes)
        floor=zcuts[0];cap=zcuts[-1]-floor
        # Exact local plan wall values from area boundary distances at two sections.
        # For the glue notch search exactly its blind contour inside the tip,
        # using both a well section and a bore section. Exclude the remote post.
        walls=[]
        for zcut in (mouth+.4,mouth+p["glue_recess_depth"]+.25):
            plane=Part.makePlane(24,24,V(px-12,py-12,zcut),Z)
            sect=minis.section(plane)
            wires=[Part.Wire(e) for e in Part.sortEdges(sect.Edges)]
            # Select the closed wire at the pin. The outside contour can be open
            # where the finite plane clips the remote arm.
            inner=[w for w in wires if w.isClosed() and w.BoundBox.XLength<4 and w.BoundBox.YLength<4
                   and w.BoundBox.XMin<=px<=w.BoundBox.XMax and w.BoundBox.YMin<=py<=w.BoundBox.YMax]
            if len(inner)!=1:raise ValueError(f"Socket section failed for {ch}")
            other=[w for w in wires if not w.isSame(inner[0])]
            walls.append(min(gap(inner[0],w) for w in other))
        rows.append({"channel":ch,"slider_file":slider_id(side,i),"tip_tier":tier(side,i),
                     "tip_xy_mm":[px,py],"shoulder_underside_z":mouth,"seat_z":round4(floor),
                     "cap_mm":round4(cap),"socket_depth_mm":round4(floor-mouth),
                     "minimum_wall_bore_and_mouth_mm":[round4(v) for v in reversed(walls)],
                     "pin_length_mm":round4(tip.ZLength),"off_tip_z":round4(tip.ZMin),
                     "on_tip_z":round4(tip.ZMin-TRAVEL),"off_above_paper":round4(tip.ZMin-zmax),
                     "on_below_paper":round4(zmax-tip.ZMin+TRAVEL),
                     "post_guide_rest_min":round4(gap(minis,gd)),
                     "guide_on_distance_mm":round4(gap(pose(ch+"_slider",TRAVEL),gd)),
                     "bracket_stop_rest_distance":round4(gap(minis,shapes[side+"_bracket"])),
                     "bracket_stop_on_distance":round4(gap(pose(ch+"_slider",TRAVEL),shapes[side+"_bracket"])),
                     "beyond_stop_0p05mm_overlap_mm3":round4(overlap(copy_move(minis,z=-2.05),shapes[side+"_bracket"])),
                     "pin_guide_radial_clearance":round4(gap(shapes[ch+"_pin"],shapes["pin_guide"])),
                     "minimums":minima,"unintended_overlaps":hits,
                     "uncertified_intervals":unresolved,"boolean_checks":checks,
                     "continuous_interval_checks":intervals,"special_interfaces":contact_count})
        print(ch,"overlaps",hits[:8],"uncertified",unresolved[:3],"wall",walls,"minimums",minima,flush=True)
    return initial,rows


def tool_checks(shapes,p):
    results=[]
    for side,i in itertools.product(SIDES,INDICES):
        ch=f"{side}{i}"; xc=XPOS[i-1]; post=ARM[i-1]+28
        f=post+36+p["study_fork_height_off"]
        # Closed side socket envelopes, and the shank/head insertion path. Fit
        # both bolts to each separate bench module before putting it on the bank.
        def local(r,lo,hi,zz):
            return oriented(cyl(r,hi-lo,xc+lo,-46.,zz,X),side)
        # Install the shoulder bolt from its head side before mounting the next
        # module. The lower bolt similarly fits with adjacent modules absent.
        fixed={k:s for k,s in shapes.items() if k.startswith(ch+"_")}
        shoulder=p["study_shoulder_length"]/2
        for level,zz,outer0,outer1 in (("fork",f,-shoulder-p["study_head_height"],shoulder+p["study_nut_height"]),
                                        ("lower",post-5.3,-9.3,9.90)):
            ignored={ch+"_"+key for key in
                     (("fork_bolt","fork_nut") if level=="fork" else ("lower_bolt","lower_nut"))}
            # Full bolt insertion: head stops at the seated outside face, shank
            # goes all the way through the holes. Dowel threads have smaller OD.
            if level=="fork":
                tool_specs=[("left_driver",local(3.35,-40,outer0+.01,zz)),
                            ("right_nut_socket",local(3.50,outer1-.10,39,zz)),
                            ("bolt_insertion_head",local(p["study_head_diameter"]/2,-39,-shoulder,zz)),
                            ("bolt_insertion_shank",local(p["study_shoulder_diameter"]/2,-39,shoulder,zz))]
            else:
                # An open-top notch also admits the shank at OFF. Drivers wider
                # than this at the narrow guide mouth need an elevated bench jig.
                tool_specs=[("left_driver",local(2.6,-36,outer0+.01,zz)),
                            ("right_nut_socket",local(2.9,outer1-.10,36,zz)),
                            ("bolt_insertion_head",local(1.9,-36,-7.5,zz)),
                            ("bolt_insertion_shank",local(1.0,-36,7.5,zz))]
            for label,tool in tool_specs:
                clashes={k:round(overlap(tool,s),5) for k,s in fixed.items() if k not in ignored
                         and bound_gap(bounds(tool),bounds(s))==0}
                hits={k:v for k,v in clashes.items() if v>VOL_TOL}
                installed=set(shapes)-set(fixed)
                neighbours={k:round(overlap(tool,shapes[k]),5) for k in installed
                            if bound_gap(bounds(tool),bounds(shapes[k]))==0}
                already={k:v for k,v in neighbours.items() if v>VOL_TOL}
                results.append({"channel":ch,"height":level,"tool_or_sweep":label,
                                "single_module_clashes":hits,"with_all_neighbours_clashes":already})
    return results


def assembly_step_check(path,shapes,meta):
    doc=App.newDocument("RoundTripHead")
    try:
        Import.insert(str(path),doc.Name)
        leaves={o.Label:o.Shape for o in doc.Objects if o.TypeId=="Part::Feature"}
        expected={n+({"concept":"_STUDY_ONLY","reference":"_REF"}.get(meta[n]["group"],""))
                  if not n.endswith("REFERENCE") else n for n in shapes}
        def label(n):
            return n if n.endswith("REFERENCE") else n+{"concept":"_STUDY_ONLY","reference":"_REF"}.get(meta[n]["group"],"")
        result={"exported_leaf_count":len(leaves),"expected":len(shapes),
                   "missing":sorted(expected-set(leaves)),"unexpected":sorted(set(leaves)-expected),
                   "invalid":[n for n,sh in leaves.items() if not sh.isValid() or len(sh.Solids)!=1],
                   "max_volume_delta_mm3":round(max(abs(leaves[label(k)].Volume-sh.Volume) for k,sh in shapes.items()),7),
                   "max_pose_bbox_delta_mm":round(max(abs(v-w) for k,sh in shapes.items()
                         for v,w in zip(bounds(sh),bounds(leaves[label(k)]))),7)}
    finally:App.closeDocument(doc.Name)
    return result


def link_envelope(shapes,meta,p):
    """Test even the extra relative travel if the leg temporarily stays up."""
    ch="front1";stroke=p["study_stroke"]
    keys=("slider","yoke","lower_bolt","lower_nut","shaft","follower","fork_bolt","fork_nut","drive_spring","return_spring","body","guide")
    errors=[]
    mins={"shaft_to_slider":float("inf"),"shaft_to_yoke":float("inf"),
          "head_or_nut_to_yoke_outboard":float("inf")}
    min_body_rail=gap(shapes[ch+"_body"],shapes[ch+"_yoke"])
    # Only ratios s-q greater than the ideal path are new. For any earlier
    # arbitrary delay the input/output geometry has an identical relative pose.
    for step in range(1+math.ceil(stroke*4)):
        s=min(stroke,step/4)
        pose={k:moved_shape(shapes[ch+"_"+k],meta[ch+"_"+k]["motion"],s,0.) for k in keys}
        for a,b in itertools.combinations(keys,2):
            if meta[ch+"_"+a]["motion"]==meta[ch+"_"+b]["motion"]:continue
            v=overlap(pose[a],pose[b])
            if v>VOL_TOL:errors.append([s,a,b,round(v,6)])
        mins["shaft_to_slider"]=min(mins["shaft_to_slider"],gap(pose["shaft"],pose["slider"]))
        mins["shaft_to_yoke"]=min(mins["shaft_to_yoke"],gap(pose["shaft"],pose["yoke"]))
        mins["head_or_nut_to_yoke_outboard"]=min(mins["head_or_nut_to_yoke_outboard"],
            gap(pose["fork_nut"],pose["yoke"]))
    return {"nominal_relative_travel_max":stroke-TRAVEL,"slot_pin_center_free_travel":p["study_relative_travel"],
            "slot_end_reserve_at_full_nominal":round4(p["study_relative_travel"]-(stroke-TRAVEL)),
            "slot_end_reserve_if_leg_does_not_move":round4(p["study_relative_travel"]-stroke),
            "nominal_drive_spring_seat_distances":[p["study_spring_seat_distance_off"],
                p["study_spring_seat_distance_off"]-stroke+TRAVEL],
            "drive_spring_space_if_leg_does_not_move":p["study_spring_seat_distance_off"]-stroke,
            "body_to_yoke_rail_mm":round4(min_body_rail),
            "cheek_outer_face_to_shoulder_end_mm":round4(p["study_shoulder_length"]/2-9.6),
            "delayed_leg_study":"front1 template identical at actuator for all six; q=0; s in 0.25 mm increments, including maximum",
            "delayed_leg_overlaps":errors,"delayed_leg_clearance_mm":{k:round4(v) for k,v in mins.items()}}


def contact_areas(shapes):
    g=shapes["front1_guide"];br=shapes["front_bracket"]
    result={}
    for axis,coordinate,id in (("y",-58.,"back_datum"),("x",-40.,"left_locator"),("z",69.2,"under_shelf")):
        def faces(shape):
            return [f for f in shape.Faces if
                    abs(getattr(f.BoundBox,axis.upper()+"Length"))<1.e-5 and
                    abs(getattr(f.BoundBox,axis.upper()+"Min")-coordinate)<1.e-5]
        result[id+"_contact_mm2"]=round4(sum(a.common(b).Area for a in faces(g) for b in faces(br)))
    return result


def body_drivers(shapes):
    result=[]
    for side in SIDES:
        bracket=shapes[side+"_bracket"]
        for face in bracket.Faces:
            surf=face.Surface;bb=face.BoundBox
            if surf.TypeId!="Part::GeomCylinder" or abs(abs(surf.Axis.y)-1.)>.0001:continue
            if bb.ZMin<100:continue
            cx,cz=surf.Center.x,surf.Center.z
            sign=1 if side=="front" else -1
            driver=cyl(3.,35.,cx,-97.*sign,cz,V(0,sign,0))
            clashes={k:round6 for k,s in shapes.items() if (round6:=round(overlap(driver,s),6))>VOL_TOL}
            result.append({"bank":side,"mount_hole_xz":[round4(cx),round4(cz)],
                           "v02_wall_bore_diameter":round4(2*surf.Radius),"driver_diameter":6.,
                           "straight_tool_length_mm":35.,"overlaps":clashes})
    if len(result)!=12:raise AssertionError("Expected twelve v02 body mounting holes")
    return result


def write_trace(out,rows,p):
    stroke=p["study_stroke"]
    ticks=sorted(set([0.,2.,stroke]+[i/4 for i in range(1,math.ceil(stroke*4)) if i/4<=stroke]))
    with (out/"05_verification/motion_trace.csv").open("w",newline="",encoding="utf-8-sig") as f:
        w=csv.writer(f);w.writerow(["channel","phase","input_down_mm","leg_down_mm","pin_tip_Z_mm",
            "tip_minus_paper_top_mm","bolt_travel_in_slot_mm","remaining_slot_travel_mm","drive_spring_space_mm"])
        for r in rows:
            for phase,vals in (("ON",ticks),("OFF_return",reversed(ticks))):
                for s in vals:
                    q=min(s,TRAVEL);d=s-q
                    w.writerow([r["channel"],phase,s,q,round4(r["off_tip_z"]-q),
                            round4(r["off_above_paper"]-q),round4(d),
                            round4(p["study_relative_travel"]-d),round4(p["study_spring_seat_distance_off"]-d)])


def verify(out,p,src,sha,shapes,meta,masters,basic,basic_meta):
    initial,rows=inspect_geometry(p,shapes,meta)
    core_rest,core_rows=inspect_geometry(p,basic,basic_meta)
    access=tool_checks(shapes,p)
    files=[]
    for name,s in masters.items():
        study=name.endswith("STUDY_ONLY")
        family=name.replace("_link_STUDY_ONLY","").replace("_STUDY_ONLY","")
        folder=out/("02_linkage_STUDY_ONLY" if study else "01_print_plastic")
        exported=Part.read(str(folder/(name+".step")))
        mesh=Mesh.Mesh(str(folder/(name+".stl")))
        target=export_pose(s,name)
        b0,b1=bounds(target),bounds(exported)
        diff=abs(target.Volume+exported.Volume-2*target.common(exported).Volume)
        pool=shapes if study else basic
        instances=[k for k in pool if k==family or (family in ("bracket","guide","yoke","follower")
                   and k.startswith(("front","back")) and k.endswith("_"+family)) or (k.endswith("_slider") and
                   family==slider_id(k.split("_")[0][:-1],int(k.split("_")[0][-1])))]
        instance_error=0.
        for k in instances:
            actual=pool[k]
            if k.startswith("back"):actual=oriented(actual,"back")
            b=target.BoundBox
            a=export_pose(actual,name)
            instance_error=max(instance_error,abs(a.Volume+target.Volume-2*a.common(target).Volume))
        files.append({"part":name,"instances":instances,"instance_shape_delta_mm3":round(instance_error,6),
                      "step_solids":len(exported.Solids),"step_valid":exported.isValid(),
                      "max_bbox_roundtrip_mm":round(max(abs(x-y) for x,y in zip(b0,b1)),8),
                      "step_symmetric_difference_mm3":round(diff,7),"stl_watertight":mesh.isSolid(),
                      "stl_components":mesh.countComponents(),"triangles":mesh.CountFacets,
                      "stl_rel_volume_error":round(abs(mesh.Volume/target.Volume-1),6)})
    stepcheck=assembly_step_check(out/"04_assembly/head_v03_OFF.step",shapes,meta)
    corestep=assembly_step_check(out/"04_assembly/head_v03_independent.step",basic,basic_meta)
    from assembly_paths import assembly_paths
    paths=assembly_paths(shapes,meta,basic,p)
    linkage=link_envelope(shapes,meta,p)
    contacts=contact_areas(shapes)
    driver=body_drivers(shapes)
    refs=[]
    for path in sorted((out/"03_hardware_REFERENCE").glob("*.step")):
        item=Part.read(str(path))
        refs.append({"file":path.name,"valid":item.isValid(),"solids":len(item.Solids)})
    write_trace(out,rows,p)
    report={"source_STEP_SHA256":sha,"unit":"mm","collision_volume_threshold_mm3":VOL_TOL,
            "parameters":p,"phase_law":"review motion, s=0..S and reverse; q=min(s,2), Z=-q",
            "continuous_method":"conservative swept AABB + midpoint distance / relative-speed bound; designated contacts tested every 0.25 mm and dimensionally",
            "off_all_pairs_overlaps":initial,"channels":rows,"assembly_access":access,"assembly_paths":paths,
            "independent_assembly":{"off_all_pairs_overlaps":core_rest,"channels":core_rows,
                                    "step_roundtrip":corestep},
            "print_file_roundtrip":files,"assembly_step_roundtrip":stepcheck,
            "linkage_study":linkage,"guide_seating":contacts,"v02_body_mount_tool_study":driver,
            "hardware_step_roundtrip":refs,
            "all_extents_mm":[round(max(bounds(sh)[k+3] for sh in shapes.values())-
                              min(bounds(sh)[k] for sh in shapes.values()),3) for k in range(3)],
            "adhesive_limit_mm3_per_pin":round4(shapes["front1_glue_LIMIT"].Volume),
            "physical_test":"not performed"}
    path=out/"05_verification/geometry.json"
    path.write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding="utf-8")
    print("REST",initial,"TOOLS",[(a["channel"],a["height"],a["tool_or_sweep"],a["single_module_clashes"]) for a in access if a["single_module_clashes"]],flush=True)
    if initial or core_rest or any(r["unintended_overlaps"] or r["uncertified_intervals"] for r in rows+core_rows):
        raise AssertionError("Interference audit requires review: "+str(path))
    if any(not f["stl_watertight"] or f["stl_components"]!=1 or not f["step_valid"] or
           f["step_solids"]!=1 or f["step_symmetric_difference_mm3"]>.001 or
           f["instance_shape_delta_mm3"]>.001 or f["stl_rel_volume_error"]>.003 for f in files):raise AssertionError("Part file round-trip")
    if any(r["missing"] or r["unexpected"] or r["invalid"] or r["max_volume_delta_mm3"]>.001 or
           r["max_pose_bbox_delta_mm"]>.001 for r in (stepcheck,corestep)):raise AssertionError("Assembly STEP round-trip")
    if any(t["single_module_clashes"] for t in access):raise AssertionError("Bench access")
    if any(r["collisions"] for r in paths):raise AssertionError("Assembly sequence")
    if linkage["delayed_leg_overlaps"] or min(contacts.values())<=0:raise AssertionError("Interface geometry")
    if any(e["overlaps"] for e in driver) or any(not r["valid"] or r["solids"]!=1 for r in refs):
        raise AssertionError("Body tool access / reference file validation")
