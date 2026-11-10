import sys
sys.path.insert(0,"backend")
from app.composition.intent import build_intent, surface_plan
from app.composition.intent.geometry import A4

def paragraph(t): return {"kind":"paragraph","text":t}
def heading(t): return {"kind":"heading","text":t}
def picture(u): return {"kind":"image","url":u}

def material(body):
    return {"schema":1,"name":"gate","blurb":"","sections":[],
      "items":[{"id":"item-00","title":"A story","source":"The Harbour Gazette","byline":"A.",
                "deck":"","kind":"article","url":"https://example.invalid/story","body":body,"image":None}]}

body=[paragraph("Paragraph 0 of the first story, long enough to be a sentence of the piece."),
      paragraph("Paragraph 1, the tail of the first story."),
      picture("https://cdn.example/images/cube-divider.png"),
      heading("Following"),
      heading("The second story"),
      paragraph("The second story, short enough to end here.")]
heights={0:A4.capacity(1)-120.0, 1:60.0, 2:60.0, 3:40.0, 4:40.0, 5:150.0}
c=build_intent(material(body), heights=heights, image_shapes={2:(600,157)})
p=surface_plan(c)
for row in p["pages"]:
    blocks=[r["block"] for reg in row.get("regions") or [] for r in reg.get("blocks",{}).get("body") or []]
    print(row["number"], blocks, "| in",row.get("jump_in"),"| out",row.get("jump_out"),row.get("jump_out_block"))
print("segments", [(s.kind,s.start,s.end,s.title) for s in c.segmentation.segments])
print("identity", [(pg.number,[ (s.start,s.end) for s in pg.identity]) for pg in c.pages])
