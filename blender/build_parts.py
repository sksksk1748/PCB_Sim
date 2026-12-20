"""Builds the bodies of the circuit-board parts and the appliance internals
and exports them together as models/parts.glb.

Run:  blender --background --factory-startup --python blender/build_parts.py -- models

Each part is an empty named P_<TYPE> at the origin with its meshes under it,
placed in the part's own frame exactly where the game used to draw it, so the
game can swap its built-in shapes for these. Leads, pads, solder joints and
anything that moves or lights up (switch knobs, LED glow, heater glow, fan
blades) stay in the game code; text markings are added by the game too.
Mesh names matter where the game recolours them: *_Band<n>, *_Lens, TermHousing.
"""
import bpy, bmesh, math, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_models as B
from build_models import box, cyl, lathe, tube, torus, cut, cutter_box, mat, to_b

_before = set()


def begin():
    global _before
    _before = set(bpy.data.objects)


def group(name):
    """Parent every object made since begin() (except boolean cutters) to a new empty."""
    e = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(e)
    for o in bpy.data.objects:
        if o in _before or o is e or o in B._cutters or o.parent is not None:
            continue
        o.parent = e
    begin()
    return e


def cylcut(r, h, pos, axis='y', seg=24):
    return cyl('cutter', r, h, pos, None, axis=axis, seg=seg)


def arc(name, profile, pos, m, a0, a1, steps=10):
    """Part of a lathe: profile spun only from angle a0 to a1 (degrees) around game y, 0° = +x."""
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    ca, sa = math.cos(math.radians(a0)), math.sin(math.radians(a0))
    verts = [bm.verts.new((r * ca, r * sa, h)) for r, h in profile]
    for a, b in zip(verts, verts[1:]):
        bm.edges.new((a, b))
    bmesh.ops.spin(bm, geom=verts + list(bm.edges), cent=(0, 0, 0), axis=(0, 0, 1),
                   angle=math.radians(a1 - a0), steps=steps, use_duplicate=False)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    o.location = to_b(pos)
    o.data.materials.append(m)
    return o


def interp(profile, x):
    for (r0, h0), (r1, h1) in zip(profile, profile[1:]):
        if h0 <= x <= h1 and h1 > h0:
            return r0 + (r1 - r0) * (x - h0) / (h1 - h0)
    return profile[0][0]


def axial_body(prefix, profile, y, m, bands=(), grow=0.006):
    """Body of an axial part along x, with colour bands that hug its profile."""
    lathe(prefix + '_Body', [(0, profile[0][1])] + profile + [(0, profile[-1][1])], (0, y, 0), m, axis='x', seg=40)
    for i, (x0, w, bm_) in enumerate(bands):
        pts = [x0 - w / 2 + w * k / 4 for k in range(5)]
        prof = [(0, pts[0])] + [(interp(profile, p) + grow, p) for p in pts] + [(0, pts[-1])]
        lathe('%s_Band%d' % (prefix, i), prof, (0, y, 0), bm_, axis='x', seg=40)


