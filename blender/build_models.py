"""Builds the game's 3D models in Blender and exports them as GLB.

Run:  blender --background --python blender/build_models.py -- models
All sizes are in game units (1 unit ≈ 1 cm). Positions are written in the
game's coordinate frame (x right, y up, z toward the viewer) and converted
to Blender's (x, -z, y) here; the glTF exporter converts back to Y-up.
"""
import bpy, bmesh, math, os, sys

OUT = sys.argv[sys.argv.index('--') + 1] if '--' in sys.argv else 'models'
os.makedirs(OUT, exist_ok=True)


# ---------------------------------------------------------------- helpers
def reset():
    _mats.clear()
    bpy.ops.wm.read_factory_settings(use_empty=True)


def to_b(p):
    x, y, z = p
    return (x, -z, y)


def lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


_mats = {}


def mat(name, hexcol, metal=0.0, rough=0.5, alpha=1.0, emit=None, double=False):
    key = (name, hexcol, metal, rough, alpha, double)
    if key in _mats:
        return _mats[key]
    m = bpy.data.materials.new(name)
    try:
        m.use_nodes = True
    except Exception:
        pass
    b = m.node_tree.nodes.get('Principled BSDF')
    r, g, bl = ((hexcol >> 16) & 255) / 255, ((hexcol >> 8) & 255) / 255, (hexcol & 255) / 255
    b.inputs['Base Color'].default_value = (lin(r), lin(g), lin(bl), 1)
    b.inputs['Metallic'].default_value = metal
    b.inputs['Roughness'].default_value = rough
    if alpha < 1:
        b.inputs['Alpha'].default_value = alpha
        for attr, val in (('surface_render_method', 'BLENDED'), ('blend_method', 'BLEND')):
            try:
                setattr(m, attr, val)
            except Exception:
                pass
    if emit is not None:
        er, eg, eb = ((emit >> 16) & 255) / 255, ((emit >> 8) & 255) / 255, (emit & 255) / 255
        b.inputs['Emission Color'].default_value = (lin(er), lin(eg), lin(eb), 1)
        b.inputs['Emission Strength'].default_value = 1.0
    m.use_backface_culling = not double
    _mats[key] = m
    return m


def _finish(o, name, m, bevel=0, seg=3, smooth=True):
    o.name = name
    if m is not None:
        o.data.materials.append(m)
    if bevel:
        md = o.modifiers.new('bevel', 'BEVEL')
        md.width = bevel
        md.segments = seg
        md.limit_method = 'ANGLE'
    if smooth:
        try:
            bpy.ops.object.shade_smooth_by_angle(angle=math.radians(35))
        except Exception:
            try:
                bpy.ops.object.shade_smooth()
            except Exception:
                pass
    return o


def box(name, size, pos, m, bevel=0, seg=3, rot=(0, 0, 0)):
    sx, sy, sz = size
    bpy.ops.mesh.primitive_cube_add(size=2, location=to_b(pos))
    o = bpy.context.active_object
    o.scale = (sx / 2, sz / 2, sy / 2)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.rotation_euler = (rot[0], -rot[2], rot[1])
    return _finish(o, name, m, bevel, seg, smooth=bool(bevel))


def _axis_rot(axis):
    # Blender primitives point along +Z (game +y)
    if axis == 'x':
        return (0, math.radians(90), 0)
    if axis == 'z':
        return (math.radians(90), 0, 0)
    return (0, 0, 0)


def cyl(name, r, h, pos, m, axis='y', seg=32, r2=None, bevel=0):
    if r2 is None:
        bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=h, vertices=seg, location=to_b(pos), rotation=_axis_rot(axis))
    else:
        bpy.ops.mesh.primitive_cone_add(radius1=r, radius2=r2, depth=h, vertices=seg, location=to_b(pos), rotation=_axis_rot(axis))
    return _finish(bpy.context.active_object, name, m, bevel, smooth=True)


