"""Clean wall housing for the LilyGO T5-4.7 S3 with BME280, SCD40 and LD2410C.

Two parts: a base that screws to the wall and carries everything, and a one-piece
cover that clips over it. The cover floats off the plaster, so wall texture does
not show as uneven gaps. Nothing but the screen is visible from the front.

All sizes are in mm. Coordinates, seen from the front:
  x = left to right, 0 is the centre of the board
  y = bottom to top, 0 is the bottom outside face
  z = wall to room,  0 is the rear face against the wall

Run with cadquery installed: python housing.py
Writes STL and STEP files for both parts next to this script.
"""
import math
from pathlib import Path

import cadquery as cq

# --- Check these against your parts ---------------------------------------
STACK = 4.45           # bare back of the PCB to the front of the taped-on panel. Measured.
FOAM = 1.0             # compressed foam tape between panel and cover
POST = 9.0             # room behind the PCB. Parts and plugs measure 5.5 mm, but the
                       # 8.3 mm lever connector for the wall wires sits behind the board.
HOLE_D = 3.83          # board mounting holes. Measured.
BME_LEN, BME_WID = 15.4, 11.5   # BME280 module outline. Measured.
SCD_LEN, SCD_WID = 20.0, 11.5   # SCD40 board: connector-to-sensor length, body width. Measured.
SCD_EARS = 23.0                 # across the two mounting tabs. Measured.
SCD_HEIGHT = 5.3                # board plus sensor block. Measured.
SCD_EAR_SPACING = 15.5          # distance between the two mounting holes, in the tabs. Measured.
SCD_EAR_OFFSET = 1.0            # holes, relative to board centre: about 9 mm in from the connector end,
                                # which faces the wire slot on the right
RADAR_LEN, RADAR_WID = 22.0, 16.0  # LD2410C module

# --- Board, from LilyGO's EPD47-S3.dxf and case files ----------------------
PCB_LEN, PCB_WID, PCB_T = 118.12, 63.12, 1.2   # thickness measured
HOLES = [(54.06, 27.05), (54.06, -27.05), (-54.04, 27.05), (-54.04, -16.55)]
WINDOW_W, WINDOW_H = 104.4, 59.0
WINDOW_DX = -3.7       # window centre relative to the board centre
USB_OVERHANG = 1.5     # USB-C sticks out past the board on the right
USB_DY = 7.8           # USB-C centre above the board centre, seen from the front (7.79 in the DXF)
USB_W, USB_T, USB_LEN = 8.94, 3.26, 7.35   # USB-C socket body, on the back of the board
PLUG_W, PLUG_T = 12.5, 7.0                 # overmold of a plugged-in cable, around the socket centre
RIBBON_X = (30.7, 50.7)  # notch in the bottom edge where the panel ribbon wraps round (DXF)

# --- Housing ---------------------------------------------------------------
WALL, FLOOR, FACE = 2.0, 2.4, 2.0
WALL_GAP = 3.0         # shadow gap between cover and plaster
CHIN = 25.0            # sensor compartment height; fits the SCD40's 23 mm tabs with 1 mm either side
DIVIDER = 1.6
BOARD_HALF = 33.0      # room for the panel above and below the board centre
CORNER_R = 2.5
FRONT_CHAMFER = 0.8
WINDOW_CHAMFER = 1.5
SKIN_RIM = 1.2         # edge of the cover around the textured skin
SKIN_RECESS = 1.0      # recess depth, which is also the skin's base thickness
SKIN_RELIEF = 0.7      # height of the texture above the rim
FIT = 0.25

W = 152.0              # covers the old iSense spot, about 146 mm wide
RIGHT_EXTRA = 13.0     # extra width on the right for the knob
TOP_MARGIN = 16.0      # border above the screen
CENTRE_X = WINDOW_DX                          # the screen sits centred left to right
HALF_W = W / 2
OUT_X0, OUT_X1 = CENTRE_X - HALF_W, CENTRE_X + HALF_W + RIGHT_EXTRA
CAV_X0, CAV_X1 = OUT_X0 + WALL, OUT_X1 - WALL
MARGIN = HALF_W - WINDOW_W / 2                # border left and right of the screen

