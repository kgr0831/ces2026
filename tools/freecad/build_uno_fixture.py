"""Real BRep models and staged renders. Run inside the local FreeCAD GUI via MCP.

The official Eagle file is authoritative for PCB outline, header XY and holes.
Fixture dimensions are our design, NOT measured dimensions of purchased parts.
All fixture STLs are fit-check prototypes; no complete printer is claimed.
"""
import json
import math
import xml.etree.ElementTree as ET
from pathlib import Path
import FreeCAD as App
import FreeCADGui as Gui
import Part
import MeshPart
from pivy import coin
from PySide import QtCore

ROOT = Path(r"C:\CES2026")
OUT = ROOT / "output/freecad/uno_revB"
OUT.mkdir(parents=True, exist_ok=True)
IM = OUT / "views"
IM.mkdir(exist_ok=True)
STL = OUT / "FIT_CHECK_STL"
STL.mkdir(exist_ok=True)
V = App.Vector
def settle_camera():
    # FreeCAD animates orientation changes. Finish before exporting a drawing.
    loop = QtCore.QEventLoop()
    QtCore.QTimer.singleShot(1000, loop.quit)
    loop.exec_()
    Gui.updateGui()
source = next((ROOT / "tmp/source/arduino/cad").rglob("*.brd"))
board_xml = ET.parse(source).getroot().find(".//board")
libraries = {(l.get("name"), p.get("name")): p
             for l in board_xml.find("libraries") for p in l.find("packages")}
signals = {(c.get("element"), c.get("pad")): s.get("name")
           for s in board_xml.find("signals") for c in s.findall("contactref")}
headers = []
for e in board_xml.find("elements"):
    if e.get("name") not in ("IOL", "IOH", "POWER", "AD"):
        continue
    theta = math.radians(float(e.get("rot", "R0").replace("R", "")))
    pins = []
    for pad in libraries[e.get("library"), e.get("package")].findall("pad"):
        x, y = float(pad.get("x")), float(pad.get("y"))
        pins.append({"pad": pad.get("name"),
            "x": round(float(e.get("x")) + x * math.cos(theta) - y * math.sin(theta), 4),
            "y": round(float(e.get("y")) + x * math.sin(theta) + y * math.cos(theta), 4),
            "net": signals.get((e.get("name"), pad.get("name")))})
    headers.append({"name": e.get("name"), "pins": pins})
holes = [(float(h.get("x")), float(h.get("y")), float(h.get("drill")))
         for h in board_xml.find("plain").findall("hole")]
(OUT / "official_uno_geometry.json").write_text(json.dumps({
    "source": str(source), "license": "Arduino CC BY-SA 4.0",
    "holes_mm": holes, "headers": headers,
    "pcb_thickness_mm": 1.6,
    "pcb_thickness_status": "nominal visualization; confirm actual PCB before tightening",
    "header_height_mm": 8.5, "header_height_source": "Eagle element value H8.5",
    "omitted": "USB, DC jack, ICs, small components and tracks; not a complete 3D board model"
}, indent=2), encoding="utf-8")

doc = App.newDocument("UnoFixtureRevB")
objects = []
printed = []
def feature(name, shape, color, source_note, printed_part=False):
    obj = doc.addObject("PartDesign::Feature", name)
    obj.Shape = shape
    obj.addProperty("App::PropertyString", "SourceNote", "Evidence")
    obj.SourceNote = source_note
    obj.addProperty("App::PropertyString", "ReleaseState", "Evidence")
    obj.ReleaseState = "FIT CHECK ONLY - actual parts not measured"
    obj.ViewObject.ShapeColor = color
    obj.ViewObject.LineColor = (0.12, 0.14, 0.16)
    obj.ViewObject.DisplayMode = "Flat Lines"
    obj.ViewObject.LineWidth = 1.5
    assert shape.isValid(), name
    objects.append(obj)
    if printed_part:
        printed.append(obj)
    return obj

def cyl(r, h, x, y, z):
    return Part.makeCylinder(r, h, V(x, y, z))

def hexagon(af, h, x, y, z):
    radius = af / math.sqrt(3)
    points = [V(x + radius * math.cos(math.radians(30 + k * 60)),
                y + radius * math.sin(math.radians(30 + k * 60)), z) for k in range(6)]
    return Part.Face(Part.makePolygon(points + [points[0]])).extrude(V(0, 0, h))