def build():
    B.reset()
    begin()
    # ---------------- materials
    black = mat('Epoxy', 0x151515, rough=0.45)
    blackgl = mat('EpoxyGloss', 0x121212, rough=0.25)
    metal = mat('Tin', 0xc3c8cc, metal=0.9, rough=0.25)
    silver = mat('SilverPaint', 0xcfd3d6, metal=0.5, rough=0.35)
    brass = mat('Brass', 0xc9a54a, metal=0.85, rough=0.3)
    whitepl = mat('WhitePlastic', 0xeeeeea, rough=0.45)
    creampl = mat('CreamPlastic', 0xe2ddd0, rough=0.5)
    darkgrey = mat('DarkGrey', 0x2b2b2b, rough=0.5)
    band = mat('BandPaint', 0x777777, rough=0.5)

    # ================= through-hole board parts (y = lead height from the game's LEADH)
    # R: carbon-film resistor, bone-shaped with 4 colour bands (recoloured by the game)
    prof = [(0.10, -0.45), (0.135, -0.43), (0.15, -0.38), (0.148, -0.30), (0.128, -0.23), (0.122, -0.2),
            (0.122, 0.2), (0.128, 0.23), (0.148, 0.30), (0.15, 0.38), (0.135, 0.43), (0.10, 0.45)]
    axial_body('R', prof, 0.28, mat('Beige', 0xd8c39a, rough=0.55),
               bands=[(-0.33, 0.06, band), (-0.15, 0.065, band), (-0.03, 0.065, band), (0.31, 0.06, band)])
    group('P_R')

    # D: 1N400x rectifier, black body with a silver cathode band
    prof = [(0.09, -0.35), (0.125, -0.33), (0.132, -0.29), (0.132, 0.29), (0.125, 0.33), (0.09, 0.35)]
    axial_body('D', prof, 0.28, blackgl, bands=[(0.25, 0.08, silver)], grow=0.004)
    group('P_D')

    # F: glass cartridge fuse with nickel end caps (the wire inside is drawn by the game)
    glass = mat('FuseGlass', 0xe6f3f7, rough=0.05, alpha=0.3, double=True)
    lathe('F_Glass', [(0.118, -0.32), (0.118, 0.32)], (0, 0.28, 0), glass, axis='x', seg=36)
    for s in (-1, 1):
        lathe('F_Cap', [(0, 0.3 * s), (0.138, 0.3 * s), (0.142, 0.33 * s), (0.142, 0.44 * s), (0.125, 0.46 * s), (0, 0.46 * s)][::s],
              (0, 0.28, 0), metal, axis='x', seg=36)
    group('P_F')

    # LED: 5 mm lens with flange (flat on the cathode side = +x) and the lead frame inside
    lens = mat('LedLens', 0xd23a33, rough=0.15, alpha=0.82)
    dome = [(0.25 * math.cos(t), 0.46 + 0.25 * math.sin(t)) for t in [k * math.pi / 2 / 8 for k in range(1, 9)]]
    o = lathe('LED_Lens', [(0, 0), (0.28, 0), (0.285, 0.03), (0.28, 0.06), (0.25, 0.065), (0.25, 0.46)] + dome,
              (0, 0.38, 0), lens, seg=40)
    cut(o, cutter_box((0.1, 0.12, 0.7), (0.31, 0.41, 0)))
    box('LED_Anvil', (0.16, 0.09, 0.05), (0.06, 0.38 + 0.3, 0), metal)
    box('LED_Post', (0.04, 0.3, 0.03), (0.127, 0.38 + 0.15, 0), metal)
    box('LED_Post2', (0.04, 0.34, 0.03), (-0.127, 0.38 + 0.17, 0), metal)
    box('LED_Wire', (0.17, 0.008, 0.008), (-0.04, 0.38 + 0.36, 0), metal)
    group('P_LED')

    # CE: aluminium electrolytic can - printed sleeve, rolled groove, vent cross, minus stripe on +x
    y0 = 0.12
    sleeve = mat('CapSleeve', 0x1f356f, rough=0.4)
    lathe('CE_Sleeve', [(0, y0 + 0.02), (0.27, y0 + 0.02), (0.3, y0 + 0.05), (0.3, y0 + 0.12), (0.285, y0 + 0.14),
                        (0.285, y0 + 0.17), (0.3, y0 + 0.19), (0.3, y0 + 0.92), (0.29, y0 + 0.95), (0.262, y0 + 0.955), (0, y0 + 0.955)],
          (0, 0, 0), sleeve, seg=48)
    lathe('CE_Seal', [(0, y0), (0.24, y0), (0.25, y0 + 0.03), (0, y0 + 0.03)], (0, 0, 0), mat('Rubber', 0x333333, rough=0.9), seg=32)
    lathe('CE_Top', [(0, y0 + 0.95), (0.262, y0 + 0.95), (0.262, y0 + 0.96), (0, y0 + 0.96)], (0, 0, 0), metal, seg=48)
    for r in (0, 90):
        box('CE_Vent', (0.36, 0.012, 0.02), (0, y0 + 0.962, 0), mat('VentLine', 0x6d7276, metal=0.6, rough=0.4), rot=(0, math.radians(r), 0))
    stripe = mat('CapStripe', 0xc9ced8, rough=0.5, double=True)
    arc('CE_Stripe', [(0.302, y0 + 0.2), (0.302, y0 + 0.91)], (0, 0, 0), stripe, -28, 28)
    for k in range(4):
        box('CE_Minus', (0.01, 0.022, 0.09), (0.305, y0 + 0.32 + k * 0.17, 0), mat('Ink', 0x1f356f, rough=0.6))
    group('P_CE')

    # CC: ceramic disc capacitor with the dipped coating running down to the leads
    o = lathe('CC_Disc', [(0, -0.06), (0.16, -0.06), (0.205, -0.048), (0.225, -0.01), (0.222, 0.02), (0.2, 0.05), (0.16, 0.062), (0, 0.062)],
              (0, 0.45, 0), mat('Ceramic', 0xd4862a, rough=0.6), axis='z', seg=40)
    cyl('CC_Drip', 0.07, 0.12, (0, 0.29, 0), mat('Ceramic', 0xd4862a, rough=0.6), r2=0.15, seg=20)
    group('P_CC')

    # SW: miniature slide switch - folded tin frame over a black base, with end tabs
    box('SW_Base', (0.58, 0.16, 0.36), (0, 0.08, 0), black, bevel=0.02)
    o = box('SW_Frame', (0.62, 0.17, 0.4), (0, 0.235, 0), metal, bevel=0.015)
    cut(o, cutter_box((0.42, 0.1, 0.16), (0, 0.33, 0)))
    for s in (-1, 1):
        box('SW_Tab', (0.06, 0.18, 0.16), (s * 0.33, 0.1, 0), metal)
    group('P_SW')
    box('SW_Knob', (0.15, 0.2, 0.15), (0, 0, 0), black, bevel=0.02)
    for k in range(3):
        box('SW_Grip', (0.15, 0.02, 0.02), (0, 0.1, -0.05 + k * 0.05), black)
    group('P_SW_knob')

    # PB: 6x6 tactile switch - black base, tin cover with a round opening, side clips
    box('PB_Base', (0.62, 0.19, 0.62), (0, 0.095, 0), black, bevel=0.02)
    o = box('PB_Cover', (0.6, 0.03, 0.6), (0, 0.205, 0), metal, bevel=0.01)
    cut(o, cylcut(0.2, 0.2, (0, 0.2, 0)))
    for s in (-1, 1):
        box('PB_Clip', (0.025, 0.16, 0.2), (s * 0.31, 0.13, 0), metal)
    for sx in (-1, 1):
        for sz in (-1, 1):
            cyl('PB_Dot', 0.035, 0.02, (sx * 0.22, 0.225, sz * 0.22), black, seg=12)
    group('P_PB')
    lathe('PB_Btn', [(0, -0.08), (0.17, -0.08), (0.17, 0.05), (0.155, 0.075), (0.12, 0.085), (0, 0.085)], (0, 0, 0),
          mat('BtnRed', 0xd23a33, rough=0.45), seg=32)
    group('P_PB_btn')

    # Q: TO-92 transistor - D-shaped body, flat face toward +z
    o = cyl('Q_Body', 0.24, 0.5, (0, 0.65, -0.03), black, seg=36, bevel=0.03)
    cut(o, cutter_box((0.6, 0.7, 0.3), (0, 0.65, 0.22)))
    group('P_Q')

    # U / U317: TO-220 regulator - epoxy body, tin tab with mounting hole and notches
    for name in ('P_U', 'P_U317'):
        box('U_Body', (1.0, 0.85, 0.24), (0, 0.92, -0.04), blackgl, bevel=0.025)
        o = box('U_Tab', (1.0, 1.25, 0.06), (0, 1.12, -0.19), metal, bevel=0.008)
        cut(o, cylcut(0.11, 0.3, (0, 1.5, -0.19), axis='z'))
        for s in (-1, 1):
            cut(o, cutter_box((0.12, 0.2, 0.3), (s * 0.5, 1.62, -0.19)))
        for x in (-0.254, 0, 0.254):
            box('U_Shoulder', (0.09, 0.08, 0.04), (x, 0.47, 0), metal)
        group(name)

    # J / TERM: one pole of a 5 mm screw terminal block (tiled per pin, recoloured for TERM)
    housing = mat('TermHousing', 0x2c8c4e, rough=0.6)
    o = box('TermHousing', (0.5, 0.72, 0.82), (0, 0.36, 0), housing, bevel=0.02)
    cut(o, cutter_box((0.6, 0.3, 0.32), (0, 0.8, 0.4)))          # stepped front top
    cut(o, cylcut(0.15, 0.24, (0, 0.72, -0.08)))                  # screw well
    cut(o, cutter_box((0.27, 0.26, 0.3), (0, 0.3, 0.42)))         # wire entry
    for s in (-1, 1):
        box('TermRib', (0.02, 0.6, 0.8), (s * 0.245, 0.33, 0), housing)
    box('TermClamp', (0.24, 0.05, 0.3), (0, 0.2, 0.3), metal)
    box('TermClampTop', (0.24, 0.05, 0.3), (0, 0.42, 0.3), metal)
    group('P_TERM_unit')
    o = lathe('TermScrew', [(0, -0.03), (0.125, -0.03), (0.13, 0.0), (0.11, 0.03), (0, 0.035)], (0, 0, 0), metal, seg=24)
    cut(o, cutter_box((0.3, 0.05, 0.04), (0, 0.035, 0)))
    group('P_TERM_screw')

    # HDR: one pole of a 2.54 mm pin header body; JMP: the jumper shunt
    box('HDR_Body', (0.48, 0.25, 0.5), (0, 0.125, 0), black, bevel=0.03)
    group('P_HDR_unit')
    o = box('JMP_Cap', (0.95, 0.5, 0.42), (0, 0, 0), black, bevel=0.04)
    for s in (-1, 1):
        cut(o, cutter_box((0.14, 0.1, 0.14), (s * 0.127, 0.25, 0)))
    box('JMP_Grip', (0.5, 0.06, 0.1), (0, 0.27, 0), black, bevel=0.02)
    group('P_JMP_cap')

    # ================= SMD board parts
    box('R0805_Base', (0.46, 0.1, 0.3), (0, 0.07, 0), mat('Alumina', 0xf1ede0, rough=0.6), bevel=0.01)
    box('R0805_Coat', (0.4, 0.03, 0.27), (0, 0.13, 0), mat('Overcoat', 0x151515, rough=0.5), bevel=0.008)
    group('P_R0805')
    box('C0805_Body', (0.46, 0.12, 0.3), (0, 0.08, 0), mat('MLCC', 0xb8935a, rough=0.55), bevel=0.02)
    group('P_C0805')
    box('LED0805_Base', (0.46, 0.06, 0.3), (0, 0.05, 0), mat('LedBase', 0xf2efe6, rough=0.5), bevel=0.01)
    box('LED0805_Lens', (0.4, 0.07, 0.26), (0, 0.115, 0), lens, bevel=0.015)
    box('LED0805_Mark', (0.05, 0.012, 0.22), (0.16, 0.152, 0), mat('CathodeMark', 0x1f9a4a))
    group('P_LED0805')
    box('D123_Body', (0.62, 0.14, 0.32), (0, 0.09, 0), black, bevel=0.03)
    box('D123_Band', (0.06, 0.012, 0.28), (0.22, 0.162, 0), silver)
    group('P_D123')
    box('TANT_Body', (0.68, 0.24, 0.42), (0, 0.14, 0), mat('Tantalum', 0xd9a520, rough=0.45), bevel=0.035)
    box('TANT_Band', (0.1, 0.012, 0.38), (-0.22, 0.262, 0), mat('TantBand', 0x6b3e12))
    group('P_TANT')
    box('SOT23_Body', (0.56, 0.14, 0.3), (0, 0.12, 0), black, bevel=0.025)
    group('P_SOT23')
    box('SOT223_Body', (1.3, 0.2, 0.7), (0, 0.14, 0), black, bevel=0.03)
    group('P_SOT223')
    o = box('SOIC8_Body', (1.3, 0.18, 0.8), (0, 0.13, 0), black, bevel=0.03)
    cut(o, cylcut(0.055, 0.04, (-0.48, 0.225, 0.25)))
    group('P_SOIC8')
    o = box('DIP4_Body', (0.72, 0.38, 0.62), (0, 0.31, 0), whitepl, bevel=0.03)
    cut(o, cylcut(0.055, 0.04, (-0.24, 0.5, 0.18)))
    cut(o, cylcut(0.09, 0.2, (-0.36, 0.42, 0), axis='y'))       # notch at the pin-1 end
    group('P_DIP4')

    # RELAY: SRD-05VDC sealed relay - blue case with a dark base
    box('RELAY_Case', (1.95, 1.42, 1.6), (0, 0.81, 0), mat('RelayBlue', 0x2257c4, rough=0.35), bevel=0.06)
    box('RELAY_Base', (1.9, 0.1, 1.55), (0, 0.05, 0), mat('RelayBase', 0x1d2430, rough=0.6))
    for sx in (-1, 1):
        for sz in (-1, 1):
            box('RELAY_Standoff', (0.12, 0.04, 0.12), (sx * 0.85, 0.02, sz * 0.68), darkgrey)
    group('P_RELAY')

    # POT: 3296-style multi-turn trimmer with brass adjusting screw
    box('POT_Body', (0.95, 0.5, 0.5), (0, 0.32, -0.15), mat('TrimBlue', 0x2860c8, rough=0.45), bevel=0.03)
    o = lathe('POT_Screw', [(0, 0.55), (0.085, 0.55), (0.09, 0.62), (0.075, 0.65), (0, 0.65)], (0.32, 0, -0.15), brass, seg=24)
    cut(o, cutter_box((0.22, 0.05, 0.035), (0.32, 0.65, -0.15)))
    group('P_POT')

    # LDR: photoresistor - epoxy disc (the game draws the cadmium track on top)
    lathe('LDR_Body', [(0, 0), (0.25, 0), (0.27, 0.025), (0.27, 0.1), (0.255, 0.12), (0, 0.12)], (0, 0.5, 0),
          mat('LdrEpoxy', 0xd9d2bf, rough=0.6), seg=40)
    group('P_LDR')

    # ================= appliance internals (static bodies; lugs/knobs/heat stay in the game)
    box('ROCKER_Body', (0.5, 0.3, 0.55), (0, 0.15, 0), black, bevel=0.02)
    box('ROCKER_Bezel', (0.6, 0.05, 0.66), (0, 0.32, 0), black, bevel=0.02)
    group('P_ROCKER')

    lathe('KSD_Body', [(0, 0.1), (0.24, 0.1), (0.25, 0.14), (0.25, 0.2), (0, 0.2)], (0, 0, 0), whitepl, seg=32)
    lathe('KSD_Cap', [(0, 0.3), (0.2, 0.3), (0.28, 0.28), (0.3, 0.22), (0.3, 0.2), (0, 0.2)][::-1], (0, 0, 0), metal, seg=40)
    o = box('KSD_Flange', (0.92, 0.03, 0.32), (0, 0.1, 0), metal, bevel=0.01)
    for s in (-1, 1):
        cut(o, cylcut(0.05, 0.1, (s * 0.36, 0.1, 0)))
    group('P_KSD')

    axial_body('TFUSE', [(0.07, -0.4), (0.105, -0.37), (0.11, -0.3), (0.11, 0.33), (0.1, 0.38), (0.06, 0.4)], 0.22,
               mat('TfuseCeramic', 0xd9d6cc, metal=0.3, rough=0.5))
    group('P_TFUSE')

    neon = mat('NeonGlass', 0xffb08a, rough=0.1, alpha=0.6)
    lathe('NEON_Lens', [(0, -0.21), (0.05, -0.205), (0.08, -0.18), (0.09, -0.14), (0.09, 0.14), (0.08, 0.18), (0.05, 0.205), (0, 0.21)],
          (0, 0.22, 0), neon, axis='x', seg=24)
    for s in (-1, 1):
        box('NEON_Electrode', (0.1, 0.03, 0.05), (s * 0.07, 0.22, 0), metal)
    group('P_NEON')

    lathe('PLATE_Body', [(0, 0), (1.9, 0), (1.97, 0.02), (2.0, 0.06), (2.0, 0.1), (1.96, 0.12), (1.45, 0.12), (1.45, 0.14),
                         (1.25, 0.14), (1.25, 0.12), (0.2, 0.12), (0.18, 0.105), (0, 0.105)][::-1], (0, 0, 0),
          mat('Steel', 0xb7bcc0, metal=0.8, rough=0.35), seg=64)
    box('PLATE_TermBlock', (0.6, 0.12, 0.35), (0, -0.06, 1.6), darkgrey)
    group('P_PLATE')

    o = box('COIL_Mica', (4.4, 0.55, 0.05), (0, 0.32, 0), mat('Mica', 0xd9cfa8, rough=0.8))
    for k in range(29):
        x = -2.0 + 4.0 * k / 28
        for y in (0.06, 0.58):
            cut(o, cutter_box((0.05, 0.1, 0.2), (x, y, 0)))
    group('P_COIL')

    o = box('BRIDGE_Body', (0.8, 0.3, 0.8), (0, 0.15, 0), black, bevel=0.03)
    cut(o, cutter_box((0.2, 0.5, 0.2), (0.4, 0.15, -0.4)))          # chamfered + corner
    group('P_BRIDGE')

    lathe('DCM_Can', [(0, 0.2), (0.44, 0.2), (0.45, 0.22), (0.45, 0.78), (0.43, 0.83), (0.38, 0.85), (0, 0.85)], (0, 0, 0), metal, seg=40)
    lathe('DCM_EndBell', [(0, 0.05), (0.42, 0.05), (0.44, 0.08), (0.44, 0.22), (0, 0.22)][::-1], (0, 0, 0), whitepl, seg=40)
    cyl('DCM_Boss', 0.11, 0.06, (0, 0.88, 0), metal, seg=24)
    for k in range(4):
        a = k * math.pi / 2 + math.pi / 4
        box('DCM_Vent', (0.16, 0.06, 0.02), (math.cos(a) * 0.451, 0.7, math.sin(a) * 0.451), darkgrey, rot=(0, -a + math.pi / 2, 0))
    group('P_DCMOTOR')

    fanm = mat('MotorShell', 0x8d9499, metal=0.5, rough=0.45)
    lathe('FANM_Shell', [(0, 0.9), (0.4, 0.9), (1.2, 0.86), (1.36, 0.8), (1.4, 0.7), (1.4, 0.12), (1.35, 0.04), (1.2, 0), (0, 0)],
          (0, 0, 0), fanm, seg=56)
    for k in range(12):
        a = k * math.pi / 6
        box('FANM_Slot', (0.35, 0.06, 0.03), (math.cos(a) * 1.41, 0.5, math.sin(a) * 1.41), darkgrey, rot=(0, -a + math.pi / 2, 0))
    cyl('FANM_Bearing', 0.22, 0.1, (0, 0.94, 0), metal, seg=28)
    box('FANM_Terminal', (1.6, 0.2, 0.4), (0, 0.1, 1.6), darkgrey, bevel=0.03)
    group('P_FANMOTOR')

    box('CAPAC_Body', (0.9, 0.55, 0.45), (0, 0.28, 0), mat('CapWhite', 0xe6e6e0, rough=0.45), bevel=0.04)
    o = box('CAPAC_Ear', (1.3, 0.04, 0.3), (0, 0.02, 0), whitepl, bevel=0.01)
    for s in (-1, 1):
        cut(o, cylcut(0.05, 0.1, (s * 0.56, 0.02, 0)))
    group('P_CAPAC')

    box('SPEED_Body', (1.7, 0.45, 0.7), (0, 0.22, 0), whitepl, bevel=0.04)
    box('SPEED_Frame', (1.78, 0.06, 0.78), (0, 0.42, 0), whitepl, bevel=0.02)
    group('P_SPEED')

    lathe('BRK_Body', [(0, 0), (0.28, 0), (0.28, 0.25), (0, 0.25)][::-1], (0, 0, 0), black, seg=32)
    lathe('BRK_Thread', [(0, 0.25), (0.2, 0.25), (0.2, 0.34), (0, 0.34)][::-1], (0, 0, 0), black, seg=32)
    cyl('BRK_Nut', 0.27, 0.06, (0, 0.3, 0), metal, seg=6)
    group('P_BREAKER')

    for name in ('P_MODE', 'P_PROG'):
        box('MODE_Body', (1.6, 0.5, 0.7), (0, 0.25, 0), creampl, bevel=0.04)
        for k in range(5):
            a = math.radians(-60 + k * 30)
            box('MODE_Tick', (0.02, 0.01, 0.1), (math.sin(a) * 0.4, 0.505, -0.05 - math.cos(a) * 0.4), mat('TickInk', 0x444444), rot=(0, -a, 0))
        group(name)
    lathe('MODE_Knob', [(0, -0.11), (0.28, -0.11), (0.28, -0.07), (0.24, -0.05), (0.22, 0.1), (0.2, 0.11), (0, 0.11)], (0, 0, 0),
          darkgrey, seg=32)
    box('MODE_Fin', (0.08, 0.1, 0.4), (0, 0.15, 0), darkgrey, bevel=0.02)
    box('MODE_Ptr', (0.05, 0.012, 0.16), (0, 0.205, -0.1), mat('PtrWhite', 0xffffff))
    group('P_MODE_knob')

    lathe('OLP_Body', [(0, 0.02), (0.3, 0.02), (0.32, 0.05), (0.32, 0.2), (0.3, 0.22), (0, 0.22)][::-1], (0, 0, 0),
          mat('OlpBlack', 0x1a1a1a, rough=0.5), seg=36)
    lathe('OLP_Cap', [(0, 0.27), (0.18, 0.27), (0.24, 0.24), (0.24, 0.22), (0, 0.22)][::-1], (0, 0, 0), metal, seg=36)
    group('P_OLP')

    shell = mat('CompShell', 0x2b2f2c, metal=0.6, rough=0.45)
    dome = [(1.55 * math.cos(t), 2.3 + 0.55 * math.sin(t)) for t in [k * math.pi / 2 / 10 for k in range(1, 11)]]
    lathe('COMP_Shell', [(0, 0.12), (1.3, 0.12), (1.5, 0.2), (1.55, 0.35), (1.55, 1.55), (1.58, 1.58), (1.58, 1.64), (1.55, 1.67),
                         (1.55, 2.3)] + dome, (0, 0, 0), shell, seg=64)
    for k in range(3):
        a = k * 2 * math.pi / 3 + 0.5
        box('COMP_Foot', (0.7, 0.06, 0.5), (math.cos(a) * 1.5, 0.15, math.sin(a) * 1.5), metal, rot=(0, -a, 0))
        cyl('COMP_Grommet', 0.14, 0.18, (math.cos(a) * 1.7, 0.09, math.sin(a) * 1.7), mat('Grommet', 0x111111, rough=0.9), seg=16)
    cyl('COMP_Fusite', 0.5, 0.12, (0, 2.86, -0.05), mat('CoverBlack', 0x111111, rough=0.6), seg=32, bevel=0.03)
    copper = mat('Copper', 0xb8743d, metal=0.9, rough=0.3)
    tube('COMP_Suction', [(1.2, 1.8, 0.4), (1.8, 1.85, 0.5), (2.2, 2.3, 0.5), (2.3, 3.0, 0.4)], 0.12, copper)
    tube('COMP_Discharge', [(0.6, 2.7, -0.7), (0.7, 3.1, -0.8), (1.1, 3.2, -0.95), (1.6, 3.0, -1.05)], 0.07, copper)
    group('P_COMP')

    for name, r, col in (('P_PSC3', 1.3, 0x7f878c), ('P_WMOTOR', 1.25, 0x9aa2a8)):
        m = mat('Motor%x' % col, col, metal=0.5, rough=0.45)
        lathe('PSC_Shell', [(0, 0.9), (r * 0.3, 0.9), (r - 0.1, 0.87), (r, 0.78), (r, 0.12), (r - 0.06, 0.03), (r - 0.2, 0), (0, 0)],
              (0, 0, 0), m, seg=56)
        for k in range(10):
            a = k * math.pi / 5
            box('PSC_Slot', (0.3, 0.05, 0.03), (math.cos(a) * (r + 0.005), 0.45, math.sin(a) * (r + 0.005)), darkgrey, rot=(0, -a + math.pi / 2, 0))
        cyl('PSC_Bearing', 0.2, 0.1, (0, 0.94, 0), metal, seg=24)
        group(name)

    lathe('DCAP_Can', [(0, 0), (0.5, 0), (0.55, 0.04), (0.55, 1.26), (0.53, 1.3), (0, 1.3)][::-1], (0, 0, 0),
          mat('CanAlu', 0xb9bec2, metal=0.7, rough=0.35), seg=48)
    lathe('DCAP_Top', [(0, 1.38), (0.48, 1.38), (0.5, 1.3), (0, 1.3)], (0, 0, 0), whitepl, seg=40)
    group('P_DUALCAP')

    for name, col in (('P_LIDSW', 0x1a1a1a), ('P_PSW', 0xe6e2d6)):
        m = mat('Sw%x' % col, col, rough=0.5)
        box('LSW_Body', (0.8, 0.4, 0.45), (0, 0.2, 0), m, bevel=0.03)
        o = box('LSW_Ear', (1.2, 0.04, 0.3), (0, 0.02, 0), m, bevel=0.01)
        for s in (-1, 1):
            cut(o, cylcut(0.05, 0.1, (s * 0.5, 0.02, 0)))
        group(name)

    lathe('VALVE_Coil', [(0, 0.05), (0.28, 0.05), (0.3, 0.08), (0.3, 0.52), (0.28, 0.55), (0, 0.55)][::-1], (0, 0, 0),
          mat('CoilBlack', 0x1a1a1a, rough=0.5), seg=36)
    o = box('VALVE_Bracket', (0.72, 0.04, 0.4), (0, 0.04, 0), metal, bevel=0.01)
    lathe('VALVE_Port', [(0, 0), (0.14, 0), (0.14, 0.45), (0.1, 0.5), (0.1, 0.7), (0, 0.7)], (0, 0.25, -0.25), creampl, axis='z', seg=24)
    group('P_VALVE')

    box('SOCKET_Body', (1.1, 0.2, 0.95), (0, 0.1, 0), whitepl, bevel=0.03)
    box('SOCKET_Face', (1.0, 0.04, 0.85), (0, 0.22, 0), whitepl, bevel=0.015)
    group('P_SOCKET')

    # ================= rice cooker, vacuum, fridge and microwave internals
    steel = mat('MagSteel', 0x9aa2a8, metal=0.8, rough=0.3)
    copper2 = mat('CoilCopper', 0xb5651d, metal=0.6, rough=0.4)
    lathe('MAGSW_Cup', [(0, 0.08), (0.34, 0.08), (0.36, 0.12), (0.36, 0.46), (0.33, 0.5), (0, 0.5)], (0, 0, 0), steel, seg=40)
    cyl('MAGSW_Magnet', 0.22, 0.08, (0, 0.53, 0), mat('Ferrite', 0x2a2a2a, rough=0.6), seg=32)
    o = box('MAGSW_Base', (1.1, 0.08, 0.42), (0, 0.04, 0), darkgrey, bevel=0.01)
    for s in (-1, 1):
        cut(o, cylcut(0.05, 0.2, (s * 0.42, 0.04, 0)))
    torus('MAGSW_Spring', 0.12, 0.02, (0, 0.62, -0.35), metal)
    group('P_MAGSW')

    cyl('HTUBE_Hot', 0.12, 2.2, (0, 0.3, 0), mat('HeatTube', 0x5a4a40, metal=0.5, rough=0.4), axis='x', seg=24)
    for s in (-1, 1):
        cyl('HTUBE_Cap', 0.16, 0.14, (s * 1.12, 0.3, 0), mat('RubberCap', 0x1a1a1a, rough=0.8), axis='x', seg=24)
        box('HTUBE_Clip', (0.08, 0.3, 0.36), (s * 0.7, 0.15, 0), metal, bevel=0.01)
    group('P_HTUBE')

    box('HBAND_Mica', (2.4, 0.04, 0.55), (0, 0.06, 0), mat('Mica', 0xd9cfa8, rough=0.8), bevel=0.01)
    box('HBAND_Hot', (2.3, 0.06, 0.42), (0, 0.11, 0), mat('BandHeat', 0x5a4a40, metal=0.5, rough=0.4), bevel=0.02)
    for x in (-0.9, -0.3, 0.3, 0.9):
        box('HBAND_Rivet', (0.08, 0.03, 0.08), (x, 0.15, 0), metal)
    group('P_HBAND')

    reelpl = mat('ReelPlastic', 0x2b2b2b, rough=0.45)
    lathe('REEL_Drum', [(0, 0.04), (1.25, 0.04), (1.25, 0.1), (0.98, 0.12), (0.98, 0.62), (1.25, 0.64), (1.25, 0.7), (0, 0.7)], (0, 0, 0), reelpl, seg=56)
    cyl('REEL_Cord', 1.08, 0.5, (0, 0.37, 0), mat('CordBlack', 0x111111, rough=0.7), seg=48)
    for k in range(5):
        torus('REEL_Turn', 1.08, 0.05, (0, 0.17 + k * 0.1, 0), mat('CordBlack', 0x111111, rough=0.7), seg=40)
    box('REEL_BrushBlock', (0.38, 0.42, 0.85), (1.3, 0.21, 0), darkgrey, bevel=0.03)
    for z in (-0.25, 0.25):
        box('REEL_Ring', (0.06, 0.12, 0.14), (1.1, 0.3, z), copper2)
    box('REEL_InBlock', (0.3, 0.3, 0.8), (-1.32, 0.15, 0), darkgrey, bevel=0.03)
    group('P_REEL')

    frame = mat('MotorFrame', 0x8d969c, metal=0.6, rough=0.4)
    lathe('UM_Frame', [(0, 0.05), (1.15, 0.05), (1.25, 0.15), (1.25, 1.45), (1.2, 1.5), (0, 1.5)], (0, 0, 0), frame, seg=48)
    lathe('UM_FanCover', [(0, 1.5), (1.45, 1.5), (1.45, 2.0), (1.3, 2.18), (0.5, 2.25), (0, 2.25)], (0, 0, 0),
          mat('FanCover', 0xb9bec2, metal=0.7, rough=0.3), seg=56)
    for k in range(12):
        a = k * math.pi / 6
        box('UM_Vent', (0.32, 0.5, 0.04), (math.cos(a) * 1.26, 0.85, math.sin(a) * 1.26), darkgrey, rot=(0, -a + math.pi / 2, 0))
    for s in (-1, 1):
        box('UM_BrushHolder', (0.35, 0.35, 0.5), (s * 1.38, 0.75, 0), darkgrey, bevel=0.03)
        cyl('UM_BrushCap', 0.12, 0.08, (s * 1.58, 0.75, 0), metal, axis='x', seg=16)
    box('UM_TermStrip', (2.2, 0.28, 0.3), (0, 0.14, -1.35), darkgrey, bevel=0.03)
    group('P_UMOTOR')

    box('DT_Body', (1.6, 0.7, 0.9), (0, 0.35, 0), mat('TimerBody', 0xeeeae0, rough=0.45), bevel=0.04)
    o = box('DT_Ear', (2.1, 0.04, 0.4), (0, 0.02, -0.1), metal, bevel=0.01)
    for s in (-1, 1):
        cut(o, cylcut(0.06, 0.2, (s * 0.9, 0.02, -0.1)))
    cyl('DT_Boss', 0.28, 0.04, (0, 0.72, -0.05), darkgrey, seg=24)
    group('P_DTIMER')

    o = box('PTC_Body', (0.7, 0.45, 0.5), (0, 0.22, 0), mat('PtcBlack', 0x1c1c1c, rough=0.5), bevel=0.04)
    for x in (-0.15, 0.15):
        cut(o, cutter_box((0.05, 0.1, 0.36), (x, 0.45, 0)))
    group('P_PTC')

    box('DSW_Body', (0.75, 0.4, 0.32), (0, 0.2, 0), mat('SwCream', 0xe6e2d6, rough=0.5), bevel=0.02)
    cyl('DSW_Plunger', 0.05, 0.1, (0.1, 0.43, 0), mat('PlungerRed', 0xd23a33, rough=0.4), seg=12)
    group('P_DOORSW')

    lathe('BULB_Socket', [(0, 0), (0.24, 0), (0.24, 0.12), (0.2, 0.14), (0, 0.14)], (0, 0, 0), darkgrey, seg=32)
    lathe('BULB_Base', [(0, 0.12), (0.16, 0.12), (0.17, 0.18), (0.16, 0.22), (0.17, 0.27), (0.16, 0.32), (0.15, 0.36), (0, 0.36)], (0, 0, 0), metal, seg=32)
    glass = mat('BulbGlass', 0xfff4d6, rough=0.05, alpha=0.55)
    lathe('BULB_Glass', [(0, 0.34), (0.13, 0.36), (0.18, 0.45), (0.28, 0.6), (0.31, 0.72), (0.28, 0.85), (0.18, 0.94), (0, 0.97)], (0, 0, 0), glass, seg=40)
    tube('BULB_Filament', [(-0.08, 0.55, 0), (-0.05, 0.7, 0), (0.05, 0.7, 0), (0.08, 0.55, 0)], 0.008, metal, res=6)
    group('P_BULB')

    box('TIM_Body', (0.9, 0.5, 0.6), (0, 0.25, 0), mat('TimerBody', 0xeeeae0, rough=0.45), bevel=0.03)
    box('TIM_Bezel', (0.4, 0.04, 0.4), (0, 0.51, 0), darkgrey, bevel=0.01)
    group('P_TIMSW')

    lathe('SPM_Can', [(0, 0), (0.46, 0), (0.5, 0.04), (0.5, 0.36), (0.46, 0.4), (0, 0.4)], (0, 0, 0), steel, seg=40)
    o = box('SPM_Ear', (1.25, 0.03, 0.32), (0, 0.38, 0), steel, bevel=0.01)
    for s in (-1, 1):
        cut(o, cylcut(0.05, 0.1, (s * 0.52, 0.38, 0)))
    group('P_SPMOTOR')

    core = mat('Lamination', 0x4a4f55, metal=0.6, rough=0.5)
    box('HVT_Core', (2.0, 1.5, 1.8), (0, 0.8, 0), core, bevel=0.02)
    for k in range(14):
        box('HVT_Lam', (2.02, 0.012, 1.82), (0, 0.1 + k * 0.1, 0), mat('LamLine', 0x34383d, metal=0.5, rough=0.6))
    for x in (-0.45, 0.45):
        box('HVT_Coil', (0.62, 1.18, 2.16), (x, 0.8, 0), copper2, bevel=0.08)
    box('HVT_Tape', (0.64, 0.4, 2.18), (0.45, 0.8, 0), mat('CoilTape', 0xe8c21e, rough=0.6), bevel=0.06)
    for s in (-1, 1):
        o = box('HVT_Foot', (0.5, 0.06, 2.2), (s * 1.15, 0.03, 0), metal, bevel=0.01)
        cut(o, cylcut(0.07, 0.2, (s * 1.2, 0.03, 0.9)))
    box('HVT_PriBlock', (0.8, 0.3, 0.3), (-0.65, 0.3, -1.05), mat('TermWhite', 0xeeeeea, rough=0.5), bevel=0.03)
    group('P_HVTRANS')

    box('HVCAP_Can', (1.1, 0.75, 0.6), (0, 0.38, 0), mat('CapCan', 0xc0c5c9, metal=0.8, rough=0.3), bevel=0.22, seg=6)
    box('HVCAP_Top', (0.8, 0.06, 0.32), (0, 0.78, 0), mat('CapTop', 0x1f3c7a, rough=0.5), bevel=0.02)
    o = box('HVCAP_Bracket', (1.6, 0.04, 0.45), (0, 0.02, 0), metal, bevel=0.01)
    for s in (-1, 1):
        cut(o, cylcut(0.06, 0.1, (s * 0.68, 0.02, 0)))
    group('P_HVCAP')

    cyl('HVD_Body', 0.1, 0.5, (0, 0.25, 0), mat('DiodeBlack', 0x1a1a1a, rough=0.4), axis='x', seg=16)
    cyl('HVD_Band', 0.105, 0.05, (0.18, 0.25, 0), mat('DiodeBand', 0xcfcfcf, rough=0.4), axis='x', seg=16)
    group('P_HVDIODE')

    alu = mat('MagAlu', 0xc8ccd0, metal=0.85, rough=0.25)
    box('MAG_Body', (1.5, 1.9, 1.5), (0, 0.95, 0), mat('MagBody', 0x9aa2a8, metal=0.8, rough=0.35), bevel=0.04)
    for k in range(9):
        box('MAG_Fin', (2.1, 0.035, 2.1), (0, 0.3 + k * 0.17, 0), alu)
    o = box('MAG_Flange', (2.4, 0.06, 2.4), (0, 1.98, 0), alu, bevel=0.02)
    for sx in (-1, 1):
        for sz in (-1, 1):
            cut(o, cylcut(0.08, 0.2, (sx * 1.0, 1.98, sz * 1.0)))
    cyl('MAG_AntennaBase', 0.42, 0.12, (0, 2.07, 0), alu, seg=32)
    lathe('MAG_Antenna', [(0, 2.1), (0.28, 2.1), (0.3, 2.3), (0.26, 2.45), (0.14, 2.55), (0, 2.58)], (0, 0, 0),
          mat('MagCap', 0x8a8f94, metal=0.5, rough=0.4), seg=32)
    box('MAG_Filter', (1.0, 0.8, 0.55), (0, 0.5, -1.2), alu, bevel=0.04)
    cyl('MAG_Ferrite', 0.12, 0.3, (0, 0.5, -1.2), mat('Ferrite', 0x2a2a2a, rough=0.6), axis='z', seg=16)
    group('P_MAGNETRON')

    B.export('parts')


if __name__ == "__main__":
    build()