CHIN_TOP = WALL + CHIN
BAY_BOT = CHIN_TOP + DIVIDER
PCB_CY = BAY_BOT + BOARD_HALF
H = PCB_CY + WINDOW_H / 2 + TOP_MARGIN
CAV_Y1 = H - WALL
CENTRE_Y = H / 2
CHIN_CY = WALL + CHIN / 2

PCB_REAR = FLOOR + POST
PCB_FRONT = PCB_REAR + PCB_T
PANEL_FRONT = PCB_REAR + STACK

# The panel covers every mounting hole, so the board and panel sit on pins from behind
# and lift off as one unit. Crush ribs grip the holes; print the test strip first.
POST_D = 6.0
PIN_CORE_D = 3.3
PIN_RIB_D = 3.95       # across the rib tips. Set this from the test strip result.
PIN_RIB_W = 0.6
PIN_H = 0.9            # test strip and default pin height
PIN_LEAD = 0.3         # taper at the tip
PIN_FIT = PIN_RIB_D - HOLE_D   # rib interference; the sensor pins use the same fit
# The printed board pins were a little loose and short. Only the four screen pins change;
# the sensor pins keep the fit above. 4.05 was still loose on the print, so now 4.15.
SCREEN_PIN_TIGHTEN = 0.20                          # extra rib interference, on diameter
SCREEN_PIN_RIB_D = PIN_RIB_D + SCREEN_PIN_TIGHTEN  # 4.15 across the rib tips, 0.32 interference
# Rib diameters on the test strip. Press the real board's hole onto each, then set
# SCREEN_PIN_TIGHTEN so SCREEN_PIN_RIB_D matches the best one.
PIN_TEST_SIZES = (4.05, 4.10, 4.15, 4.20, 4.25)
SCREEN_PIN_EXTRA_LEN = 1.0
SCREEN_PIN_H = PIN_H + SCREEN_PIN_EXTRA_LEN        # 1.9: tip ends 0.7 mm past the PCB's front face,
                                                   # in the gap behind the panel. LilyGO's full.stp has the
                                                   # panel at most 1.97 thick, so with the measured STACK the
                                                   # gap is about 1.28 and the tip stays 0.58 clear.
SCREEN_PIN_LEAD = 0.5  # longer taper, so the tighter pin still finds the hole

SCD_HOLE_D = 2.2       # SCD40 tab holes. Measured.
BME_HOLE_D = 3.0       # BME280 holes, 10 mm apart, centres 2.5 mm from the long edge. Measured.
BME_HOLE_SPACING = 10.0
BME_HOLE_INSET = 2.5
RADAR_T = 1.55         # LD2410C board thickness; 1 mm of bare edge all round. Measured.

# Rotary knob: DFRobot SEN0235 (EC11 module). Outline from DFRobot's dimension drawing
# (SEN0235_ec11_dimension_v1.pdf): a 27.43 x 18.41 mm body with a round-ended ear on each long
# side, holes on the ear centres, the ears halfway along the body. It mounts with the long side
# left to right and the ears up and down, so the shaft passes beside the main board.
# The first model had the body turned 90 degrees (27.5 up and down), which is why the printed
# board hit the bottom-right screen pin post and nearly touched the side wall.
KNOB_X = 65.5                  # shaft and hole line. Was 67.0.
KNOB_DY = -13.0                # shaft below the board centre. Was -16.0: the body now passes above
                               # the bottom-right screen pin post instead of hitting it.
