"""Builds everything else on the workbench and exports it as models/scene.glb.

Run:  blender --background --factory-startup --python blender/build_scene.py -- models

Each piece is an empty named S_<NAME> with its meshes under it.
  Placed where they stand on the bench (the game adds them at the origin):
    S_BENCH    workbench top, legs, anti-static mat and its ground cord
    S_STATION  soldering station
    S_STAND    soldering-iron stand with sponge and brass wool
    S_SPOOL    solder spool
    S_TRAY     parts tray
  In their own frame (the game moves them):
    S_IRON     soldering iron, tip at the origin, handle along +y
    S_BAT9V, S_ADAPTER2, S_ADAPTER3   power sources, origin on the desk under their centre
    S_ROTOR3, S_ROTOR5, S_ROTOR7      fan rotors, radius 1, spinning around +y
    S_LID      washing-machine lid, hinge line along x at the origin, lid toward +z
    S_KNOB     appliance knob around +y, pointer toward -z
    S_LAMP     panel indicator lamp around +y
    S_LEVER    kettle switch lever;  S_SLIDER  hair-dryer slide switch
    S_HEATCOIL hair-dryer heating spiral, facing +z
    S_PULLEY   washing-machine motor pulley around +y
    S_KEY, S_BTN  fan speed key and overload reset button (centred; KEY_Cap is recoloured)
    S_CRIMP    insulated crimp terminal, wire coming in along +x, ending at the origin
Mesh names the game looks for: ROTOR_Blade, KNOB_Body, LAMP_Lens, HEAT_Coil,
STATION_Display.
"""
import bpy, bmesh, math, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_models as B
from build_models import box, cyl, lathe, tube, torus, cut, mat, to_b
from build_parts import begin, group


def V(*a):
    return list(a)


def add(p, q, k=1.0):
    return [p[0] + q[0] * k, p[1] + q[1] * k, p[2] + q[2] * k]


def norm(v):
    l = math.sqrt(sum(c * c for c in v))
    return [c / l for c in v]


def surface(name, rows, m, thick=0.0):
    """Quad surface from a grid of game-space points; optional solidify for thickness."""
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    grid = [[bm.verts.new(to_b(p)) for p in row] for row in rows]
    for i in range(len(grid) - 1):
        for j in range(len(grid[i]) - 1):
            bm.faces.new((grid[i][j], grid[i][j + 1], grid[i + 1][j + 1], grid[i + 1][j]))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    o.data.materials.append(m)
    for p in o.data.polygons:
        p.use_smooth = True
    if thick:
        md = o.modifiers.new('solid', 'SOLIDIFY')
        md.thickness = thick
        md.offset = 0
    return o