origin_x, origin_y = 12, 12
# Three support points avoid the fourth official hole crowded by IOH socket.
used_holes = [h for h in holes if h[0] != 15.24]
mounts = [(x + origin_x, y + origin_y) for x, y, _ in used_holes]
base_shape = Part.makeBox(100, 80, 6)
for x, y in mounts:
    base_shape = base_shape.cut(cyl(1.7, 8, x, y, -1))
base = feature("B01_Plywood100x80x6", base_shape, (0.78, .68, .49),
    "Designed coupon base cut from order line31 400x600x6 plywood; hole locations derived from official Uno Rev3e")
feet, nuts, spacers, bolts, washers = [], [], [], [], []
for i, (x, y) in enumerate(mounts, 1):
    foot = cyl(6, 8, x, y, -8).cut(cyl(1.7, 10, x, y, -9))
    foot = foot.cut(hexagon(6, 2.8, x, y, -2.8))
    feet.append(feature(f"F0{i}_Foot", foot, (.24, .61, .74),
        "Own design OD12 height8 bore3.4 hex AF6 depth2.8; nut fit must be checked", True))
    nut = hexagon(5.5, 2.4, x, y, -2.4).cut(cyl(1.5, 4, x, y, -3))
    nuts.append(feature(f"N0{i}_M3Nut", nut, (.65, .68, .71),
        "M3 nominal clearance representation, no thread; confirm actual nut AF and thickness"))
    spacer = cyl(3, 5, x, y, 6).cut(cyl(1.7, 7, x, y, 5))
    spacers.append(feature(f"S0{i}_Spacer", spacer, (.24, .61, .74),
        "Own design OD6 height5 bore3.4; hand fit before use", True))
    washer = cyl(3.5, .5, x, y, 12.6).cut(cyl(1.6, 1, x, y, 12.4))
    washers.append(feature(f"W0{i}_M3Washer", washer, (.75, .77, .8),
        "Nominal washer OD7 ID3.2 t0.5, confirm purchased washer; no metal on adjacent header"))
    shank = cyl(1.5, 20, x, y, -6.9)
    head = cyl(2.75, 3, x, y, 13.1)
    socket = hexagon(2.5, 2, x, y, 15.1)
    bolts.append(feature(f"A0{i}_M3x20SocketBolt", shank.fuse(head).cut(socket), (.55, .58, .63),
        "Order line16 M3x20 socket head; nominal head OD5.5 h3 socket AF2.5, thread omitted"))

# Exact board outer contour, including Eagle arcs.
edges = []
for wire in board_xml.find("plain").findall("wire"):
    if wire.get("layer") != "20":
        continue
    a, b = V(float(wire.get("x1")), float(wire.get("y1")), 11), V(float(wire.get("x2")), float(wire.get("y2")), 11)
    if wire.get("curve"):
        # All three outline arcs in this official board are clockwise 90deg R1.
        dx, dy = b.x - a.x, b.y - a.y
        mx, my = (a.x + b.x) / 2, (a.y + b.y) / 2
        theta = math.radians(float(wire.get("curve")))
        chord = math.hypot(dx, dy)
        offset = chord / (2 * math.tan(theta / 2))
        cx, cy = mx - dy / chord * offset, my + dx / chord * offset
        start = math.atan2(a.y - cy, a.x - cx)
        radius = math.hypot(a.x - cx, a.y - cy)
        middle = V(cx + radius * math.cos(start + theta / 2), cy + radius * math.sin(start + theta / 2), 11)
        edges.append(Part.Arc(a, middle, b).toShape())
    else:
        edges.append(Part.makeLine(a, b))
ordered = Part.__sortEdges__(edges)
pcb_shape = Part.Face(Part.Wire(ordered)).extrude(V(0, 0, 1.6))
for x, y, d in holes:
    pcb_shape = pcb_shape.cut(cyl(d / 2, 3, x, y, 10.5))
pcb_shape.translate(V(origin_x, origin_y, 0))
pcb = feature("U01_OfficialUnoPCB", pcb_shape, (.05, .39, .47),
    "Arduino UNO-TH_Rev3e.brd layer20 outer contour and all four drill3.2 holes. PCB thickness1.6 nominal")
