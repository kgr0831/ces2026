# Braille printer CAD project instructions

- The user wants Codex to write the KCL directly. Do not use Zookeeper or any text-to-CAD/Agent API. Use Zoo as the CAD engine through MCP or its editor. Hosted engine/API work may consume Zoo usage; prefer local format/lint/mock checks and combine necessary hosted checks into one evaluate_kcl call.
- Use millimeters. Keep source parameters editable and sketches at the top level.
- The initial model is purchased plywood stock, nominally 400 x 600 x 6 mm, from order line 31. It is not a finished printer base. Actual stock dimensions remain unmeasured.
- The user selected the purchased 28BYJ-48, ULN2003, and roller approach over the conflicting SRS X-axis approach. Record departures from the SRS explicitly.
- Do not invent motor mounting-hole pitch, shaft profile, roller dimensions, solenoid geometry, punch/die clearances, or bracket dimensions. Require a verified manufacturer drawing or an actual measurement before creating a fabrication interface.
- Distinguish order specifications, measured values, proposed design values, and unresolved values in comments and records.
- Never present schematic illustrations or the existing proposed assembly layout as manufacturer CAD or proven dimensions.
- Do not claim mechanical fit, embossing quality, force, heat performance, or reliable paper feed from a rendered model. Record which checks are geometric and which require physical testing.
- Keep source KCL alongside STEP/STL exports. Do not claim an export succeeded until the exported file exists and has been inspected.
- Explain each operation in Korean for a first-time CAD and assembly user.
- The assembly-manual reference is a numbered LEGO instruction sheet supplied by the user: show the parts and counts needed for each step, a stable viewing direction, the previous assembly state, placement arrows, and the resulting state. Use actual verified CAD geometry for every assembly illustration.
- Add one part or a small understandable group per step. Make fastener order, insertion direction, tool access, and before/after states explicit. Reuse consistent part IDs and scale within each comparison.
- Never add cosmetic geometry, guessed fasteners, inferred shafts, or decorative images to fill an incomplete assembly step. If an interface is unverified, leave that fabrication step pending and state the needed measurement.
- Do not publish, purchase, or enable paid overage usage without the user's explicit instruction.