# ---------------------------------------------------------------- materials
def mats():
    g = {}
    g['wood'] = mat('BenchWood', 0x8a6a48, rough=0.75)
    g['woodEdge'] = mat('BenchEdge', 0x6e533a, rough=0.8)
    g['esd'] = mat('ESDMat', 0x1d3d37, rough=0.95)
    g['steel'] = mat('Steel', 0xb9bec2, metal=0.9, rough=0.3)
    g['chrome'] = mat('Chrome', 0xdfe3e6, metal=1.0, rough=0.15)
    g['cast'] = mat('CastIron', 0x34373a, metal=0.55, rough=0.6)
    g['black'] = mat('BlackPlastic', 0x1a1a1a, rough=0.5)
    g['rubber'] = mat('Rubber', 0x111111, rough=0.9)
    g['station'] = mat('StationBody', 0x2b2f33, rough=0.45)
    g['panel'] = mat('StationPanel', 0x1a1c1e, rough=0.35)
    g['display'] = mat('StationDisplay', 0x2a0606, rough=0.2)
    g['grey'] = mat('GreyPlastic', 0x6b7075, rough=0.5)
    g['red'] = mat('RedPlastic', 0xd8322e, rough=0.4)
    g['yellow'] = mat('YellowPlastic', 0xe8c21e, rough=0.45)
    g['white'] = mat('WhitePlastic', 0xf2f2f2, rough=0.4)
    g['sponge'] = mat('Sponge', 0xe9c34a, rough=1.0)
    g['brass'] = mat('Brass', 0xc9a24a, metal=0.9, rough=0.4)
    g['solder'] = mat('Solder', 0xc8ccd0, metal=0.85, rough=0.3)
    g['spool'] = mat('SpoolPlastic', 0x2f6fb5, rough=0.45)
    g['grip'] = mat('IronGrip', 0x2c2f33, rough=0.65)
    g['gripBlue'] = mat('IronGripBlue', 0x2a5bd7, rough=0.5)
    g['tip'] = mat('IronTip', 0x9a9ea3, metal=0.9, rough=0.35)
    g['gy'] = mat('GroundCord', 0x2e8b3a, rough=0.6)
    g['bat'] = mat('BatBody', 0x1c1c1c, rough=0.45)
    g['adapter'] = mat('AdapterBody', 0x202224, rough=0.5)
    g['blade'] = mat('RotorBlade', 0x8a9399, rough=0.4, alpha=0.85, double=True)
    g['hub'] = mat('RotorHub', 0x333333, rough=0.45)
    g['lidFrame'] = mat('LidFrame', 0xe9edf0, rough=0.35)
    g['glass'] = mat('LidGlass', 0x8fa7b5, rough=0.08, alpha=0.4, double=True)
    g['knob'] = mat('KnobBody', 0x1a1a1a, rough=0.45)
    g['lens'] = mat('LampLens', 0x6b2a10, rough=0.2, emit=0x000000)
    g['coil'] = mat('HeatCoil', 0x5a3a2a, metal=0.4, rough=0.5)
    g['mica'] = mat('Mica', 0xd9cfa8, rough=0.7)
    g['nylon'] = mat('Nylon', 0xe8e2d0, rough=0.35, alpha=0.85)
    g['tray'] = mat('TrayPlastic', 0x3a6f8f, rough=0.5)
    g['cap'] = mat('PartBlueCap', 0x1d4fa0, rough=0.4)
    g['res'] = mat('PartResistor', 0xd9c59a, rough=0.5)
    return g


