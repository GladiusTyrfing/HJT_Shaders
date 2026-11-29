import bpy

bad = {}
trees = [g for g in bpy.data.node_groups if g.name.startswith("ZZZ")] + [m.node_tree for m in bpy.data.materials if m.node_tree and m.name.startswith("MAT_")]
for t in trees:
    inv = [(l.from_node.name, l.from_socket.name, l.to_node.name, l.to_socket.name) for l in t.links if not l.is_valid or getattr(l, "is_muted", False)]
    warn = [n.name for n in t.nodes if getattr(n, "is_warning", False)]
    if inv or warn:
        bad[t.name] = {"invalid": inv[:10], "warn": warn[:10]}
result = {"bad": bad, "checked": len(trees)}