KNOB_Y = PCB_CY + KNOB_DY
ENC_BOARD_L, ENC_BOARD_W = 27.43, 18.41  # body, left to right and up and down. Datasheet; measured 27.5 x 18.3.
ENC_EAR_W, ENC_EAR_R = 8.15, 4.07        # ear width and end radius, scaled from the drawing
ENC_BOARD_T = 1.3              # Measured.
ENC_HOLE_D = 3.13              # ear holes. Measured.
ENC_HOLE_SPACING = 25.4        # DFRobot's drawing (by hand it measured 25.8; the pin cores still fit that)
ENC_EAR_REACH = ENC_HOLE_SPACING / 2 + ENC_EAR_R   # hole line to ear tip
ENC_BLOCK = 4.25               # encoder body above the board. Measured.
ENC_SHAFT = 25.0               # board surface to shaft tip. Measured.
ENC_SHAFT_D = 6.0              # Measured. The first 2 mm above the block is a 7 mm collar.
ENC_PIN_H = 1.6                # knob pins: 0.3 mm through the board, so the top one stays under the USB plug
ENC_REST_DX = 9.5              # rests under the body, between the encoder legs and the wire pads
KNOB_HOLE_D = 7.5
ENC_REAR = 3.4                 # back of the knob board, on short posts above the floor
RIM = PANEL_FRONT + FOAM                      # inner face of the cover
TOTAL_DEPTH = RIM + FACE
BASE_RIM_TOP = WALL_GAP + 3.0
RADAR_TILT = 20.0                             # degrees to the right, away from the cabinet
# Fit across the 16 mm side. The first print (0.3 mm per side) had about 1 mm of play there.
RADAR_WID_FIT = 0.1                           # gap per side between the board and the pocket walls
RADAR_RIB = 0.3                               # crush ribs on those walls: 15.6 mm between rib tips
RADAR_REST = 11.0                             # height of the module's rear face at its centre
RADAR_WINDOW_W, RADAR_WINDOW_H = 34.0, 22.0   # thinned area of the front, seen from behind
RADAR_WINDOW_DX = 4.0                         # window shift towards where the radar points
RADAR_FACE = 1.0                              # front thickness over the radar, plain cover

SCD_X = -14.0
BME_X = -66.0
RADAR_X = 26.0
SCREW_X = (-50.0, 52.0)                       # hidden cover screws, from below
SCREW_HOLE_D, SCREW_HOLE_DEPTH = 2.6, 7.0     # M3 screws cut their own thread in the base
BME_BAFFLE_X = -56.0                          # wall between the BME280 and everything else
WIRE_SLOT_W = 9.5                             # open-topped wire slots in the divider. Was 8.0.
WIRE_SLOT_FLOOR = 5.0                         # slot bottom above the wall. Was 6.0, so 1 mm deeper.
TERMINAL_L, TERMINAL_W = 20.0, 14.0           # 2-way lever connector for the wall wires. It lies loose
                                              # behind the board; the base has no cradle for it.
LEAD_IN = 0.8                                 # guides the cover onto the base
SCREW_Z = 11.0
CATCH_X = (-45.0, 40.0)                       # hidden snap catches along the top
CATCH_Z = 12.0
# Posts that hold up the cover's top border from behind. At the bottom the divider and the radar
# walls already stand up to the cover's inner face; at the top only the two snap tongues held it,
# so the border above the screen could be pressed in and rock. Three thick posts stand in the
# strip between the panel and the top edge, clear of the panel, the UP arrow and the tongues.
TOP_POST_X = (-61.0, 0.0, 61.0)
TOP_POST_W = 16.0                           # along the top edge
TOP_POST_Y0 = PCB_CY + BOARD_HALF + 1.0     # 1 mm above the room kept for the panel
TOP_POST_Y1 = CAV_Y1 - FIT - 1.6 - 1.0      # 1 mm below the base's top rim
TOP_POST_Y1_MID = TOP_POST_Y1 - 2.0         # the middle one stops 3 mm short of the rim, so warm air
                                            # still reaches the top notches behind it
TOP_POST_FILLET = 1.5                       # fillet where each post meets the floor
TOP_POST_GAP = 0.15                         # print gap under the cover's inner face


def box(x0, x1, y0, y1, z0, z1):
    return (cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False)
            .translate((x0, y0, z0)))


def cyl_z(x, y, d, z0, z1):
    return cq.Workplane("XY").workplane(offset=z0).center(x, y).circle(d / 2).extrude(z1 - z0)


def cyl_y(x, z, d, y0, y1):
    return cq.Workplane("XZ", origin=(x, y1, z)).circle(d / 2).extrude(y1 - y0)


def crush_pin(x, y, z0, rib_d=PIN_RIB_D, core_d=PIN_CORE_D, height=PIN_H,
              lead=PIN_LEAD, rib_w=PIN_RIB_W):
    """Short pin with four crush ribs that grip a board hole, tapered at the tip."""
    top = z0 + height
    pin = cyl_z(x, y, core_d, z0, top)
    for angle in (0, 90, 180, 270):
        rib = (box(-rib_w / 2, rib_w / 2, 0, rib_d / 2, z0, top)
               .rotate((0, 0, 0), (0, 0, 1), angle).translate((x, y, 0)))
        pin = pin.union(rib)
    envelope = cyl_z(x, y, rib_d + 0.02, z0 - 0.01, top - lead).union(
        cq.Workplane(obj=cq.Solid.makeCone(rib_d / 2 + 0.01, core_d / 2 - 0.15, lead,
                                            pnt=cq.Vector(x, y, top - lead))))
    return pin.intersect(envelope)