# ---------------------------------------------------------------- bench and tools
def bench(g):
    box('BENCH_Top', (72, 2.4, 46), (0, -1.26, -2), g['wood'], bevel=0.2)
    for sx in (-1, 1):
        for sz in (-1, 1):
            box('BENCH_Leg', (2.4, 30, 2.4), (sx * 33, -16.4, -2 + sz * 20), g['woodEdge'], bevel=0.1)
    box('BENCH_Apron', (66, 3.0, 1.2), (0, -3.9, 18.6), g['woodEdge'], bevel=0.08)
    # anti-static mat: top just under the game's textured mat surface at y=0
    box('ESD_Mat', (46, 0.055, 31), (0, -0.034, -2), g['esd'], bevel=0.02, seg=2)
    snap = (21.6, 0.0, 12.6)
    cyl('ESD_Snap', 0.26, 0.06, add(snap, [0, 0.02, 0]), g['steel'], seg=24)
    cyl('ESD_SnapCap', 0.14, 0.08, add(snap, [0, 0.06, 0]), g['chrome'], seg=20)
    tube('ESD_Cord', [add(snap, [0, 0.1, 0]), (22.4, 0.08, 13.4), (23.4, 0.02, 14.2), (24.2, -0.05, 16.5), (24.6, -0.05, 19.6),
                      (24.8, -0.4, 21.6), (24.9, -2.6, 21.9)], 0.06, g['gy'])
    group('S_BENCH')

    # soldering station
    cx, cz = -18.5, -9.0
    box('STATION_Body', (4.6, 2.6, 3.4), (cx, 1.35, cz), g['station'], bevel=0.15)
    box('STATION_Panel', (4.2, 2.2, 0.05), (cx, 1.35, cz + 1.69), g['panel'], bevel=0.02)
    box('STATION_Display', (2.0, 0.8, 0.04), (-19.4, 1.85, cz + 1.75), g['display'], bevel=0.02)
    cyl('STATION_Knob', 0.42, 0.3, (-17.3, 1.75, cz + 1.88), g['black'], axis='z', seg=32, bevel=0.03)
    for k in range(18):
        a = k * math.pi / 9
        box('STATION_KnobRib', (0.05, 0.05, 0.26), (-17.3 + math.cos(a) * 0.42, 1.75 + math.sin(a) * 0.42, cz + 1.88), g['black'])
    box('STATION_Pointer', (0.06, 0.25, 0.04), (-17.3, 1.93, cz + 2.04), g['white'])
    for x, lab in ((-20.0, 0), (-19.4, 1)):
        box('STATION_Button', (0.45, 0.3, 0.08), (x, 0.85, cz + 1.74), g['grey'], bevel=0.03)
    box('STATION_Power', (0.5, 0.7, 0.12), (-18.55, 0.85, cz + 1.76), g['red'], bevel=0.04)
    cyl('STATION_Socket', 0.32, 0.12, (-17.3, 0.8, cz + 1.76), g['steel'], axis='z', seg=28)
    cyl('STATION_SocketIn', 0.22, 0.14, (-17.3, 0.8, cz + 1.78), g['black'], axis='z', seg=24)
    for k in range(6):
        box('STATION_Vent', (3.4, 0.03, 0.1), (cx, 2.655, cz - 1.0 + k * 0.35), g['panel'])
    for sx in (-1, 1):
        for sz in (-1, 1):
            cyl('STATION_Foot', 0.25, 0.1, (cx + sx * 1.9, 0.05, cz + sz * 1.3), g['rubber'], seg=16)
    group('S_STATION')

    # iron stand: the iron rests with its tip at T, handle along D
    T = IRON_REST_TIP
    D = norm(IRON_REST_DIR)
    U = [0, 0, 1]
    W = [D[1] * U[2] - D[2] * U[1], D[2] * U[0] - D[0] * U[2], D[0] * U[1] - D[1] * U[0]]  # D x U
    box('STAND_Base', (4.0, 0.4, 3.0), (-15.3, 0.2, -3.9), g['cast'], bevel=0.12)
    pts = []
    turns, s0, s1 = 7, 1.9, 3.9
    for i in range(turns * 16 + 1):
        t = i / (turns * 16)
        s = s0 + (s1 - s0) * t
        R = 0.42 + 0.32 * max(0.0, (s - 3.4) / 0.5)
        ph = t * turns * 2 * math.pi
        c = add(T, D, s)
        c = add(c, U, R * math.cos(ph))
        c = add(c, W, R * math.sin(ph))
        pts.append(tuple(c))
    tube('STAND_Coil', pts, 0.04, g['chrome'], res=2)
    mid = add(T, D, 2.9)
    bot = add(mid, W, -0.44)
    tube('STAND_Post', [(bot[0], 0.38, bot[2]), (bot[0], (0.38 + bot[1]) / 2, bot[2]), (bot[0], bot[1], bot[2])], 0.08, g['steel'], res=2)
    box('STAND_Clamp', (0.3, 0.18, 0.3), (bot[0], bot[1], bot[2]), g['steel'], bevel=0.04)
    box('STAND_Sponge', (1.4, 0.18, 1.0), (-16.5, 0.49, -2.95), g['sponge'], bevel=0.05)
    lathe('STAND_Cup', [(0, 0.4), (0.5, 0.4), (0.55, 0.45), (0.55, 0.85), (0.5, 0.85), (0.5, 0.45), (0, 0.45)], (-14.1, 0, -3.0), g['chrome'], seg=32)
    for k in range(9):
        a = k * 0.7
        torus('STAND_Wool', 0.18 + 0.03 * (k % 3), 0.035, (-14.1 + math.cos(a) * 0.18, 0.62 + 0.03 * (k % 4), -3.0 + math.sin(a) * 0.18), g['brass'], seg=16)
    group('S_STAND')

    # solder spool
    sp = (-20.5, 0, -2.5)
    lathe('SPOOL_Body', [(0, 0), (1.1, 0), (1.12, 0.04), (1.1, 0.1), (0.62, 0.1), (0.62, 0.9), (1.1, 0.9), (1.12, 0.96), (1.1, 1.0), (0, 1.0)][::-1],
          sp, g['spool'], seg=48)
    lathe('SPOOL_Solder', [(0.62, 0.12), (0.95, 0.12), (0.98, 0.5), (0.95, 0.88), (0.62, 0.88)][::-1], sp, g['solder'], seg=48)
    cyl('SPOOL_Hole', 0.25, 1.02, add(sp, [0, 0.5, 0]), g['black'], seg=24)
    tube('SPOOL_Wire', [(-19.55, 0.5, -2.3), (-19.0, 0.3, -1.9), (-18.6, 0.05, -1.2), (-18.4, 0.04, -0.6)], 0.025, g['solder'])
    group('S_SPOOL')

    # parts tray with a few spares
    tc = (17.5, 0, -8.5)
    o = box('TRAY_Body', (5.0, 0.6, 3.4), add(tc, [0, 0.3, 0]), g['tray'], bevel=0.08)
    for i in range(3):
        for j in range(2):
            cut(o, B.cutter_box((1.45, 0.6, 1.45), add(tc, [(i - 1) * 1.6, 0.42, (j - 0.5) * 1.6])))
    import random
    random.seed(4)
    for k in range(5):
        x = tc[0] - 1.6 + random.uniform(-0.4, 0.4)
        z = tc[2] - 0.8 + random.uniform(-0.3, 0.3)
        cyl('TRAY_Res', 0.06, 0.5, (x, 0.2 + k * 0.03, z), g['res'], axis='x', seg=12)
    for k in range(4):
        cyl('TRAY_Cap', 0.18, 0.4, (tc[0] + random.uniform(-0.4, 0.4), 0.3, tc[2] - 0.8 + random.uniform(-0.3, 0.3)), g['cap'], seg=16)
    for k in range(6):
        box('TRAY_Led', (0.18, 0.18, 0.18), (tc[0] + 1.6 + random.uniform(-0.4, 0.4), 0.18, tc[2] + 0.8 + random.uniform(-0.4, 0.4)), g['red'], bevel=0.05)
    group('S_TRAY')


