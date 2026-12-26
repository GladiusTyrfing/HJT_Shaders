import numpy as np


def weld(co):
    tol = max(float(np.ptp(co, axis=0).max()) * 1e-5, 1e-12)
    return np.unique(np.round(co / tol).astype(np.int64), axis=0, return_inverse=True)[1].ravel()


def sheets(co, corners, face_of, n):
    v = weld(co)[corners]
    start = np.searchsorted(face_of, np.arange(n))
    nxt = np.arange(len(corners)) + 1
    ends = np.append(start[1:], len(corners))
    nxt[ends - 1] = start
    a, b = v, v[nxt]
    par = list(range(n))

    def root(x):
        while par[x] != x:
            par[x] = par[par[x]]
            x = par[x]
        return x
    edges = {}
    for i, (p, q) in enumerate(zip(a.tolist(), b.tolist())):
        if p != q:
            edges.setdefault((p, q) if p < q else (q, p), []).append((int(face_of[i]), p < q))
    for fs in edges.values():
        if len(fs) == 2 and fs[0][1] != fs[1][1]:
            x, y = root(fs[0][0]), root(fs[1][0])
            if x != y:
                par[x] = y
    return np.array([root(i) for i in range(n)])


def triangles(corners, face_of, n):
    start = np.searchsorted(face_of, np.arange(n))
    size = np.bincount(face_of, minlength=n)
    out, own = [], []
    for k in range(int(size.max()) - 2):
        f = np.where(size > k + 2)[0]
        out.append(np.stack([corners[start[f]], corners[start[f] + k + 1], corners[start[f] + k + 2]], 1))
        own.append(f)
    return np.concatenate(out), np.concatenate(own)


def hits(orig, d, co, tris):
    a, b, c = co[tris[:, 0]], co[tris[:, 1]], co[tris[:, 2]]
    e1, e2 = b - a, c - a
    h = np.cross(d, e2)
    det = (e1 * h).sum(1)
    ok = np.abs(det) > 1e-18
    inv = np.where(ok, 1.0 / np.where(ok, det, 1.0), 0.0)
    out = np.zeros((len(orig), len(tris)), bool)
    for i, o in enumerate(orig):
        s = o - a
        u = (s * h).sum(1) * inv
        q = np.cross(s, e1)
        w = (q @ d) * inv
        t = (e2 * q).sum(1) * inv
        out[i] = ok & (u >= 0) & (w >= 0) & (u + w <= 1) & (t > 0)
    return out


def twins(co, corners, face_of, n, base):
    v = weld(co)[corners]
    start = np.searchsorted(face_of, np.arange(n))
    ends = np.append(start[1:], len(corners))
    groups = {}
    for f in range(n):
        groups.setdefault(tuple(sorted(v[start[f]:ends[f]].tolist())), []).append(f)
    mid = float(np.median(np.where(base)[0]))
    out = base.copy()
    for fs in groups.values():
        if len(fs) == 2 and not base[fs[0]] and not base[fs[1]]:
            out[min(fs, key=lambda f: abs(f - mid))] = True
    return out


def find(face, pupil, blocks=0.95):
    co, corners, face_of, n = face
    pco, pcorners, pface_of, pn = pupil
    ptri, _ = triangles(pcorners, pface_of, pn)
    normals = np.cross(pco[ptri[:, 1]] - pco[ptri[:, 0]], pco[ptri[:, 2]] - pco[ptri[:, 0]])
    ahead = normals.sum(0)
    size = float(np.linalg.norm(ahead))
    if size < 1e-20:
        return None
    ahead = ahead / size
    mid = pco[ptri].mean(1)
    if (mid.mean(0) - co.mean(0)) @ ahead < 0.0:
        ahead = -ahead
    pick = mid[np.linspace(0, len(mid) - 1, min(len(mid), 120)).astype(int)]
    tris, own = triangles(corners, face_of, n)
    sheet = sheets(co, corners, face_of, n)
    side = np.argmax(np.ptp(pick, axis=0))
    left = pick[:, side] < (pick[:, side].min() + pick[:, side].max()) / 2.0
    hit = hits(pick, ahead, co, tris)
    out = np.zeros(n, bool)
    for eye in (left, ~left):
        if not eye.any():
            return None
        share = {s: hit[eye][:, sheet[own] == s].any(1).mean() for s in np.unique(sheet[own[hit[eye].any(0)]]).tolist()}
        best = max(share, key=share.get, default=None)
        if best is None or share[best] < blocks:
            return None
        out |= sheet == best
    return twins(co, corners, face_of, n, out) if out.sum() < 0.8 * n else None


def arrays(me, matrix=None):
    co = np.empty(len(me.vertices) * 3, dtype=np.float64)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    if matrix is not None:
        m = np.array(matrix, dtype=np.float64)
        co = co @ m[:3, :3].T + m[:3, 3]
    corners = np.empty(len(me.loops), dtype=np.int64)
    me.loops.foreach_get("vertex_index", corners)
    count = np.empty(len(me.polygons), dtype=np.int64)
    me.polygons.foreach_get("loop_total", count)
    return co, corners, np.repeat(np.arange(len(count)), count), len(count)