def torus(name, R, r, pos, m, axis='y', seg=48):
    bpy.ops.mesh.primitive_torus_add(major_radius=R, minor_radius=r, major_segments=seg, minor_segments=12,
                                     location=to_b(pos), rotation=_axis_rot(axis))
    return _finish(bpy.context.active_object, name, m)


def lathe(name, profile, pos, m, axis='y', seg=48, close=False):
    """profile: list of (radius, height) along the axis; spun 360° around it."""
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    verts = [bm.verts.new((r, 0, h)) for r, h in profile]
    for a, b in zip(verts, verts[1:]):
        bm.edges.new((a, b))
    geom = verts + list(bm.edges)
    bmesh.ops.spin(bm, geom=geom, cent=(0, 0, 0), axis=(0, 0, 1), angle=math.radians(360), steps=seg, use_duplicate=False)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    o.location = to_b(pos)
    o.rotation_euler = _axis_rot(axis)
    bpy.context.view_layer.objects.active = o
    for ob in bpy.context.selected_objects:
        ob.select_set(False)
    o.select_set(True)
    return _finish(o, name, m)


def tube(name, points, radius, m, res=12):
    cu = bpy.data.curves.new(name, 'CURVE')
    cu.dimensions = '3D'
    cu.bevel_depth = radius
    cu.bevel_resolution = 4
    cu.use_fill_caps = True
    sp = cu.splines.new('BEZIER')
    sp.bezier_points.add(len(points) - 1)
    for bp, p in zip(sp.bezier_points, points):
        bp.co = to_b(p)
        bp.handle_left_type = bp.handle_right_type = 'AUTO'
    sp.resolution_u = res
    o = bpy.data.objects.new(name, cu)
    bpy.context.collection.objects.link(o)
    o.data.materials.append(m)
    bpy.context.view_layer.objects.active = o
    for ob in bpy.context.selected_objects:
        ob.select_set(False)
    o.select_set(True)
    bpy.ops.object.convert(target='MESH')
    o = bpy.context.active_object
    o.name = name
    try:
        bpy.ops.object.shade_smooth()
    except Exception:
        pass
    return o


_cutters = []


def cut(o, cutter):
    md = o.modifiers.new('cut', 'BOOLEAN')
    md.operation = 'DIFFERENCE'
    md.object = cutter
    cutter.display_type = 'WIRE'
    _cutters.append(cutter)


def cutter_box(size, pos):
    bpy.ops.mesh.primitive_cube_add(size=2, location=to_b(pos))
    o = bpy.context.active_object
    o.scale = (size[0] / 2, size[2] / 2, size[1] / 2)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.name = 'cutter'
    return o


def hollow_box(name, size, pos, m, wall=0.12, bevel=0.25):
    """A shell open at the bottom: outer box minus an inner box that pokes out below."""
    sx, sy, sz = size
    o = box(name, size, pos, m, bevel=bevel, seg=4)
    x, y, z = pos
    inner = cutter_box((sx - 2 * wall, sy + 0.4, sz - 2 * wall), (x, y - wall - 0.2, z))
    cut(o, inner)
    return o


def export(fname):
    global _cutters
    for o in list(bpy.context.scene.objects):
        if o in _cutters or o.type != 'MESH':
            continue
        bpy.context.view_layer.objects.active = o
        for md in list(o.modifiers):
            try:
                bpy.ops.object.modifier_apply(modifier=md.name)
            except Exception as e:
                print('modifier apply failed', o.name, md.name, e)
    for c in _cutters:
        bpy.data.objects.remove(c, do_unlink=True)
    _cutters = []
    path = os.path.join(OUT, fname + '.glb')
    bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', export_yup=True, export_apply=True)
    print('wrote', path, os.path.getsize(path))


# ---------------------------------------------------------------- materials
def M():
    return {
        'yellow': mat('Holster', 0xf0b22d, rough=0.75),
        'face': mat('Face', 0x2a2d2e, rough=0.6),
        'black': mat('Black', 0x161616, rough=0.4),
        'grey': mat('Grey', 0x5a5f63, rough=0.5),
        'silver': mat('Silver', 0xc6ccd1, metal=0.85, rough=0.3),
        'red': mat('Red', 0xd8322e, rough=0.4),
        'white': mat('White', 0xf3f1ea, rough=0.35),
    }


