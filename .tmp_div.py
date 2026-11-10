import sys
sys.path.insert(0,"backend")
sys.path.insert(0,"backend/tests")
from test_composition_gate_integrity import material, divider_body, BODY, picture, heading, paragraph
from app.composition.intent import build_intent, surface_plan
from app.composition.intent.geometry import A4
c=build_intent(material(divider_body()), heights={0:A4.capacity(1)}, image_shapes={1:(600,157)})
print("segments",[(s.kind,s.start,s.end,s.title) for s in c.segmentation.segments])
for pg in c.pages:
    print(pg.number, "blocks", pg.blocks, "identity", [(s.start,s.end) for s in pg.identity], "seg", None if pg.segment is None else (pg.segment.start,pg.segment.end))
p=surface_plan(c)
for row in p["pages"]:
    print(row["number"], "in",row.get("jump_in"),"out",row.get("jump_out"),row.get("jump_out_block"))