def sensor_pin(x, y, z0, hole_d):
    """Crush-rib pin for a sensor board hole, with the same fit as the main board's pins.
    It goes right through the board, so it is taller and grips better."""
    return crush_pin(x, y, z0, rib_d=hole_d + PIN_FIT, core_d=hole_d - 0.5, height=2.2,
                     lead=0.5, rib_w=0.45 if hole_d < 2.6 else 0.5)


def pin_test():
    """Small flat strip with the exact screen pin at each size in PIN_TEST_SIZES, on the same
    Ø6 post, with the rib diameter raised next to each. Press a board hole onto each pin."""
    pitch, post_top = 13.0, 4.0
    n = len(PIN_TEST_SIZES)
    body = box(-6.5, (n - 1) * pitch + 6.5, -10.5, 4.5, 0, 1.6).edges("|Z").fillet(2)
    for i, rib_d in enumerate(PIN_TEST_SIZES):
        x = i * pitch
        body = body.union(cyl_z(x, 0, POST_D, 0, post_top))
        body = body.union(crush_pin(x, 0, post_top, rib_d=rib_d, height=SCREEN_PIN_H,
                                    lead=SCREEN_PIN_LEAD))
        body = body.union(cq.Workplane("XY").workplane(offset=1.6).center(x, -7.0)
                          .text(f"{rib_d:.2f}", 3.2, 0.6, combine=False))
    return body