# ---------------------------------------------------------------- multimeter
def build_multimeter():
    reset(); m = M()
    box('Holster', (4.1, 0.72, 7.4), (0, 0.36, 0), m['yellow'], bevel=0.22, seg=4)
    for sx in (-1, 1):  # rubber grip ridges along the long sides
        for k in range(9):
            box('Ridge', (0.06, 0.5, 0.32), (sx * 2.07, 0.36, -2.6 + k * 0.65), m['yellow'], bevel=0.02)
    box('Face', (3.55, 0.06, 6.85), (0, 0.73, 0), m['face'], bevel=0.05)
    box('LcdBezel', (3.05, 0.04, 1.45), (0, 0.775, -2.15), m['black'], bevel=0.03)
    for i, x in enumerate((-1.2, -0.4, 0.4, 1.2)):
        box('Button%d' % i, (0.55, 0.1, 0.32), (x, 0.8, -1.12), m['grey'], bevel=0.04)
    torus('DialRing', 1.18, 0.045, (0, 0.775, 0.35), m['silver'])
    for x, col in ((-1.1, m['red']), (0, m['black']), (1.1, m['red'])):
        cyl('Jack', 0.26, 0.1, (x, 0.79, 2.75), col, bevel=0.02)
        cyl('JackHole', 0.11, 0.12, (x, 0.8, 2.75), mat('Hole', 0x050505, rough=0.9))
        torus('JackRim', 0.2, 0.025, (x, 0.84, 2.75), m['silver'], seg=24)
    export('multimeter')


def build_knob():
    reset(); m = M()
    cyl('KnobBase', 0.95, 0.22, (0, 0.11, 0), mat('Knob', 0x1b1d1e, rough=0.45), seg=48, bevel=0.04)
    for k in range(40):
        a = k / 40 * 2 * math.pi
        box('Knurl', (0.05, 0.18, 0.12), (math.cos(a) * 0.95, 0.11, math.sin(a) * 0.95), mat('Knob', 0x1b1d1e, rough=0.45),
            rot=(0, -a, 0))
    box('Grip', (0.34, 0.26, 1.75), (0, 0.35, 0), mat('Grip', 0x2c2f31, rough=0.5), bevel=0.11, seg=4)
    box('Pointer', (0.08, 0.03, 0.55), (0, 0.495, -0.5), mat('PointerWhite', 0xf4f4f4, rough=0.3))
    export('meter_knob')


def build_probe():
    reset(); m = M()
    handle = mat('Handle', 0xffffff, rough=0.4)
    grip = mat('Grip', 0x2b2b2b, rough=0.8)
    metal = m['silver']
    cyl('Tip', 0.001, 0.06, (0, 0.03, 0), metal, r2=0.022, seg=16)
    cyl('Needle', 0.022, 0.45, (0, 0.285, 0), metal, seg=16)
    lathe('Guard', [(0.02, 0.5), (0.13, 0.5), (0.19, 0.53), (0.19, 0.58), (0.14, 0.61), (0.1, 0.63)], (0, 0, 0), handle, seg=36)
    prof = [(0.1, 0.63)]
    y = 0.63
    while y < 2.6:
        prof += [(0.104, y + 0.04), (0.112, y + 0.08), (0.104, y + 0.12)]
        y += 0.16
    prof += [(0.115, 2.62), (0.11, 2.7), (0.08, 2.76), (0.06, 2.95), (0.0, 2.96)]
    lathe('Handle', prof, (0, 0, 0), handle, seg=36)
    for k in range(5):
        torus('GripRing', 0.108, 0.014, (0, 0.85 + k * 0.16, 0), grip, seg=32)
    export('probe')


