# HW-502 fingertip cradle

The one-piece cradle holds the optical pulse board on a table with both optical parts exposed. The raised front lip shades the optics. The rear opening and two slots provide a cable route and strain relief.

| File | Use |
| --- | --- |
| [P1S Bambu Studio project](hw502-cradle-p1s.3mf) | One centered part, saved with its sliced plate and presets. |
| [STEP model](hw502-cradle.step) | Primary model for inspection or CAD exchange. |
| [STL mesh](hw502-cradle.stl) | Millimetre-scale mesh for a different printer or slicer. |
| [Parametric source](hw502-cradle.py) | Edit the three `PCB_*` dimensions after measuring the board. |
| [Cradle view](hw502-cradle-iso.png) | Isometric view rendered from the STEP. |

## Print

Open the 3MF as a Bambu Studio project. The saved presets are P1S 0.4 mm, Textured PEI Plate, and Bambu PLA Basic. Select the filament profile matching the actual spool and re-slice if the printer, nozzle, plate or material differs. Use opaque PLA. With the flat bottom on the plate and the pocket facing up, the profile uses 0.20 mm layers, three walls and 11 bottom layers for a solid 2.2 mm floor. Supports are off.

The STEP contains one valid solid. The STL is watertight and measures 32 × 31.85 × 9.4 mm. Bambu Studio 02.09.02.62 sliced and reopened the saved project with one centered object, 47 layers and no support or bridge toolpaths. The first layer has bottom and perimeter paths. The slicer estimates 8 minutes 32 seconds and 4.57 g of PLA. A physical print and sensor fit check are pending.

## Dry fit

1. Measure the PCB width, length and thickness. The model assumes 15.5 × 19.0 × 1.6 mm from the photo. The pocket is 16.7 × 20.3 mm, the solder clearance under the board is 2.6 mm, and the rear wire opening is 9.4 mm.
2. Place the loose board in the pocket with optics up and the connector toward the rear. Check that it rests on the four shelves, the optics are accessible, the solder joints clear the floor, and the connector clears the rear edge. If it binds or rocks, measure where it touches and adjust the source dimensions before reprinting.
3. After it fits, add small removable adhesive dots to hold the PCB. Pass the insulated pigtail through the rear opening and loop a mini cable tie through the two base slots. With the wire restrained, confirm that placing and removing a fingertip does not move the sensor.

A breadboard or nonconductive backing can hold the module for the live demo while the cradle is being fitted. [Hardware checklist and setup](../../hackathon/HARDWARE.md)
