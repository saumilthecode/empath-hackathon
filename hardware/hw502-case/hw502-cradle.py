"""Support-free, open bench cradle for a HW-502 optical pulse board.

Dimensions are millimetres. The PCB is centered at X=0, Y=0. Its optics
face +Z, the light shield is at +Y, and the wires exit along -Y.
"""

from build123d import (
    Align, Box, BuildPart, BuildSketch, Color, Locations, Mode,
    Plane, Polygon, RectangleRounded, extrude,
)


# Revise these three values after measuring the actual module.
PCB_WIDTH = 15.5
PCB_LENGTH = 19.0
PCB_THICKNESS = 1.6
SIDE_CLEARANCE = 0.6
END_CLEARANCE = 0.65
SOLDER_CLEARANCE = 2.6

CASE_WIDTH = 32.0
FRONT_WALL = 2.2
SIDE_WALL = 2.2
CABLE_TAIL = 9.35
BASE_THICKNESS = 2.2
LOW_WALL_HEIGHT = 6.8
LIGHT_SHIELD_HEIGHT = 9.4
OUTER_CORNER_RADIUS = 2.0
WIRE_EXIT_WIDTH = 9.4
GUIDE_WIDTH = 2.0
GUIDE_LENGTH = 2.8
TIE_SLOT = (1.9, 3.7)
TIE_SLOT_SPACING = 9.6

POCKET_WIDTH = PCB_WIDTH + 2 * SIDE_CLEARANCE
POCKET_LENGTH = PCB_LENGTH + 2 * END_CLEARANCE
PCB_SEAT = BASE_THICKNESS + SOLDER_CLEARANCE
GUIDE_TOP = max(LOW_WALL_HEIGHT, PCB_SEAT + PCB_THICKNESS + 0.4)
CASE_FRONT = POCKET_LENGTH / 2 + FRONT_WALL
CASE_REAR = -POCKET_LENGTH / 2 - CABLE_TAIL
CASE_LENGTH = CASE_FRONT - CASE_REAR
CASE_CENTER_Y = (CASE_FRONT + CASE_REAR) / 2
TIE_SLOT_Y = -POCKET_LENGTH / 2 - CABLE_TAIL / 2
ADD_FROM_FLOOR = BASE_THICKNESS - 0.05
CUT_EXTRA = 0.10
BOTTOM_ALIGNED = (Align.CENTER, Align.CENTER, Align.MIN)


def gen_step():
    with BuildPart() as cradle:
        with BuildSketch(Plane.XY):
            with Locations((0, CASE_CENTER_Y)):
                RectangleRounded(CASE_WIDTH, CASE_LENGTH, OUTER_CORNER_RADIUS)
        extrude(amount=LIGHT_SHIELD_HEIGHT)

        # Continuous tray floor. The open interior leaves space for both optics.
        cavity_rear = CASE_REAR + SIDE_WALL
        cavity_front = POCKET_LENGTH / 2
        with Locations((0, (cavity_front + cavity_rear) / 2, BASE_THICKNESS)):
            Box(CASE_WIDTH - 2 * SIDE_WALL, cavity_front - cavity_rear,
                LIGHT_SHIELD_HEIGHT, align=BOTTOM_ALIGNED, mode=Mode.SUBTRACT)

        # Keep the high light shield at the front. A fingertip spans the optics
        # from either side, above the low walls and with no lid over the sensor.
        wall_cut_length = cavity_front - CASE_REAR + CUT_EXTRA
        with Locations((0, cavity_front - wall_cut_length / 2, LOW_WALL_HEIGHT)):
            Box(CASE_WIDTH + 1, wall_cut_length, LIGHT_SHIELD_HEIGHT,
                align=BOTTOM_ALIGNED, mode=Mode.SUBTRACT)

        # Four lower shelves support PCB corners, while adjacent upper guides
        # locate the edges. Use small removable adhesive dots after the dry fit.
        for side in (-1, 1):
            for end in (-1, 1):
                guide_y = end * (PCB_LENGTH / 2 - 2.20)
                with Locations((side * (POCKET_WIDTH / 2 - GUIDE_WIDTH / 2), guide_y, ADD_FROM_FLOOR)):
                    Box(GUIDE_WIDTH + CUT_EXTRA, GUIDE_LENGTH, PCB_SEAT - ADD_FROM_FLOOR,
                        align=BOTTOM_ALIGNED)
                with Locations((side * (POCKET_WIDTH / 2 + GUIDE_WIDTH / 2), guide_y, ADD_FROM_FLOOR)):
                    Box(GUIDE_WIDTH, GUIDE_LENGTH, GUIDE_TOP - ADD_FROM_FLOOR, align=BOTTOM_ALIGNED)
                with Locations((side * (POCKET_WIDTH / 2 - GUIDE_WIDTH / 2),
                                end * (POCKET_LENGTH / 2 + 0.45), ADD_FROM_FLOOR)):
                    Box(GUIDE_WIDTH, 0.90, GUIDE_TOP - ADD_FROM_FLOOR, align=BOTTOM_ALIGNED)

        # Rear cable opening is open to the top. A mini cable tie loops through
        # the paired slots to grip the insulated pigtail beyond the PCB edge.
        with Locations((0, CASE_REAR + SIDE_WALL / 2, BASE_THICKNESS)):
            Box(WIRE_EXIT_WIDTH, SIDE_WALL + 2 * CUT_EXTRA, LIGHT_SHIELD_HEIGHT,
                align=BOTTOM_ALIGNED, mode=Mode.SUBTRACT)
        with BuildSketch(Plane.XY.offset(-CUT_EXTRA)):
            with Locations((-TIE_SLOT_SPACING / 2, TIE_SLOT_Y), (TIE_SLOT_SPACING / 2, TIE_SLOT_Y)):
                RectangleRounded(*TIE_SLOT, 0.55)
        extrude(amount=BASE_THICKNESS + 2 * CUT_EXTRA, mode=Mode.SUBTRACT)

        # Ease the inner edge of the front lip where a fingertip can touch it.
        with BuildSketch(Plane.YZ.offset(-CASE_WIDTH / 2 - CUT_EXTRA)):
            Polygon((cavity_front - CUT_EXTRA, LIGHT_SHIELD_HEIGHT - 0.65),
                    (cavity_front + 0.65, LIGHT_SHIELD_HEIGHT + CUT_EXTRA),
                    (cavity_front - CUT_EXTRA, LIGHT_SHIELD_HEIGHT + CUT_EXTRA),
                    align=None)
        extrude(amount=CASE_WIDTH + 2 * CUT_EXTRA, mode=Mode.SUBTRACT)

    result = cradle.part
    result.label = "HW-502 fingertip cradle"
    result.color = Color(0.19, 0.26, 0.24)
    return result