def base():
    """Screws to the wall and carries the board and all sensors."""
    x0, x1 = CAV_X0 - FIT, CAV_X1 + FIT
    plate_x0, plate_x1 = CAV_X0 + FIT, CAV_X1 - FIT
    plate_y0, plate_y1 = WALL + FIT, CAV_Y1 - FIT
    body = (box(plate_x0, plate_x1, plate_y0, plate_y1, 0, BASE_RIM_TOP)
            .edges("|Z").fillet(1.5))
    body = body.cut(box(plate_x0 + 1.6, plate_x1 - 1.6, plate_y0 + 1.6, plate_y1 - 1.6,
                        FLOOR, BASE_RIM_TOP + 1))

    # Divider between board and sensors, wall beside the radar, low baffle
    body = body.union(box(plate_x0, plate_x1, CHIN_TOP, BAY_BOT, FLOOR - 0.5, RIM - FIT))
    body = body.union(box(4.0, 5.6, plate_y0, CHIN_TOP, FLOOR - 0.5, RIM - FIT))
    body = body.union(box(-31.0, -29.8, plate_y0, 20.0, FLOOR - 0.5, RIM - 2))
    body = body.union(box(BME_BAFFLE_X, BME_BAFFLE_X + 1.2, plate_y0, 20.0, FLOOR - 0.5, RIM - 2))

    # Board posts with crush-rib pins; the board and panel lift off as one unit
    for hx, hy in HOLES:
        body = body.union(cyl_z(hx, PCB_CY + hy, POST_D, FLOOR - 0.5, PCB_REAR))
        body = body.union(crush_pin(hx, PCB_CY + hy, PCB_REAR, rib_d=SCREEN_PIN_RIB_D,
                                    height=SCREEN_PIN_H, lead=SCREEN_PIN_LEAD))

    # SCD40: two posts with crush-rib pins through the tab holes, one rest under the far end
    rest_x = SCD_X - SCD_LEN / 2 + 4
    body = body.union(box(rest_x - 2, rest_x + 2, CHIN_CY - 5, CHIN_CY + 5,
                          FLOOR - 0.5, FLOOR + 6))
    ear_x = SCD_X + SCD_EAR_OFFSET
    for s in (-1, 1):
        ear_y = CHIN_CY + s * SCD_EAR_SPACING / 2
        body = body.union(cyl_z(ear_x, ear_y, 4.5, FLOOR - 0.5, FLOOR + 6))
        body = body.union(sensor_pin(ear_x, ear_y, FLOOR + 6, SCD_HOLE_D))

    # BME280: two slim posts with pins through its holes (hole edge at the bottom), and a
    # thin rail under the far side, so the plastic takes as little heat path as possible
    bme_hole_y = CHIN_CY - BME_WID / 2 + BME_HOLE_INSET
    for s in (-1, 1):
        hx = BME_X + s * BME_HOLE_SPACING / 2
        body = body.union(cyl_z(hx, bme_hole_y, 4.6, FLOOR - 0.5, FLOOR + 7))
        body = body.union(sensor_pin(hx, bme_hole_y, FLOOR + 7, BME_HOLE_D))
    rail_y = CHIN_CY + BME_WID / 2 - 3.2
    body = body.union(box(BME_X - 4, BME_X + 4, rail_y - 0.6, rail_y + 0.6, FLOOR - 0.5, FLOOR + 7))

    # Knob board: two posts with pins through its ear holes, two rests under the body,
    # clear of the encoder's legs and the wire pads at the left end
    for s in (-1, 1):
        ky = KNOB_Y + s * ENC_HOLE_SPACING / 2
        body = body.union(cyl_z(KNOB_X, ky, 5.6, FLOOR - 0.5, ENC_REAR))
        body = body.union(crush_pin(KNOB_X, ky, ENC_REAR, rib_d=ENC_HOLE_D + PIN_FIT,
                                    core_d=ENC_HOLE_D - 0.5, height=ENC_PIN_H, lead=0.4, rib_w=0.5))
        rx = KNOB_X + s * ENC_REST_DX
        body = body.union(box(rx - 1, rx + 1, KNOB_Y - 2.5, KNOB_Y + 2.5, FLOOR - 0.5, ENC_REAR))

    # LD2410C: four sloped corner rests with a locating lip. The antenna faces the
    # room and is angled away from the cabinet on the left. The centre stays open
    # for the pins and wires.
    def on_radar_plane(part):
        return (part.rotate((0, 0, 0), (0, 1, 0), RADAR_TILT)
                .translate((RADAR_X, CHIN_CY, RADAR_REST)))

    half_l, half_w = RADAR_LEN / 2, RADAR_WID / 2
    tilt = math.radians(RADAR_TILT)
    above_plane = on_radar_plane(box(-60, 60, -30, 30, 0, 40))
    for sx in (-1, 1):
        for sy in (-1, 1):
            u0, u1 = sorted((sx * (half_l + 1.5), sx * (half_l - 0.9)))
            v0, v1 = sorted((sy * (half_w + 1.5), sy * (half_w - 0.9)))
            x0 = RADAR_X + u0 * math.cos(tilt)
            x1 = RADAR_X + u1 * math.cos(tilt)
            pillar = box(x0, x1, CHIN_CY + v0, CHIN_CY + v1, FLOOR - 0.5, RIM - FIT).cut(above_plane)
            body = body.union(pillar)
            lu0, lu1 = sorted((sx * (half_l + 0.3), sx * (half_l + 1.5)))
            lv0, lv1 = sorted((sy * (half_w + RADAR_WID_FIT), sy * (half_w + 1.5)))
            wu0, wu1 = sorted((sx * (half_l + 1.5), sx * (half_l - 0.9)))
            wv0, wv1 = sorted((sy * (half_w + 1.5), sy * (half_w - 0.9)))
            body = body.union(on_radar_plane(box(lu0, lu1, wv0, wv1, -2.0, 1.2)))
            body = body.union(on_radar_plane(box(wu0, wu1, lv0, lv1, -2.0, 1.2)))
            # Crush rib on the long-edge wall, tapered at the top so the board finds its way in
            wall_v = sy * (half_w + RADAR_WID_FIT)
            tip_v = wall_v - sy * RADAR_RIB
            root_v = wall_v + sy * 0.3
            rib_u = sx * (half_l - 0.5)
            rib = (cq.Workplane("YZ", origin=(rib_u - 0.4, 0, 0))
                   .polyline([(root_v, -0.5), (tip_v, -0.5), (tip_v, 0.6), (wall_v, 1.2), (root_v, 1.2)])
                   .close().extrude(0.8))
            body = body.union(on_radar_plane(rib))

    # Snap clips at the middle of the two short edges (at right angles to the pin row).
    # A slim column rises from the floor beside the edge; its hook reaches 0.6 mm over the
    # 1 mm bare edge, with a sloped top so the board clicks in when pressed down.
    for sx in (-1, 1):
        cu0, cu1 = sorted((sx * (half_l + 0.25), sx * (half_l + 1.25)))
        cx0 = RADAR_X + cu0 * math.cos(tilt)
        cx1 = RADAR_X + cu1 * math.cos(tilt)
        column = box(min(cx0, cx1) - 0.4, max(cx0, cx1) + 0.4, CHIN_CY - 3, CHIN_CY + 3,
                     FLOOR - 0.5, RIM - FIT).cut(above_plane)
        body = body.union(column)
        body = body.union(on_radar_plane(box(cu0, cu1, -3, 3, -0.5, RADAR_T + 1.2)))
        edge = sx * half_l
        hook = (cq.Workplane("XZ", origin=(0, 3, 0))
                .polyline([(edge + sx * 0.25, RADAR_T + 0.1), (edge - sx * 0.6, RADAR_T + 0.1),
                           (edge + sx * 0.25, RADAR_T + 1.2)]).close().extrude(6))
        body = body.union(on_radar_plane(hook))

    # Open-topped wire slots in the divider, so a sensor and its plug can come out
    # without threading anything. Close them with a foam strip, so warm air from the
    # board stays out of the sensor compartment.
    for x in (-3.0, RADAR_X):
        body = body.cut(box(x - WIRE_SLOT_W / 2, x + WIRE_SLOT_W / 2,
                            CHIN_TOP - 0.1, BAY_BOT + 0.1, WIRE_SLOT_FLOOR, RIM + 1))

    # Lugs for the two hidden cover screws
    for x in SCREW_X:
        body = body.union(box(x - 4, x + 4, plate_y0, plate_y0 + 8.0, FLOOR - 0.5, SCREW_Z + 4))
        body = body.cut(cyl_y(x, SCREW_Z, SCREW_HOLE_D, plate_y0 - 0.1, plate_y0 + SCREW_HOLE_DEPTH))

    # Snap tongues along the top, each with a small barb that clicks into the cover
    for x in CATCH_X:
        ty1 = plate_y1
        body = body.union(box(x - 7, x + 7, ty1 - 1.6, ty1, FLOOR - 0.5, CATCH_Z + 1.2))
        # Ramp on the room side to click on, gentler slope behind so it can be released
        barb = (cq.Workplane("YZ", origin=(x - 7, 0, 0))
                .polyline([(ty1 - 0.5, CATCH_Z - 1.3), (ty1 + FIT + 0.6, CATCH_Z - 0.7),
                           (ty1 - 0.5, CATCH_Z + 0.5)]).close().extrude(14))
        body = body.union(barb)

    # Posts under the cover's top border, so it cannot be pressed in or rock
    for x in TOP_POST_X:
        y1 = TOP_POST_Y1_MID if x == 0.0 else TOP_POST_Y1
        r = TOP_POST_FILLET
        pad = box(x - TOP_POST_W / 2 - r - 1, x + TOP_POST_W / 2 + r + 1, TOP_POST_Y0 - r - 1, y1 + r + 1,
                  FLOOR - 0.5, FLOOR)
        post = (box(x - TOP_POST_W / 2, x + TOP_POST_W / 2, TOP_POST_Y0, y1, FLOOR - 0.5, RIM - TOP_POST_GAP)
                .edges("|Z").fillet(1.5))
        post = (pad.union(post).edges(cq.selectors.BoxSelector(
            (x - TOP_POST_W / 2 - 0.5, TOP_POST_Y0 - 0.5, FLOOR - 0.01), (x + TOP_POST_W / 2 + 0.5, y1 + 0.5, FLOOR + 0.01))).fillet(r))
        body = body.union(post.intersect(box(x - 40, x + 40, TOP_POST_Y0 - r - 0.5, y1 + r + 0.5, FLOOR - 0.5, 40)))

    # Warm air leaves behind the cover, through notches in the top edge of the base
    for x in (-30.0, -18.0, -6.0, 6.0, 18.0, 30.0):
        body = body.cut(box(x - 2.5, x + 2.5, plate_y1 - 1.7, plate_y1 + 0.1, -0.1, BASE_RIM_TOP + 0.1))

    # Hidden side notches, all opening into the shadow gap behind the cover:
    # outlets high in the sensor and radar sections, and inlets low in the board section
    side_notches = [(CHIN_TOP - 7.0, CHIN_TOP - 1.0), (BAY_BOT + 6.0, BAY_BOT + 12.0), (BAY_BOT + 18.0, BAY_BOT + 24.0)]
    for y0, y1 in side_notches:
        body = body.cut(box(plate_x0 - 0.1, plate_x0 + 1.7, y0, y1, -0.1, BASE_RIM_TOP + 0.1))
        body = body.cut(box(plate_x1 - 1.7, plate_x1 + 0.1, y0, y1, -0.1, BASE_RIM_TOP + 0.1))

    # Large cable opening, centred on the housing, for the wires from the wall
    body = body.cut(box(CENTRE_X - 20, CENTRE_X + 20, CENTRE_Y - 12, CENTRE_Y + 15, -0.1, FLOOR + 0.1))

    # Long screw slots, so the base fits the existing holes or new plugs
    slot_y = CENTRE_Y + 1.5
    for sign in (-1, 1):
        a, b = sorted((CENTRE_X + sign * 26, CENTRE_X + sign * 46))
        body = body.cut(cq.Workplane("XY").workplane(offset=-0.1).center((a + b) / 2, slot_y)
                        .slot2D(b - a, 4.5).extrude(FLOOR + 0.2))

    # Raised labels on the floor, so nothing needs a manual to find
    labels = [("BME280", BME_X, 23.0, 3.2), ("SCD40", -5.0, 23.4, 3.2), ("RADAR", 50.0, 18.0, 3.2),
              ("UP", CENTRE_X - 35.0, H - 14.0, 5.0)]
    for text, x, y, size in labels:
        body = body.union(cq.Workplane("XY").workplane(offset=FLOOR - 0.05).center(x, y)
                          .text(text, size, 0.45, combine=False))
    arrow_y = H - 8.0
    body = body.union(cq.Workplane("XY").workplane(offset=FLOOR - 0.05)
                      .polyline([(CENTRE_X - 38, arrow_y), (CENTRE_X - 32, arrow_y), (CENTRE_X - 35, arrow_y + 3.5)])
                      .close().extrude(0.45))

    # Trim the lower SCD40 boss so it stays inside the cover
    body = body.cut(box(plate_x0 - 1, plate_x1 + 1, -1, plate_y0, -1, RIM + 1))
    return body