header_objs = []
for header in headers:
    pins = header["pins"]
    minx = min(p["x"] for p in pins) + origin_x
    y = pins[0]["y"] + origin_y
    block = Part.makeBox(2.54 * len(pins), 2.54, 8.5, V(minx - 1.27, y - 1.27, 12.6))
    for p in pins:
        block = block.cut(Part.makeBox(.8, .8, 8.6, V(p["x"] + origin_x - .4, y - .4, 12.6)))
    header_objs.append(feature("U01_Header_" + header["name"], block, (.12, .13, .15),
        "Official Eagle header pad XY and 8.5mm height; socket outer width2.54 is nominal visualization"))

doc.recompute()
view = Gui.activeDocument().activeView()
all_fixture = list(objects)
projections = {}
def stage(name, visible, top=False, exploded=False):
    for o in objects:
        o.ViewObject.Visibility = o in visible
    shifts = []
    if exploded:
        groups = [(washers, 12), (bolts, 34)] if exploded == "fasteners" else [(feet, -12), (nuts, -7), (spacers, 12), ([pcb] + header_objs, 25), (washers, 40), (bolts, 52)]
        for group, dz in groups:
            for o in group:
                old = App.Placement(o.Placement)
                o.Placement.Base.z += dz
                shifts.append((o, old))
    doc.recompute()
    if top:
        view.viewTop()
    else:
        view.viewAxonometric()
    settle_camera()
    view.fitAll()
    Gui.updateGui()
    view.saveImage(str(IM / (name + ".png")), 1800, 1200, "White")
    # Orthographic screen projection of actual assembly axes, used solely for
    # insertion arrows. Geometry/pixels are not synthesized or retouched.
    cam = view.getCameraNode()
    camera_position = V(*cam.position.getValue().getValue())
    inverse = view.getCameraOrientation().inverted()
    camera_height = cam.height.getValue()
    def project(x, y, z):
        p = inverse.multVec(V(x, y, z) - camera_position)
        return [900 + p.x * 1200 / camera_height, 600 - p.y * 1200 / camera_height]
    arrows = []
    if name in ("03_spacers", "04_board"):
        target_z = 11 if name == "03_spacers" else 12.6
        for x, y in mounts:
            arrows.append({"start": project(x + 5, y, target_z + 18), "end": project(x + 5, y, target_z)})
    if name == "05_washers_bolts":
        for x, y in mounts:
            arrows.append({"start": project(x + 4, y, 35), "end": project(x + 4, y, 14)})
    if name == "12_foot_nut_exploded":
        x, y = mounts[0]
        arrows.append({"start": project(x + 7, y, -6), "end": project(x + 7, y, -12)})
    if arrows:
        projections[name + ".png"] = {"width": 1800, "height": 1200, "arrows": arrows,
            "source": "FreeCAD orthographic camera and actual assembly Z axes; arrows offset from axis for visibility"}
    for o, old in shifts:
        o.Placement = old

stage("01_base", [base])
stage("02_feet_nuts", [base] + feet + nuts, exploded=True)
stage("03_spacers", [base] + feet + nuts + spacers)
stage("04_board", [base] + feet + nuts + spacers + [pcb] + header_objs)
stage("05_washers_bolts", all_fixture, exploded="fasteners")
stage("06_complete", all_fixture)
stage("07_top", all_fixture, top=True)
stage("08_exploded", all_fixture, exploded=True)
stage("09_official_board", [pcb] + header_objs, top=True)
stage("12_foot_nut_exploded", [feet[0], nuts[0]], exploded=True)
stage("13_spacer", [spacers[0]])
stage("14_bolt_washer", [bolts[0], washers[0]], exploded=True)
(OUT / "assembly_arrow_projection.json").write_text(json.dumps(projections, indent=2), encoding="utf-8")
for o in objects:
    o.ViewObject.Visibility = o in all_fixture
view.viewBottom(); view.fitAll(); Gui.updateGui()
settle_camera()
view.fitAll(); Gui.updateGui()
view.saveImage(str(IM / "15_bottom.png"), 1800, 1200, "White")
for o in objects:
    o.ViewObject.Visibility = True
doc.recompute()
view.viewAxonometric(); view.fitAll(); Gui.updateGui()
doc.saveAs(str(OUT / "uno_mount_fit_check.FCStd"))
Part.export(all_fixture, str(OUT / "uno_mount_fit_check.step"))

