"""KLayout batch render: whole die plus zoom crops. Run: klayout -b -r viz/render.py"""
import pya

LYP = "/Users/smaran/.ciel/ciel/sky130/versions/8afc8346a57fe1ab7934ba5a6056ea8b43078e71/sky130A/libs.tech/klayout/tech/sky130A.lyp"
lv = pya.LayoutView()
lv.load_layout("viz/ecc_mem_ctrl.gds", False)
lv.load_layer_props(LYP)
lv.max_hier()
lv.set_config("background-color", "#101216")
bb = lv.cellview(0).cell.dbbox()
print("die bbox um:", bb)

def shot(name, box, px):
    lv.zoom_box(box)
    lv.save_image(f"viz/{name}.png", px, px)
    print(name, box, px)

shot("die", bb, 4096)                                   # whole die, 15 px/um
c = bb.center()
shot("zoom_rows", pya.DBox(c.x - 20, c.y - 20, c.x + 20, c.y + 20), 2048)   # 40 um: a few cell rows
shot("zoom_cells", pya.DBox(c.x - 5, c.y - 5, c.x + 5, c.y + 5), 2048)      # 10 um: individual cells, poly, diffusion