IRON_REST_TIP = (-13.0, 0.9, -4.2)
IRON_REST_DIR = (-0.821, 0.571, 0.0)


def iron(g):
    lathe('IRON_Tip', [(0, 0), (0.025, 0.02), (0.05, 0.15), (0.07, 0.5), (0.08, 0.9), (0, 0.9)][::-1], (0, 0, 0), g['tip'], seg=24)
    lathe('IRON_Barrel', [(0, 0.88), (0.13, 0.88), (0.13, 1.6), (0, 1.6)][::-1], (0, 0, 0), g['steel'], seg=28)
    lathe('IRON_Nut', [(0, 1.58), (0.2, 1.58), (0.22, 1.62), (0.22, 1.82), (0.2, 1.86), (0, 1.86)][::-1], (0, 0, 0), g['chrome'], seg=28)
    lathe('IRON_Grip', [(0, 1.85), (0.2, 1.85), (0.24, 2.0), (0.27, 2.4), (0.25, 3.6), (0.27, 4.1), (0.22, 4.4), (0, 4.4)][::-1], (0, 0, 0), g['grip'], seg=36)
    for y in (2.2, 2.5, 2.8):
        torus('IRON_Ring', 0.262, 0.03, (0, y, 0), g['gripBlue'], seg=32)
    lathe('IRON_Tail', [(0, 4.38), (0.17, 4.38), (0.15, 4.8), (0.1, 5.3), (0.07, 5.6), (0, 5.6)][::-1], (0, 0, 0), g['rubber'], seg=24)
    group('S_IRON')


def power_sources(g):
    box('BAT_Body', (4.15, 1.6, 2.6), (-0.125, 0.8, 0), g['bat'], bevel=0.14)
    box('BAT_End', (0.3, 1.5, 2.5), (2.0, 0.8, 0), g['steel'], bevel=0.05)
    box('BAT_Snap', (0.35, 0.95, 2.1), (2.3, 0.8, 0), g['black'], bevel=0.06)
    cyl('BAT_RelR', 0.09, 0.1, (2.5, 0.8, -0.5), g['red'], axis='x', seg=12)
    cyl('BAT_RelB', 0.09, 0.1, (2.5, 0.8, 0.5), g['black'], axis='x', seg=12)
    group('S_BAT9V')

    for name, cols in (('S_ADAPTER2', ('red', 'black')), ('S_ADAPTER3', ('red', 'black', 'yellow'))):
        box('ADP_Body', (3.6, 1.6, 2.8), (-0.1, 0.8, 0), g['adapter'], bevel=0.28)
        for sz in (-1, 1):
            for k in range(6):
                box('ADP_Vent', (2.2, 0.06, 0.04), (-0.2, 0.45 + k * 0.14, sz * 1.405), g['panel'])
        for z in (-0.45, 0.45):
            box('ADP_Prong', (0.6, 0.5, 0.06), (-2.15, 0.8, z), g['steel'], bevel=0.015)
        zs = (-0.5, 0.5) if len(cols) == 2 else (-0.5, 0.0, 0.5)
        for z, c in zip(zs, cols):
            cyl('ADP_Nut', 0.17, 0.12, (1.84, 0.9, z), g['steel'], axis='x', seg=6)
            cyl('ADP_Post', 0.15, 0.32, (2.06, 0.9, z), g[c], axis='x', seg=20, bevel=0.03)
            cyl('ADP_Stud', 0.05, 0.12, (2.27, 0.9, z), g['steel'], axis='x', seg=12)
        group(name)