# ---------------------------------------------------------------- outlet + plug
def build_outlet():
    reset(); m = M()
    box('Wall', (0.12, 3.2, 4.2), (-0.22, 1.6, 0), mat('Wall', 0xd8d3c6, rough=0.95))
    box('Skirting', (0.22, 0.28, 4.2), (-0.12, 0.14, 0), mat('Skirt', 0xbfb8a8, rough=0.7), bevel=0.02)
    box('Plate', (0.2, 1.7, 1.3), (0.02, 0.85, 0), m['white'], bevel=0.08, seg=4)
    box('Module', (0.06, 1.05, 0.75), (0.13, 0.8, 0), mat('Module', 0xeeeae0, rough=0.4), bevel=0.05)
    cyl('Screw', 0.06, 0.04, (0.14, 1.48, 0), m['silver'], axis='x', seg=16)
    export('outlet')


def build_plug():
    reset(); m = M()
    body = mat('PlugBody', 0x1c1c1c, rough=0.55)
    box('Body', (0.6, 0.44, 0.8), (0.0, 0.25, 0), body, bevel=0.12, seg=4)
    box('Face', (0.06, 0.38, 0.7), (-0.31, 0.25, 0), mat('PlugFace', 0x2e2e2e, rough=0.6), bevel=0.02)
    for k in range(5):
        box('Rib', (0.05, 0.03, 0.6), (-0.15 + k * 0.08, 0.475, 0), body, bevel=0.01)
    cyl('Strain', 0.18, 0.5, (0.52, 0.25, 0), body, axis='x', r2=0.1, seg=24)
    export('plug')


# ---------------------------------------------------------------- appliance housings (board coordinates)
def build_shell_strip():
    reset()
    white = mat('StripWhite', 0xf3f1ea, rough=0.35)
    o = hollow_box('Strip', (14.3, 1.27, 9.3), (0, 0.635, 0), white, wall=0.12, bevel=0.3)
    for x0, z0, x1, z1 in ((1.0, -0.3, 2.2, 1.05), (4.0, -0.3, 5.2, 1.05), (-2.05, -2.25, -1.15, -1.35), (-4.95, -2.15, -4.25, -1.45)):
        cut(o, cutter_box((x1 - x0, 0.6, z1 - z0), ((x0 + x1) / 2, 1.2, (z0 + z1) / 2)))
    for x0, z0, x1, z1 in ((1.0, -0.3, 2.2, 1.05), (4.0, -0.3, 5.2, 1.05)):  # raised socket faces
        f = box('SocketFace', (x1 - x0 + 0.36, 0.06, z1 - z0 + 0.36), ((x0 + x1) / 2, 1.3, (z0 + z1) / 2), mat('SocketFace', 0xe7e4da, rough=0.3), bevel=0.05)
        cut(f, cutter_box((x1 - x0, 0.4, z1 - z0), ((x0 + x1) / 2, 1.3, (z0 + z1) / 2)))
    cyl('Grommet', 0.26, 0.3, (-7.2, 0.35, 2.8), mat('Grommet', 0x222222), axis='x')
    export('shell_strip')


def build_shell_kettle():
    reset()
    base = mat('KettleBase', 0x2b2b2b, rough=0.4)
    steel = mat('Steel', 0xdfe4e8, metal=0.5, rough=0.25)
    black = mat('KettleBlack', 0x161616, rough=0.3)
    box('Base', (14.3, 1.1, 9.3), (0, 0.55, 0), base, bevel=0.3, seg=4)
    torus('BaseRing', 3.75, 0.08, (2.0, 1.1, 0.3), steel)
    lathe('Jug', [(0, 1.0), (3.45, 1.0), (3.6, 1.15), (3.62, 1.8), (3.5, 3.6), (3.35, 5.4), (3.28, 6.2), (3.32, 6.25), (0, 6.25)], (2.0, 0, 0.3), steel, seg=64)
    lathe('Lid', [(3.25, 6.25), (3.1, 6.38), (2.4, 6.55), (1.2, 6.66), (0, 6.68)], (2.0, 0, 0.3), black, seg=64)
    cyl('LidKnob', 0.45, 0.35, (2.0, 6.85, 0.3), black, seg=32, bevel=0.08)
    tube('Handle', [(-1.4, 5.9, 0.3), (-2.6, 5.6, 0.3), (-2.75, 3.8, 0.3), (-2.55, 1.9, 0.3), (-1.4, 1.6, 0.3)], 0.42, black)
    spout = cyl('Spout', 0.95, 1.9, (5.85, 5.2, 0.3), steel, r2=0.35, seg=32)
    spout.rotation_euler = (0, math.radians(48), 0)
    box('Window', (0.7, 3.4, 0.12), (2.0, 3.6, 3.85), mat('WaterWindow', 0x9fd2ff, rough=0.1, alpha=0.5))
    export('shell_kettle')