def cover(textured=False):
    """One-piece front and side walls. Only the screen shows from the front.

    With textured=True the front gets a shallow recess for the separate textured
    skin from texture_skin.py, which sits on top and carries the window bevel.
    """
    body = box(OUT_X0, OUT_X1, 0, H, WALL_GAP, TOTAL_DEPTH)
    body = body.edges("|Z").fillet(CORNER_R)
    body = body.faces(">Z").edges().chamfer(FRONT_CHAMFER)
    body = body.cut(box(CAV_X0, CAV_X1, WALL, CAV_Y1, WALL_GAP - 0.1, RIM))

    # Lead-in inside the rear edge, so the cover finds its own way onto the base
    lead_in = (cq.Workplane("XY").workplane(offset=WALL_GAP - 0.01)
               .center((CAV_X0 + CAV_X1) / 2, (WALL + CAV_Y1) / 2)
               .rect(CAV_X1 - CAV_X0 + 2 * LEAD_IN, CAV_Y1 - WALL + 2 * LEAD_IN)
               .workplane(offset=LEAD_IN + 0.01)
               .rect(CAV_X1 - CAV_X0, CAV_Y1 - WALL).loft(combine=True))
    body = body.cut(lead_in)

    if textured:
        recess = (box(OUT_X0 + SKIN_RIM, OUT_X1 - SKIN_RIM, SKIN_RIM, H - SKIN_RIM,
                      TOTAL_DEPTH - SKIN_RECESS, TOTAL_DEPTH + 0.1)
                  .edges("|Z").fillet(CORNER_R - 1.0))
        body = body.cut(recess)
        win = (cq.Workplane("XY").workplane(offset=RIM - 0.1).center(WINDOW_DX, PCB_CY)
               .rect(WINDOW_W + 1.0, WINDOW_H + 1.0).extrude(FACE + 0.2))
        body = body.cut(win)
    else:
        # Screen window with a shallow bevel towards the room
        win = (cq.Workplane("XY").workplane(offset=RIM - 0.1)
               .center(WINDOW_DX, PCB_CY).rect(WINDOW_W, WINDOW_H).extrude(FACE + 0.2))
        body = body.cut(win)
        bevel = (cq.Workplane("XY").workplane(offset=TOTAL_DEPTH - WINDOW_CHAMFER)
                 .center(WINDOW_DX, PCB_CY).rect(WINDOW_W, WINDOW_H)
                 .workplane(offset=WINDOW_CHAMFER + 0.01)
                 .rect(WINDOW_W + 2 * WINDOW_CHAMFER, WINDOW_H + 2 * WINDOW_CHAMFER).loft(combine=True))
        body = body.cut(bevel)

    # Hole for the knob shaft
    body = body.cut(cyl_z(KNOB_X, KNOB_Y, KNOB_HOLE_D, RIM - 0.1, TOTAL_DEPTH + 0.2))

    # Thin the front over the radar from behind. Nothing shows from the room: on the
    # textured cover the skin alone covers this opening.
    radar_top = TOTAL_DEPTH - SKIN_RECESS + 0.1 if textured else TOTAL_DEPTH - RADAR_FACE
    window_x = RADAR_X + RADAR_WINDOW_DX
    body = body.cut(box(window_x - RADAR_WINDOW_W / 2, window_x + RADAR_WINDOW_W / 2,
                        CHIN_CY - RADAR_WINDOW_H / 2, CHIN_CY + RADAR_WINDOW_H / 2,
                        RIM - 0.1, radar_top))

    # Air inlets in the underside, out of sight at eye level
    for x in (-73.0, -68.5, -64.0, -59.5, -43.0, -38.5, -34.0, -27.0, -22.5, -18.0, -13.5, -9.0, -4.5):
        body = body.cut(box(x, x + 2.5, -0.1, WALL + 0.1, 6.5, RIM - 3.0))
    for x in (12.0, 16.5, 21.0, 25.5, 30.0, 34.5):
        body = body.cut(box(x, x + 2.5, -0.1, WALL + 0.1, 6.5, RIM - 3.0))

    # Hidden screw holes in the underside
    for x in SCREW_X:
        body = body.cut(cyl_y(x, SCREW_Z, 3.4, -0.1, WALL + 0.1))

    # Blind grooves for the snap tongues: no opening shows on the outside
    for x in CATCH_X:
        body = body.cut(box(x - 7.5, x + 7.5, CAV_Y1 - 0.1, CAV_Y1 + 1.0, CATCH_Z - 1.6, CATCH_Z + 0.6))

    return body