def rotor(name, n, g, width=0.42, root=0.2, p0=38, p1=18, sweep=0.3):
    lathe('ROTOR_Hub', [(0, 0.16), (0.1, 0.15), (0.16, 0.08), (0.18, -0.08), (0.17, -0.12), (0, -0.12)], (0, 0, 0), g['hub'], seg=32)
    NR, NC = 12, 6
    for b in range(n):
        a0 = b * 2 * math.pi / n
        rows = []
        for i in range(NR + 1):
            t = i / NR
            rr = root + (1.0 - root) * t
            hw = width * (0.4 + 0.6 * math.sin(math.pi * 0.5 * min(1.0, t / 0.6)))
            hw *= math.sqrt(max(0.0, 1 - (max(0.0, t - 0.72) / 0.28) ** 2)) * 0.97 + 0.03
            th = math.radians(p0 + (p1 - p0) * t)
            a = a0 + sweep * t
            rh = [math.cos(a), 0, math.sin(a)]
            th_ = [-math.sin(a), 0, math.cos(a)]
            row = []
            for j in range(NC + 1):
                c = (j / NC * 2 - 1) * hw
                p = [rr * rh[0] + c * math.cos(th) * th_[0], c * math.sin(th), rr * rh[2] + c * math.cos(th) * th_[2]]
                row.append(p)
            rows.append(row)
        surface('ROTOR_Blade', rows, g['blade'], thick=0.03)
    group(name)