def build_shell_dryer():
    reset()
    purple = mat('DryerShell', 0x3d3150, rough=0.28, double=True)
    box('Lower', (14.3, 0.55, 9.3), (0, 0.275, 0), purple, bevel=0.2, seg=4)
    lathe('Barrel', [(2.25, -6.3), (2.6, -6.05), (2.75, -5.4), (2.78, 0), (2.75, 5.5), (2.6, 6.15), (2.35, 6.32)], (0, 2.85, -0.3), purple, axis='x', seg=64)
    lathe('Nozzle', [(2.35, 6.3), (2.25, 6.7), (1.95, 7.6), (1.65, 7.85), (1.5, 7.85), (1.5, 6.6)], (0, 2.85, -0.3), mat('Nozzle', 0x2a2236, rough=0.35, double=True), axis='x', seg=48)
    grill = mat('Grill', 0x777777, metal=0.6, rough=0.4)
    for R in (2.2, 1.65, 1.1, 0.55):
        torus('GrillRing', R, 0.05, (-6.33, 2.85, -0.3), grill, axis='x')
    for k in range(8):
        a = k * math.pi / 4
        b = box('GrillSpoke', (0.06, 4.5, 0.06), (-6.33, 2.85, -0.3), grill)
        b.rotation_euler = (a, 0, 0)
    box('Handle', (2.0, 2.2, 5.0), (-1.5, 1.15, 3.4), purple, bevel=0.5, seg=5)
    cyl('Strain', 0.35, 0.8, (-1.5, 0.9, 6.1), mat('DryerBlack', 0x1c1c1c), axis='z', r2=0.18)
    export('shell_dryer')


def build_shell_fan():
    reset()
    base = mat('FanBase', 0xe9ecef, rough=0.35)
    guard = mat('Guard', 0xc2c8cd, metal=0.6, rough=0.35)
    o = hollow_box('Base', (14.3, 1.42, 9.3), (0, 0.71, 0), base, wall=0.12, bevel=0.35)
    cut(o, cutter_box((1.9, 0.6, 0.85), (-3.8, 1.35, -2.625)))
    cyl('Pole', 0.32, 4.1, (3.6, 3.4, -1.5), base, seg=32)
    torus('Collar', 0.42, 0.08, (3.6, 1.5, -1.5), guard)
    lathe('Motor', [(0, -1.0), (0.6, -0.95), (0.9, -0.6), (0.97, 0), (0.88, 0.55), (0.55, 0.82), (0, 0.88)], (3.6, 5.9, -2.15), base, axis='z', seg=48)
    for z in (-1.85, -0.85):
        torus('GuardRing', 2.7, 0.045, (3.6, 5.9, z), guard, axis='z', seg=64)
        torus('GuardRingIn', 1.6, 0.03, (3.6, 5.9, z), guard, axis='z', seg=48)
    for k in range(16):
        a = k * math.pi / 8
        for z in (-1.85, -0.85):
            sp = box('Spoke', (0.035, 2.45, 0.035), (3.6 + math.cos(a) * 1.475, 5.9 + math.sin(a) * 1.475, z), guard)
            sp.rotation_euler = (0, math.pi / 2 - a, 0)
        sp = box('Rim', (0.035, 0.035, 1.0), (3.6 + math.cos(a) * 2.7, 5.9 + math.sin(a) * 2.7, -1.35), guard)
    cyl('Badge', 0.45, 0.06, (3.6, 5.9, -0.8), mat('Badge', 0x2a5bd7, rough=0.3), axis='z')
    export('shell_fan')


