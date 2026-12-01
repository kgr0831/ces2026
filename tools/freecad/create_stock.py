"""Run inside FreeCAD through its local MCP bridge."""
import json
from pathlib import Path
import FreeCAD as App
import FreeCADGui as Gui
import Part

output = Path(r"C:\CES2026\output\freecad")
output.mkdir(parents=True, exist_ok=True)
doc = App.getDocument("BrailleStock") if "BrailleStock" in App.listDocuments() else App.newDocument("BrailleStock")
stock = doc.getObject("PlywoodStock") or doc.addObject("Part::Box", "PlywoodStock")
stock.Label = "P01 - Plywood stock 400 x 600 x 6 mm"
stock.Length = 400
stock.Width = 600
stock.Height = 6
for prop in ("SpecificationSource", "MeasurementState", "FabricationState"):
    if prop not in stock.PropertiesList:
        stock.addProperty("App::PropertyString", prop, "Source")
stock.SpecificationSource = "Parts order line 31; nominal dimensions in mm"
stock.MeasurementState = "Actual stock has not been measured"
stock.FabricationState = "Raw stock only; not a finished printer base or drilling template"
stock.ViewObject.ShapeColor = (0.80, 0.72, 0.56)
stock.ViewObject.LineColor = (0.12, 0.12, 0.12)
stock.ViewObject.DisplayMode = "Flat Lines"
stock.ViewObject.LineWidth = 2.0
doc.recompute()
assert stock.Shape.isValid()
assert len(stock.Shape.Solids) == 1
bounds = stock.Shape.BoundBox
assert [bounds.XLength, bounds.YLength, bounds.ZLength] == [400.0, 600.0, 6.0]
assert abs(stock.Shape.Volume - 1440000.0) < 0.001
Gui.activeDocument().activeView().viewAxonometric()
Gui.activeDocument().activeView().fitAll()
Gui.updateGui()
doc.saveAs(str(output / "stock_400x600x6.FCStd"))
Part.export([stock], str(output / "stock_400x600x6.step"))
view = Gui.activeDocument().activeView()
images = []
for name, orient in (("isometric", view.viewAxonometric), ("top", view.viewTop), ("front", view.viewFront)):
    orient()
    view.fitAll()
    Gui.updateGui()
    path = output / ("stock_" + name + ".png")
    view.saveImage(str(path), 1600, 1000, "White")
    images.append(str(path))
view.viewAxonometric()
view.fitAll()
Gui.updateGui()
report = {
    "source": "Parts order line 31, nominal stock dimensions",
    "freecad_version": App.Version(),
    "valid_shape": stock.Shape.isValid(),
    "solid_count": len(stock.Shape.Solids),
    "dimensions_mm": [bounds.XLength, bounds.YLength, bounds.ZLength],
    "volume_mm3": stock.Shape.Volume,
    "surface_area_mm2": stock.Shape.Area,
    "images": images,
    "native_file": str(output / "stock_400x600x6.FCStd"),
    "step_file": str(output / "stock_400x600x6.step"),
    "hosted_api_used": False,
    "cad_usage_fee": 0,
    "actual_measurements_available": False,
    "printer_assembly_complete": False,
    "display_color": "Identification only, not a measured material finish",
}
(output / "verification.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
print(json.dumps(report))