# STL files use manufacturing-local coordinates, not the assembly position.
for obj, name in [(spacers[0], "S01_spacer_5mm_print3"), (feet[0], "F01_foot_8mm_print3")]:
    shape = obj.Shape.copy()
    box = shape.BoundBox
    shape.translate(V(-box.XMin, -box.YMin, -box.ZMin))
    MeshPart.meshFromShape(Shape=shape, LinearDeflection=.05, AngularDeflection=.15, Relative=False).write(str(STL / (name + ".stl")))

# Low-load fitting coupon, designed to use PLA and existing rods/tube only.
fitdoc = App.newDocument("FitCouponRevB")
coupon_shape = Part.makeBox(80, 35, 4)
hole_data = []
for row, diameters in enumerate(((2.0, 2.1, 2.2, 2.3), (3.0, 3.2, 3.4, 3.6))):
    for col, d in enumerate(diameters):
        x, y = 8 + col * 13, 8 + row * 16
        coupon_shape = coupon_shape.cut(cyl(d / 2, 6, x, y, -1))
        hole_data.append({"x": x, "y": y, "diameter": d})
for x, d in ((61, 7.8), (73, 8.0)):
    coupon_shape = coupon_shape.fuse(cyl(d / 2, 12, x, 17.5, 4))
coupon = fitdoc.addObject("PartDesign::Feature", "C01_FitCoupon")
coupon.Shape = coupon_shape
coupon.ViewObject.ShapeColor = (.24, .61, .74)
coupon.ViewObject.DisplayMode = "Flat Lines"
fitdoc.recompute()
assert coupon.Shape.isValid() and len(coupon.Shape.Solids) == 1
fitview = Gui.activeDocument().activeView(); fitview.viewAxonometric(); settle_camera(); fitview.fitAll(); Gui.updateGui()
fitview.saveImage(str(IM / "10_fit_coupon.png"), 1800, 1200, "White")
fitview.viewTop(); settle_camera(); fitview.fitAll(); Gui.updateGui()
fitview.saveImage(str(IM / "11_fit_coupon_top.png"), 1800, 1200, "White")
fitdoc.saveAs(str(OUT / "fit_coupon.FCStd"))
Part.export([coupon], str(OUT / "fit_coupon.step"))
MeshPart.meshFromShape(Shape=coupon.Shape, LinearDeflection=.04, AngularDeflection=.12, Relative=False).write(str(STL / "C01_fit_coupon_print1.stl"))

# Interference test: include exact assembly placement, excluding intentional
# representations of threaded engagements (bolt/nut) and material contact.
bad = []
for i, a in enumerate(all_fixture):
    for b in all_fixture[i + 1:]:
        if (a in bolts and b in nuts) or (a in nuts and b in bolts):
            continue
        volume = a.Shape.common(b.Shape).Volume
        if volume > .001:
            bad.append({"a": a.Name, "b": b.Name, "volume_mm3": volume})
report = {
    "actual_physical_test": False,
    "fixture_release": "Conditional fit-check prototype. Confirm actual Uno, fasteners, print fit and stock thickness first.",
    "printer_assembly_complete": False,
    "free_local_cad": True, "hosted_api_used": False,
    "official_board_holes_mm": holes, "mounts_on_base_mm": mounts,
    "base_mm": [100, 80, 6], "base_volume_mm3": base.Shape.Volume,
    "valid_shapes": all(o.Shape.isValid() for o in all_fixture) and coupon.Shape.isValid(),
    "objects": [{"name": o.Name, "solids": len(o.Shape.Solids), "volume_mm3": o.Shape.Volume} for o in all_fixture],
    "unintended_intersections_mm3": bad,
    "coupon_holes_mm": hole_data,
    "coupon_pegs_mm": [{"x": 61, "y": 17.5, "diameter": 7.8, "height": 12}, {"x": 73, "y": 17.5, "diameter": 8.0, "height": 12}],
    "remaining_interfaces": ["Actual roller dimensions", "TAU drawing variant and mounting thread depth", "IRF520 board revision and 5V gate test", "Punch/die force and recovery", "Die lift/release mechanism"],
}
(OUT / "verification.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
assert not bad, json.dumps(bad)
App.setActiveDocument(doc.Name)
Gui.activeDocument().activeView().viewAxonometric()
Gui.activeDocument().activeView().fitAll()
print(json.dumps({"output": str(OUT), "valid_shapes": report["valid_shapes"], "unintended_intersections": bad, "printer_complete": False}))