def build_shell_aircon():
    reset()
    beige = mat('AcBeige', 0xe8e2d0, rough=0.5)
    o = hollow_box('Cabinet', (14.3, 6.5, 9.45), (0, 3.25, 0), beige, wall=0.12, bevel=0.3)
    cut(o, cutter_box((9.6, 4.8, 0.6), (-1.9, 3.4, 4.7)))          # front grille opening
    for side in (-1, 1):                                            # side louvers
        for k in range(7):
            cut(o, cutter_box((0.6, 0.1, 3.0), (side * 7.15, 3.6 + k * 0.32, -1.0)))
    slat = mat('Slat', 0xd6cfba, rough=0.45)
    for k in range(13):
        s = box('Slat', (9.6, 0.1, 0.28), (-1.9, 1.2 + k * 0.36, 4.6), slat, bevel=0.02)
        s.rotation_euler = (math.radians(-25), 0, 0)
    box('Panel', (2.8, 4.6, 0.06), (5.1, 3.3, 4.75), mat('AcPanel', 0x3a3d40, rough=0.45), bevel=0.04)
    for x in (-6.3, 6.3):
        for z in (-4.0, 4.0):
            box('Foot', (0.6, 0.12, 0.6), (x, 0.06, z), mat('AcFoot', 0x333333))
    export('shell_aircon')


def build_shell_washer():
    reset()
    white = mat('WasherWhite', 0xf5f6f7, rough=0.3)
    o = hollow_box('Cabinet', (14.3, 7.5, 9.3), (0, 3.75, 0), white, wall=0.12, bevel=0.35)
    cut(o, cutter_box((6.0, 0.8, 6.2), (-0.8, 7.45, 0.2)))           # top opening under the lid
    tubm = mat('Tub', 0xaeb6bc, metal=0.75, rough=0.3, double=True)
    lathe('Tub', [(2.9, 1.85), (2.9, 7.35), (3.05, 7.4)], (-0.8, 0, 0.2), tubm, seg=64)
    lathe('TubFloor', [(0, 1.85), (2.9, 1.85)], (-0.8, 0, 0.2), tubm, seg=64)
    lathe('Pulsator', [(0, 2.25), (0.4, 2.22), (1.3, 2.0), (1.4, 1.9)], (-0.8, 0, 0.2), mat('Pulsator', 0x8d99a2, rough=0.4), seg=48)
    box('Console', (14.3, 1.6, 1.4), (0, 8.2, -3.7), white, bevel=0.3, seg=4)
    for x in (-6.3, 6.3):
        for z in (-4.0, 4.0):
            box('Foot', (0.6, 0.12, 0.6), (x, 0.06, z), mat('WFoot', 0x555555))
    export('shell_washer')



def build_shell_cooker():
    reset()
    white = mat('CookerWhite', 0xf3efe6, rough=0.3)
    grey = mat('CookerGrey', 0x3a3d40, rough=0.4)
    box('Body', (13.6, 5.2, 8.8), (0.2, 2.6, 0), white, bevel=1.6, seg=6)
    box('BaseRing', (12.6, 0.3, 7.8), (0.2, 0.15, 0), grey, bevel=0.1)
    box('Lid', (12.6, 1.1, 7.8), (0.2, 5.55, 0), mat('LidWhite', 0xe9e4da, rough=0.28), bevel=0.5, seg=5)
    box('LidTop', (9.0, 0.5, 5.2), (0.2, 6.2, 0), mat('LidWhite', 0xe9e4da, rough=0.28), bevel=0.24, seg=4)
    box('Handle', (3.4, 0.36, 0.9), (0.2, 6.9, 0), grey, bevel=0.15, seg=4)
    for x in (-1.2, 1.6):
        box('HandlePost', (0.5, 0.4, 0.7), (x, 6.6, 0), grey, bevel=0.1)
    cyl('Vent', 0.4, 0.2, (3.8, 6.5, -1.6), grey, seg=24, bevel=0.04)
    box('Panel', (4.8, 2.6, 0.14), (1.0, 2.6, 4.4), grey, bevel=0.06)
    box('LeverSlot', (1.0, 1.4, 0.1), (1.0, 2.0, 4.5), mat('SlotBlack', 0x111111, rough=0.6))
    for s in (-1, 1):
        box('SideHandle', (0.5, 0.5, 2.6), (0.2 + s * 6.95, 4.3, 0), grey, bevel=0.18)
    export('shell_cooker')


