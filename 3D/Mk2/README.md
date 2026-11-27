# Pantry Assistant Mk II — 3D Printable Enclosure

Redesigned 3-part modular chassis for **Arduino UNO Q**, **Arduino Modulino Distance (ABX00102)**, **USB-C Hub**, and **Logitech Brio 105** — engineered for **100% support-free printing** and clean internal cable routing.

## Files

| File | Description | Print Orientation | Supports |
| :--- | :--- | :--- | :--- |
| `01_Base_Hub_Dock.stl` | Stepped lower plinth & USB-C Hub bay (`141 × 38 × 14.7 mm`, `115 mm` rear port window) | Upright (bottom flat on bed) | **None** |
| `02_Main_Body.stl` | Chamfered main shell, flush Modulino ToF window + tactile ring, Arduino UNO Q standoffs, side vents, camera clip slot | **Front-face down** on bed | **None** |
| `03_Rear_Panel.stl` | Louvered rear cover, top camera-slot locking tongue, webcam USB pass-through, internal cable cleats | **Back-face down** on bed | **None** |
| `pantry_case_v2.scad` | Parametric OpenSCAD source file | — | — |

## Print Settings (PLA / PETG)

* **Layer Height:** `0.20 mm` (or `0.16 mm` for crisp front bevels)
* **Walls:** 3–4 perimeters
* **Infill:** 15%–20% (Gyroid)
* **Supports:** **Disabled (0% needed)**

## Hardware Required

* **M3 × 10 mm screws** (self-tapping into the `Ø2.85 mm` pilot holes, same hardware as the original case):
  * 4× for `01_Base_Hub_Dock` → `02_Main_Body`
  * 4× for `03_Rear_Panel` → `02_Main_Body`
  * 4× for Arduino UNO Q (or M3 × 6–8 mm)
  * 2–4× for Modulino Distance (or M3 × 6 mm)

## Assembly Order

1. Mount the **Modulino Distance** inside `02_Main_Body` facing forward behind the pill window (`32 × 16 mm` hole pitch), and plug in the **10 cm Qwiic cable**.
2. Mount the **Arduino UNO Q** onto the 4 internal `16 mm` standoffs (USB-C port facing the `+X` right pass-through side) and connect the Qwiic cable.
3. Place the **USB-C Hub** into `01_Base_Hub_Dock` (ports facing rear `115 mm` window) and feed its USB-C host pigtail up through the floor pass-through cutout into the Arduino UNO Q.
4. Seat `02_Main_Body` onto `01_Base_Hub_Dock` (guided by the 2 rear alignment pins) and secure with 4× M3×10 screws from underneath.
5. Pass the **Logitech Brio 105** USB-A cable through the upper rear pill slot in `03_Rear_Panel`, coil excess slack around the internal cleats, route down through the floor pass-through to the USB-C Hub, clip the webcam into the top `38 × 10 mm` slot, and bolt `03_Rear_Panel` closed with 4× M3×10 screws.

---

*This 3D case design was created with the assistance of AI.*