if __name__ == "__main__":
    out = Path(__file__).parent
    wall_part, front = base(), cover()
    # STEP files keep the assembled position. The cover STL lies face-down, ready to print.
    front_print = front.rotate((0, 0, 0), (1, 0, 0), 180).translate((0, H, TOTAL_DEPTH))
    cq.exporters.export(wall_part, str(out / "t5_housing_base.step"))
    cq.exporters.export(front, str(out / "t5_housing_cover.step"))
    cq.exporters.export(wall_part, str(out / "t5_housing_base.stl"), tolerance=0.03, angularTolerance=0.15)
    cq.exporters.export(front_print, str(out / "t5_housing_cover.stl"), tolerance=0.03, angularTolerance=0.15)
    textured = cover(textured=True)
    textured_print = textured.rotate((0, 0, 0), (1, 0, 0), 180).translate((0, H, TOTAL_DEPTH))
    cq.exporters.export(textured, str(out / "t5_housing_cover_textured.step"))
    cq.exporters.export(textured_print, str(out / "t5_housing_cover_textured.stl"), tolerance=0.03, angularTolerance=0.15)
    cq.exporters.export(pin_test(), str(out / "t5_pin_test.stl"), tolerance=0.01, angularTolerance=0.1)
    print(f"Outside size: {OUT_X1 - OUT_X0:.1f} x {H:.1f} x {TOTAL_DEPTH:.1f} mm, "
          f"screen border {MARGIN:.1f} mm sides, {TOP_MARGIN:.1f} mm top")