def build_shell_vacuum():
    reset()
    red = mat('VacRed', 0xc0392b, rough=0.3)
    dark = mat('VacDark', 0x2a2a2a, rough=0.5)
    box('Body', (11.8, 3.8, 7.6), (0.4, 2.1, 0.2), red, bevel=1.5, seg=6)
    box('DustLid', (5.6, 0.45, 5.0), (2.6, 3.95, 0.2), mat('DustLid', 0x8a8f94, rough=0.15, alpha=0.75), bevel=0.4, seg=4)
    cyl('Inlet', 1.0, 1.1, (6.7, 2.2, 0.2), dark, axis='x', seg=40, bevel=0.06)
    torus('InletRing', 0.85, 0.12, (7.25, 2.2, 0.2), mat('InletGrey', 0x777777, metal=0.4, rough=0.4), axis='x')
    for z in (-4.15, 4.55):
        cyl('Wheel', 1.55, 0.6, (-3.4, 1.55, z), mat('Tyre', 0x151515, rough=0.8), axis='z', seg=48, bevel=0.08)
        cyl('Hub', 0.8, 0.64, (-3.4, 1.55, z), mat('Hub', 0x9aa2a8, metal=0.5, rough=0.4), axis='z', seg=32)
    cyl('Caster', 0.35, 0.3, (4.6, 0.35, 0.2), dark, axis='z', seg=24)
    box('Handle', (3.0, 0.45, 0.9), (-0.6, 5.0, 0.2), dark, bevel=0.18, seg=4)
    for x in (-1.8, 0.6):
        box('HandlePost', (0.45, 1.1, 0.7), (x, 4.45, 0.2), dark, bevel=0.12)
    for k in range(6):
        box('Exhaust', (0.08, 0.16, 3.4), (-5.65, 1.4 + k * 0.32, 0.2), dark)
    box('CordButton', (0.9, 0.16, 0.9), (-3.0, 4.03, -0.7), mat('VacGrey', 0x9aa2a8, rough=0.4), bevel=0.1)
    export('shell_vacuum')