def appliance_bits(g):
    # washer lid: hinge along x at the origin, lid toward +z
    W_, D_ = 6.2, 6.4
    for (sx, sz, px, pz) in ((W_, 0.6, 0, 0.3), (W_, 0.6, 0, D_ - 0.3), (0.55, D_, -W_ / 2 + 0.275, D_ / 2), (0.55, D_, W_ / 2 - 0.275, D_ / 2)):
        box('LID_Frame', (sx, 0.2, sz), (px, 0.1, pz), g['lidFrame'], bevel=0.05)
    box('LID_Glass', (W_ - 1.0, 0.06, D_ - 1.1), (0, 0.12, D_ / 2), g['glass'])
    box('LID_Handle', (1.8, 0.16, 0.35), (0, 0.16, D_ + 0.1), g['lidFrame'], bevel=0.06)
    for x in (-2.2, 2.2):
        cyl('LID_Hinge', 0.12, 0.7, (x, 0.08, 0.0), g['grey'], axis='x', seg=16)
    group('S_LID')

    # knob, axis +y, centred like the old cylinder, pointer toward -z
    cyl('KNOB_Skirt', 0.64, 0.08, (0, -0.16, 0), g['knob'], seg=40, bevel=0.02)
    lathe('KNOB_Body', [(0, -0.12), (0.52, -0.12), (0.5, 0.12), (0.46, 0.2), (0, 0.2)][::-1], (0, 0, 0), g['knob'], seg=40)
    for k in range(20):
        a = k * math.pi / 10
        box('KNOB_Rib', (0.06, 0.28, 0.06), (math.cos(a) * 0.5, 0.02, math.sin(a) * 0.5), g['knob'], rot=(0, -a, 0))
    box('KNOB_Grip', (0.16, 0.14, 0.8), (0, 0.26, 0), g['knob'], bevel=0.05)
    box('KNOB_Pointer', (0.08, 0.02, 0.3), (0, 0.33, -0.22), g['white'])
    group('S_KNOB')

    # indicator lamp, axis +y
    torus('LAMP_Bezel', 0.24, 0.05, (0, 0.04, 0), g['chrome'], seg=32)
    lathe('LAMP_Lens', [(0, 0.16), (0.12, 0.14), (0.2, 0.08), (0.22, -0.06), (0, -0.06)], (0, 0, 0), g['lens'], seg=32)
    group('S_LAMP')

    # kettle lever 0.5 x 0.25 x 0.7
    box('LEVER_Base', (0.5, 0.12, 0.7), (0, -0.06, 0), g['grey'], bevel=0.04)
    box('LEVER_Paddle', (0.36, 0.2, 0.55), (0, 0.08, 0.04), g['black'], bevel=0.07)
    for k in range(3):
        box('LEVER_Ridge', (0.3, 0.03, 0.04), (0, 0.185, -0.12 + k * 0.12), g['grey'])
    group('S_LEVER')

    # hair-dryer slide switch 0.45 x 0.2 x 1.0
    box('SLIDER_Body', (0.45, 0.2, 1.0), (0, 0, 0), g['white'], bevel=0.08)
    for k in range(5):
        box('SLIDER_Ridge', (0.38, 0.04, 0.05), (0, 0.11, -0.3 + k * 0.15), g['grey'])
    group('S_SLIDER')

    # dryer heating spiral, facing +z
    pts = []
    for i in range(4 * 24 + 1):
        t = i / 96
        r = 0.3 + 1.1 * t
        a = t * 4 * 2 * math.pi
        pts.append((r * math.cos(a), r * math.sin(a), 0.0))
    tube('HEAT_Coil', pts, 0.06, g['coil'], res=2)
    box('HEAT_Mica', (2.9, 0.12, 0.04), (0, 0, -0.1), g['mica'])
    box('HEAT_Mica2', (0.12, 2.9, 0.04), (0, 0, -0.1), g['mica'])
    group('S_HEATCOIL')

    # fan speed key 0.36 x 0.14 x 0.5, centred
    box('KEY_Cap', (0.34, 0.14, 0.48), (0, 0, 0), g['black'], bevel=0.045)
    box('KEY_Dip', (0.26, 0.02, 0.2), (0, 0.065, 0.1), g['grey'], bevel=0.008)
    group('S_KEY')

    # overload-protector reset button, centred
    lathe('BTN_Cap', [(0, 0.1), (0.07, 0.097), (0.115, 0.065), (0.12, 0.02), (0.12, -0.08), (0, -0.08)], (0, 0, 0), g['red'], seg=28)
    torus('BTN_Ring', 0.122, 0.018, (0, -0.02, 0), g['white'], seg=28)
    group('S_BTN')

    # washing-machine motor pulley, axis +y, centred
    lathe('PULLEY_Body', [(0, -0.09), (0.9, -0.09), (0.9, -0.05), (0.76, 0.0), (0.9, 0.05), (0.9, 0.09), (0.32, 0.09),
                          (0.3, 0.16), (0.12, 0.16), (0, 0.16)], (0, 0, 0), g['hub'], seg=48)
    group('S_PULLEY')

    # insulated crimp terminal along x, wire enters from -x, ends at the origin
    lathe('CRIMP_Sleeve', [(0, -0.42), (0.1, -0.42), (0.1, -0.36), (0.085, -0.3), (0.085, -0.06), (0, -0.06)], (0, 0, 0), g['nylon'], axis='x', seg=16)
    lathe('CRIMP_Barrel', [(0, -0.07), (0.065, -0.07), (0.065, 0.02), (0, 0.02)], (0, 0, 0), g['steel'], axis='x', seg=14)
    group('S_CRIMP')


def build():
    B.reset()
    g = mats()
    begin()
    bench(g)
    iron(g)
    power_sources(g)
    rotor('S_ROTOR3', 3, g, width=0.5)
    rotor('S_ROTOR5', 5, g, width=0.32, p0=34, p1=22)
    rotor('S_ROTOR7', 7, g, width=0.22, root=0.25, p0=40, p1=28, sweep=0.2)
    appliance_bits(g)
    B.export('scene')


if __name__ == '__main__':
    build()
