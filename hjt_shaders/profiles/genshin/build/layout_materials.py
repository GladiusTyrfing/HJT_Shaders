import bpy

AGENT = globals()["AGENT"]


class Sections:
    def __init__(self, tree):
        frames = [n for n in tree.nodes if n.type == "FRAME"]
        self.sections = [{"frame": f, "nodes": [n for n in tree.nodes if n.parent == f and n.type != "FRAME"]}
                         for f in frames]
        loose = [n for n in tree.nodes if n.parent is None and n.type != "FRAME"]
        if loose:
            self.sections.append({"frame": None, "nodes": loose})

    def end_frame(self):
        pass


done = 0
for m in {m for o in bpy.data.collections[AGENT].all_objects if o.type == "MESH" for m in o.data.materials
          if m and m.node_tree}:
    organize(m.node_tree, Sections(m.node_tree), None, material=True)
    done += 1
result = {"materials": done}