def build_shell_fridge():
    reset()
    white = mat('FridgeWhite', 0xf2f3f4, rough=0.3)
    liner = mat('FridgeLiner', 0xe4ecef, rough=0.4)
    o = box('Cabinet', (14.3, 11.6, 9.3), (0, 5.8, 0), white, bevel=0.3, seg=4)
    cut(o, cutter_box((13.1, 4.2, 8.2), (0, 5.6, 0.9)))                    # fridge compartment above the machine bay
    box('BackLiner', (13.1, 4.2, 0.05), (0, 5.6, -3.15), liner)
    for y in (6.2,):
        box('Shelf', (13.0, 0.06, 7.6), (0, y, 0.9), mat('ShelfGlass', 0xcfe3ea, rough=0.05, alpha=0.5))
    box('Crisper', (12.6, 1.0, 6.8), (0, 4.05, 1.2), mat('Crisper', 0xd7ecf2, rough=0.1, alpha=0.6), bevel=0.1)
    box('FreezerDoor', (14.1, 3.7, 0.5), (0, 9.65, 4.9), white, bevel=0.18, seg=4)
    box('FreezerHandle', (0.35, 1.6, 0.35), (6.2, 9.4, 5.35), mat('HandleGrey', 0xb9bec2, metal=0.6, rough=0.3), bevel=0.12)
    box('Door_Panel', (14.1, 7.4, 0.55), (0, 4.0, 4.93), white, bevel=0.18, seg=4)
    box('Door_Liner', (12.6, 6.4, 0.3), (0, 4.0, 4.5), liner, bevel=0.1)
    for y in (2.2, 4.6):
        box('Door_Bin', (11.6, 0.9, 0.7), (0, y, 4.05), mat('DoorBin', 0xd7ecf2, rough=0.1, alpha=0.7), bevel=0.06)
    box('Door_Handle', (0.35, 2.4, 0.35), (6.2, 5.6, 5.45), mat('HandleGrey', 0xb9bec2, metal=0.6, rough=0.3), bevel=0.12)
    box('Kick', (13.6, 0.25, 0.1), (0, 0.13, 4.68), mat('GrilleDark', 0x333333))
    for x in (-6.2, 6.2):
        for z in (-3.8, 3.8):
            cyl('Foot', 0.35, 0.3, (x, -0.1, z), mat('FootDark', 0x222222), seg=16)
    export('shell_fridge')


def build_shell_micro():
    reset()
    body = mat('MwBody', 0xd9dcdf, metal=0.3, rough=0.35)
    cavity = mat('MwCavity', 0xe8e6df, rough=0.6)
    o = box('Cabinet', (14.3, 7.4, 9.3), (0, 3.7, 0), body, bevel=0.3, seg=4)
    cut(o, cutter_box((9.6, 3.8, 8.0), (-1.9, 4.9, 0.95)))
    box('CavityBack', (9.6, 3.8, 0.05), (-1.9, 4.9, -3.03), cavity)
    box('CavityFloor', (9.6, 0.05, 8.0), (-1.9, 3.02, 0.95), cavity)
    box('Waveguide', (1.4, 1.6, 0.05), (2.85, 5.4, 0.4), mat('WaveguideMica', 0xcbb994, rough=0.7), rot=(0, math.pi / 2, 0))
    box('Panel', (3.7, 7.1, 0.14), (5.15, 3.7, 4.68), mat('MwPanel', 0x2a2d30, rough=0.4), bevel=0.06)
    box('Display', (2.4, 0.8, 0.06), (5.15, 6.0, 4.77), mat('MwDisplay', 0x0b1a12, rough=0.2))
    door = mat('MwDoor', 0x2a2d30, rough=0.35)
    d = box('Door_Frame', (10.4, 7.0, 0.36), (-1.75, 3.7, 4.86), door, bevel=0.1, seg=3)
    cut(d, cutter_box((7.6, 3.4, 1.0), (-2.1, 4.8, 4.86)))
    box('Door_Glass', (7.7, 3.5, 0.06), (-2.1, 4.8, 4.82), mat('MwGlass', 0x10181c, rough=0.05, alpha=0.45))
    box('Door_Handle', (0.4, 5.2, 0.4), (2.95, 3.7, 5.2), mat('MwHandle', 0xb9bec2, metal=0.6, rough=0.3), bevel=0.15)
    for x in (-6.0, 6.0):
        for z in (-3.9, 3.9):
            box('Foot', (0.6, 0.12, 0.6), (x, -0.06, z), mat('MwFoot', 0x222222))
    export('shell_micro')


if __name__ == '__main__':  # importable by build_parts.py for its helpers
    for fn in (build_multimeter, build_knob, build_probe, build_outlet, build_plug,
               build_shell_strip, build_shell_kettle, build_shell_dryer, build_shell_fan, build_shell_aircon, build_shell_washer,
               build_shell_cooker, build_shell_vacuum, build_shell_fridge, build_shell_micro):
        try:
            fn()
        except Exception as e:
            import traceback
            print('FAILED', fn.__name__, e)
            traceback.print_exc()
