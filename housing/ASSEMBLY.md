# Assembly and disassembly

This design has not been test-built yet, so treat this as the intended order.

## Parts to print

| Part | File | Orientation |
|---|---|---|
| Base | `t5_housing_base.stl` | Rear face on the plate |
| Cover | `t5_housing_cover_textured.stl` | Face-down on the plate |
| Skin | `t5_housing_skin.stl` | Texture up, flat back on the plate |

For a smooth front without the skin, print `t5_housing_cover.stl` instead.

Print `t5_pin_test.stl` first. It carries five copies of the screen pin (1.9 mm long, 0.5 mm taper) with the rib diameter raised next to each: 4.05, 4.10, 4.15, 4.20 and 4.25 mm (`PIN_TEST_SIZES` in `housing.py`). Press one of the board's mounting holes onto each pin. Pick the one that holds the board firmly but still lifts off by hand, and set `SCREEN_PIN_TIGHTEN` so that `SCREEN_PIN_RIB_D` (3.95 + `SCREEN_PIN_TIGHTEN`) matches it. The base uses 4.15 until then. This sets only the four screen pins; the sensor and knob pins keep their own fit (`PIN_RIB_D`). The screen pin tips stand 0.7 mm proud of the board's front face, which leaves about 0.6 mm to the panel according to LilyGO's 3D model and the measured 4.45 mm stack. If the board doesn't sit flat on its posts, stop pressing: the pins are touching the panel.

## Other parts

- 2 x M3 x 8 mm screws
- 2 x screws and wall plugs that suit the wall
- 2-way lever connector, about 20 x 14 x 8.3 mm (check yours against the cradle)
- Plug-in connectors for the sensors and radar, so they can be unplugged
- 1 mm foam tape for the panel edge
- Foam strip to close the two wire slots
- Double-sided tape for the skin
- A knob cap for the 6 mm shaft (about 27 mm from the knob board to the top of the cap)
- Leftover wall paint, if you want the colour to match

## Before you start

- Stick the panel to the board with LilyGO's 3M tape on the board: test the screen, clean both surfaces, peel the liners, line the panel up before it touches, and press evenly with a flat hand. Keep the ribbon flat where it wraps round the USB-C end. This is permanent, and it covers the mounting holes.

- The two M3 screws cut their own thread in the bottom lugs of the base. Drive them in once before assembly to form the thread, and don't overtighten them later.
- Paint the skin and cover, and let them dry. Keep paint off the screen and away from the screen opening.
- Stick the skin into the cover's recess. Use double-sided tape and not glue, so it can be replaced.
- Check that the wall wires carry only low voltage before you touch them.

## Assembly

1. Make sure the wall wires are not live. Pull them through the large opening in the base.
2. Screw the base to the wall through the two slots, with the UP arrow at the top. Check that it is level.
3. Connect the wall wires to the lever connector. Mark + and - clearly. It lies loose behind the board, next to the large opening; the base has no cradle for it.
4. Fit the sensors in the labelled spots:
   - BME280: press its two holes onto the two pins, sensor facing the room, pin row away from the pins
   - SCD40: press its two tab holes onto the two pins, sensor facing the room, connector end towards the wire slot on the right
   - Radar: press it down between the two clips until they click over its short edges, antenna side facing the room. Remove its pin header first and solder the wires straight to the pads: the 11 mm pins don't fit behind it.
   - Knob board: press its two ear holes onto the two pins at the far right of the board area, ears pointing up and down, long side left to right, wire pads at the left end, shaft facing the room. Do this before the main board, because the left part of the knob board sits under the main board's edge. Keep the soldered wires at the pads low and flat: there is about 1 mm between the knob board and the parts on the back of the main board.
5. Lay the sensor wires in the open slots in the divider, then plug them into the board.
6. Press the board and panel onto the four pins, with the USB end on the right. The panel faces the room. Press on the board's edges, not on the glass.
7. Connect the 5V wires from the lever connector to the board. Leave some slack in every wire.
8. Close the two wire slots with the foam strip.
9. Stick 1 mm foam tape on the panel's outer edge, outside the visible screen area.
10. Hook the top of the cover over the base and swing the bottom in until both catches click. Guide the knob shaft through its hole.
11. Fit the two M3 screws from below.
12. Push the knob cap onto the shaft.
13. Power on and check that the screen, sensors, radar and knob all work.

## Disassembly

1. Switch off the 5V supply.
2. Pull the knob cap off its shaft, then remove the two M3 screws from below.
3. Pull the bottom of the cover away from the wall, then lift it off the top catches.
4. Unplug whichever part you need to reach. Each sensor lifts off its pins or out of its clips, and its wire comes out through the open wire slot.
5. To remove the board and panel, disconnect the 5V wires at the lever connector and lift them straight off the pins as one unit, holding the board's edges.
6. To remove the knob board, take out the main board first, then lift the knob board off its pins.
7. To remove the base, take out the board first. This gives access to the two wall screws.

## Things to know

- With the cover off, the crush-rib pins hold the board on their own. If it still feels loose, reprint the base with the next size up from the test strip.
- Three wide posts on the base stand 0.15 mm behind the cover's top border, so it does not flex when pressed. If the cover does not seat fully at the top, sand the post tops slightly.
- Press the cover on gently and evenly, because the panel is fragile. If you feel resistance before the catches click, stop and check the foam thickness.
- Updates normally run over Wi-Fi. USB and the RST button can only be reached with the cover off.
- Do not power the board from USB and the 5V wires at the same time unless you have confirmed that it is safe.
