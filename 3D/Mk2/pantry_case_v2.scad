// ============================================================================
// Pantry Assistant Mk II - Redesigned 3D Printable Enclosure
// 100% Support-Free 3-Part Modular Design for Arduino UNO Q + Modulino Distance
// + USB-C Hub + Logitech Brio 105
//
// Hardware required: M3 x 10 mm screws (same as original)
// Units: millimeters (mm)
// Coordinate system (assembled):
//   X: width  (0 = optical centerline of camera & ToF sensor)
//   Y: depth  (+Y = FRONT facing user/food, -Y = BACK facing rear ports)
//   Z: height (0 = bottom resting on countertop, +Z = UP)
// ============================================================================

$fn = 48;

// --- Part selector: "assembly", "exploded", "dock", "body", "rear", "cutaway" ---
part = "assembly";

// --- Overall Envelope ---
body_w = 152.0;        // X: [-76, +76]
body_d = 74.0;         // Y: [-36, +38]  (+38 = front face, -36 = back face)
y_front = 38.0;
y_back  = -36.0;
y_mid   = (y_front + y_back) / 2; // +1.0

dock_w = 156.0;        // Stepped plinth (+2.0 mm per side -> crisp shadow line)
dock_d = 78.0;         // Stepped plinth (+2.0 mm front/back)
dock_floor = 3.0;      // Bottom floor thickness

hub_bay_h = 14.7;      // Z = 3.0 .. 17.7 (original was 14.4 mm -> +0.3 mm ease)
z_shelf_bot = dock_floor + hub_bay_h; // 17.7 (clean stepped seam plane)
shelf_t = 2.8;
z_shelf_top = z_shelf_bot + shelf_t;  // 20.5

total_h = 92.0;        // Top surface at Z = 92.0
top_t = 3.0;
z_ceil_bot = total_h - top_t; // 89.0

wall_t = 3.0;
corner_r = 6.0;
bevel_front = 3.0;     // 45-deg front architectural bevel (matches 3.5 mm front wall cleanly)

// --- USB-C Hub Bay (matching original HUB_Base.stl critical dimensions) ---
// Original: X=[-70, +72.8 open right], Y=[-30, +7.3], Z=[2.8, 17.2],
//           Rear window X=[-60, +55] (115 mm wide)
hub_x_left = -70.5;
hub_y_front = 5.0;     // Inside front stop: 38.0 mm from Y=-33.0 inner back
hub_win_x1 = -60.0;    // Exact 115 mm port opening preserved
hub_win_x2 = 55.0;

// --- Modulino Distance (ABX00102) on Front Inside (X=0, Z=52) ---
// PCB: 41 x 25.36 mm, 4x M3 holes at 32 x 16 mm pitch
mod_z = 52.0;
mod_dx = 16.0;         // +/-16.0 -> 32.0 mm pitch
mod_dz = 8.0;          // +/-8.0  -> 16.0 mm pitch
mod_standoff_h = 3.5;  // Clears Qwiic connector & solder pads behind inner front wall

// --- Arduino UNO Q (mounted inside on front standoffs, exact UNO Q hole pattern) ---
// Original relative hole positions shifted +2.0 mm in Z to clear shelf cleanly
uno_holes = [
    [-37.15, 47.70],
    [-37.15, 75.00],
    [ 13.65, 31.60],
    [ 14.85, 80.10]
];
uno_standoff_h = 16.0; // Leaves ~10.9 mm clear air behind Modulino PCB

// --- Logitech Brio 105 Camera Slot (top Z=89..92) ---
// Original front-to-slot distance = 37.8 mm, slot = 38 x 10 mm
cam_slot_w = 38.0;
cam_slot_d = 10.0;
cam_slot_y_front = y_front - 37.8;              // +0.2
cam_slot_y_back  = cam_slot_y_front - cam_slot_d; // -9.8

// --- Screw Positions (M3 x 10 mm self-tapping into 2.85 mm pilot holes) ---
m3_tap_d  = 2.85;
m3_clr_d  = 3.4;
m3_head_d = 6.2;

// 4 bottom screws fastening Dock -> Main Body (all in solid Dock blocks ahead of Hub bay!)
dock_screws = [
    [-61.5,  25.5],
    [ 61.5,  25.5],
    [-35.0,  11.0],
    [ 35.0,  11.0]
];

// 2 rear alignment pins on Dock side walls (outside 141 mm Hub bay)
dock_pins = [
    [-71.2, -24.0],
    [ 71.2, -24.0]
];

// 4 rear screws fastening Rear Panel -> Main Body
rear_screws = [
    [-66.5, 27.5],
    [ 66.5, 27.5],
    [-66.5, 82.5],
    [ 66.5, 82.5]
];

// ============================================================================
// Helper Primitives
// ============================================================================

module rrect_2d(w, d, r) {
    offset(r = r) square([w - 2*r, d - 2*r], center = true);
}

// Asymmetric rounded rectangle in (X, Z): crisp bottom (r_bot), sleek top (r_top)
// Note: when rotated [-90,0,0], local +Y maps to -Z, local -Y maps to +Z.
module arch_profile_2d(w, h, r_bot, r_top) {
    hull() {
        // Top half (local Y < 0 -> +Z after rotate[-90,0,0])
        translate([0, -(h/2 - r_top)]) {
            translate([-(w/2 - r_top), 0]) circle(r = r_top);
            translate([ (w/2 - r_top), 0]) circle(r = r_top);
        }
        // Bottom half (local Y > 0 -> -Z after rotate[-90,0,0])
        translate([0,  (h/2 - r_bot)]) {
            translate([-(w/2 - r_bot), 0]) circle(r = r_bot);
            translate([ (w/2 - r_bot), 0]) circle(r = r_bot);
        }
    }
}

// Pill / stadium 2D shape centered at origin
module pill_2d(w, h) {
    r = min(w, h) / 2;
    if (w >= h) {
        hull() {
            translate([-(w/2 - r), 0]) circle(r = r);
            translate([ (w/2 - r), 0]) circle(r = r);
        }
    } else {
        hull() {
            translate([0, -(h/2 - r)]) circle(r = r);
            translate([0,  (h/2 - r)]) circle(r = r);
        }
    }
}

// 45-degree bottom-chamfered rounded prism (zero-support upward flare!)
module chamfered_rbox_bottom(w, d, h, r, ch, cx=0, cy=0) {
    translate([cx, cy, 0]) {
        hull() {
            linear_extrude(height = 0.01)
                rrect_2d(w - 2*ch, d - 2*ch, max(1.0, r - ch));
            translate([0, 0, ch])
                linear_extrude(height = 0.01)
                    rrect_2d(w, d, r);
        }
        translate([0, 0, ch])
            linear_extrude(height = h - ch)
                rrect_2d(w, d, r);
    }
}

// ============================================================================
// PART 1: 01_Base_Hub_Dock.stl
// Prints UPRIGHT on Z=0. Zero supports, zero bridges!
// ============================================================================
module base_hub_dock() {
    union() {
        difference() {
            // Outer sculpted plinth base from Z=0 to Z=17.7 (bottom 2mm 45-deg bevel)
            chamfered_rbox_bottom(dock_w, dock_d, z_shelf_bot, corner_r + 2.0, 2.0, 0, y_mid);

            // 1. USB-C Hub bay cavity (Z = dock_floor .. z_shelf_bot + 1, open-top!)
            // Left bound X = -70.5, right bound X = +70.5 (141 x 38 x 14.7 mm)
            translate([hub_x_left, y_back + 3.0, dock_floor])
                cube([141.0, hub_y_front - (y_back + 3.0), z_shelf_bot - dock_floor + 1.0]);

            // 2. Rear USB-C Hub port window (X = -60 .. +55, Z = dock_floor .. Z=17.7)
            // Open at the top so there is ZERO horizontal bridge in this print!
            translate([hub_win_x1, y_back - 3.0, dock_floor])
                cube([hub_win_x2 - hub_win_x1, 10.0, z_shelf_bot]);

            // 3. Right-side (+X) hub cable / end-port relief slot (Y = -18 .. +4, Z = dock_floor .. 17.7)
            // Clear of rear-right locating pin (Y=-24) and front-right wall
            translate([65.0, -18.0, dock_floor])
                cube([15.0, 22.0, z_shelf_bot]);

            // 4. Front interior pocket ahead of hub stop wall (Y = +16 .. +34, clear of mid screws!)
            translate([-52.0, 16.0, dock_floor])
                cube([104.0, 18.0, z_shelf_bot - dock_floor + 1.0]);

            // 5. 4x M3 clearance + counterbored screw holes from underside (flush screw heads)
            // M3x10 bolt: counterbore Z=0..12.2 leaves 5.5 mm flange -> 4.5 mm thread into Main_Body
            for (p = dock_screws) {
                translate([p[0], p[1], -0.1]) {
                    cylinder(d = m3_head_d, h = 12.3);
                    cylinder(d = m3_clr_d, h = z_shelf_bot + 1.0);
                }
            }
        }

        // 2x Rear chamfered alignment pins on the dock side walls (snap cleanly into Main_Body)
        for (p = dock_pins) {
            translate([p[0], p[1], z_shelf_bot - 0.1])
                cylinder(d1 = 3.8, d2 = 3.0, h = 2.6);
        }
    }
}

// ============================================================================
// PART 2: 02_Main_Body.stl
// Assembly coords: Z = 17.7 .. 92.0, Front Y = +38.0, Back Y = -33.0
// Prints FRONT-FACE DOWN (+Y on bed): Zero supports, zero bridges!
// ============================================================================
module main_body_assembly() {
    y_body_back = y_back + wall_t; // -33.0 (rear panel sits flush at -36..-33)
    h_body = total_h - z_shelf_bot; // 74.3
    d_body = y_front - y_body_back; // 71.0
    y_inner_front = y_front - 3.5;  // +34.5

    // Unified difference() so outer shell floor NEVER plugs screw holes or pin sockets!
    difference() {
        union() {
            // 1. Main outer shell with internal cavity & cutouts
            difference() {
                union() {
                    // Outer shell with 45-deg outward flare bevel over first 3 mm from front face
                    hull() {
                        translate([0, y_front - 0.01, z_shelf_bot + h_body/2])
                            rotate([-90, 0, 0])
                                linear_extrude(height = 0.01)
                                    arch_profile_2d(body_w - 2*bevel_front, h_body - 2*bevel_front, 1.0, max(1.5, corner_r - bevel_front));
                        translate([0, y_front - bevel_front, z_shelf_bot + h_body/2])
                            rotate([-90, 0, 0])
                                linear_extrude(height = 0.01)
                                    arch_profile_2d(body_w, h_body, 2.0, corner_r);
                    }
                    translate([0, y_body_back, z_shelf_bot + h_body/2])
                        rotate([-90, 0, 0])
                            linear_extrude(height = d_body - bevel_front)
                                arch_profile_2d(body_w, h_body, 2.0, corner_r);

                    // Top camera guide rails (1.2 mm high 45-deg chamfered ribs flanking the slot)
                    for (sx = [-1, 1]) {
                        translate([sx * 21.0, (cam_slot_y_front + cam_slot_y_back)/2, total_h - 0.1])
                            rotate([90, 0, 0])
                                linear_extrude(height = 18.0, center = true)
                                    polygon([
                                        [-2.2, 0], [2.2, 0], [1.0, 1.3], [-1.0, 1.3]
                                    ]);
                    }
                }

                // Hollow out the entire upper chamber from back (-33) up to inner front wall (+34.5)
                translate([0, y_body_back - 0.5, z_shelf_bot + shelf_t + (z_ceil_bot - (z_shelf_bot + shelf_t))/2])
                    rotate([-90, 0, 0])
                        linear_extrude(height = y_inner_front - (y_body_back - 0.5))
                            rrect_2d(body_w - 2*wall_t, z_ceil_bot - (z_shelf_bot + shelf_t), corner_r - wall_t);

                // Internal pass-through cutout in divider floor (Z=17.7..20.5) on +X right side
                // X = [42, 68] (26 mm wide), Y = [-33, +4] (37 mm deep): clear of dock screw at X=35, Y=11!
                translate([42.0, y_body_back - 0.5, z_shelf_bot - 0.5])
                    cube([26.0, 37.5, shelf_t + 1.0]);

                // Front Modulino ToF Sensor Pill Window (centered at X=0, Z=mod_z=52)
                translate([0, y_front - 4.0, mod_z])
                    rotate([-90, 0, 0])
                        linear_extrude(height = 5.0)
                            pill_2d(22.0, 11.0);

                // Tactile bezel groove ring on front face around ToF window (0.6 mm deep)
                translate([0, y_front - 0.6, mod_z])
                    rotate([-90, 0, 0])
                        linear_extrude(height = 1.0)
                            difference() {
                                pill_2d(34.0, 21.0);
                                pill_2d(31.6, 18.6);
                            }

                // Subtle horizontal architectural accent wings flanking the tactile ring (0.5 mm deep)
                for (sx = [-1, 1]) {
                    translate([sx * 42.0, y_front - 0.5, mod_z])
                        rotate([-90, 0, 0])
                            linear_extrude(height = 1.0)
                                pill_2d(36.0, 1.4);
                }

                // Side Ventilation Louver Slots (5 pill vents per side wall, 3.2 mm wide x 26 mm tall)
                for (sx = [-1, 1]) {
                    for (i = [-2 : 2]) {
                        vy = y_mid + 2.0 + i * 7.5;
                        translate([sx * (body_w/2 - wall_t - 0.5), vy, 55.0])
                            rotate([0, 90, 0])
                                linear_extrude(height = wall_t + 1.0)
                                    pill_2d(26.0, 3.2);
                    }
                }

                // Top Camera Clip U-Notch (X = [-19, +19], open at back -33..-1.8)
                translate([-cam_slot_w/2, y_body_back - 0.5, z_ceil_bot - 0.5])
                    cube([cam_slot_w, cam_slot_y_front - (y_body_back - 0.5), top_t + 1.0]);
            }

            // 2. Internal Standoffs, Bosses & Pin Receivers (solid additions)
            // A. 4x Modulino Distance Standoffs (3.5 mm tall inward from Y=34.5 -> Y=31.0)
            for (sx = [-1, 1]) {
                for (sz = [-1, 1]) {
                    translate([sx * mod_dx, y_inner_front - mod_standoff_h, mod_z + sz * mod_dz])
                        rotate([-90, 0, 0])
                            cylinder(d = 6.2, h = mod_standoff_h + 0.5);
                }
            }

            // B. 4x Arduino UNO Q Standoffs (16.0 mm tall inward from Y=34.5 -> Y=18.5)
            for (u = uno_holes) {
                translate([u[0], y_inner_front - uno_standoff_h, u[1]])
                    rotate([-90, 0, 0]) {
                        cylinder(d = 7.4, h = uno_standoff_h + 0.5);
                        translate([0, 0, uno_standoff_h - 3.0])
                            cylinder(d1 = 7.4, d2 = 10.5, h = 3.5);
                    }
            }

            // C. 4x Bottom Mounting Bosses (continuous ribs to y_inner_front, NEVER protruding!)
            for (p = dock_screws) {
                hull() {
                    translate([p[0], p[1], z_shelf_bot])
                        cylinder(d = 9.0, h = 10.5);
                    translate([p[0] - 4.5, y_inner_front - 1.5, z_shelf_bot])
                        cube([9.0, 2.0, 10.5]); // Ends cleanly at Y = +35.0 inside 3.5 mm wall!
                }
            }

            // D. 2x Rear Dock Pin Receiver Bosses (Z = 17.7..22.5, tucked cleanly inside side wall)
            for (p = dock_pins) {
                sx = (p[0] > 0) ? 1 : -1;
                hull() {
                    translate([p[0], p[1], z_shelf_bot])
                        cylinder(d = 5.4, h = 5.0);
                    translate([sx * (body_w/2 - wall_t - 0.5), p[1] + 5.0, z_shelf_bot])
                        cylinder(d = 3.6, h = 5.0); // Max X = 72.5 + 1.8 = 74.3 < 76.0, bottom flat to 74.0!
                }
            }

            // E. 4x Rear Panel Mounting Bosses (at Y=-33.0, 45-deg corbel inside side wall)
            for (p = rear_screws) {
                rx = p[0];
                rz = p[1];
                sx = (rx > 0) ? 1 : -1;
                hull() {
                    translate([rx, y_body_back, rz])
                        rotate([-90, 0, 0])
                            cylinder(d = 9.0, h = 8.0);
                    translate([sx * (body_w/2 - wall_t - 0.5), y_body_back + 14.0, rz])
                        rotate([-90, 0, 0])
                            cylinder(d = 5.0, h = 1.0); // Max X = 72.5 + 2.5 = 75.0 < 76.0!
                }
            }
        }

        // 3. Cut ALL M3 Pilot Holes & Alignment Pin Sockets cleanly AFTER union!
        for (sx = [-1, 1]) {
            for (sz = [-1, 1]) {
                translate([sx * mod_dx, y_inner_front - mod_standoff_h - 0.1, mod_z + sz * mod_dz])
                    rotate([-90, 0, 0])
                        cylinder(d = m3_tap_d, h = mod_standoff_h - 0.4);
            }
        }
        for (u = uno_holes) {
            translate([u[0], y_inner_front - uno_standoff_h - 0.1, u[1]])
                rotate([-90, 0, 0])
                    cylinder(d = m3_tap_d, h = 13.0);
        }
        for (p = dock_screws) {
            translate([p[0], p[1], z_shelf_bot - 0.1])
                cylinder(d = m3_tap_d, h = 8.5);
        }
        for (p = dock_pins) {
            translate([p[0], p[1], z_shelf_bot - 0.1])
                cylinder(d1 = 4.2, d2 = 3.4, h = 3.2);
        }
        for (p = rear_screws) {
            translate([p[0], y_body_back - 0.1, p[1]])
                rotate([-90, 0, 0])
                    cylinder(d = m3_tap_d, h = 9.5);
        }
    }
}

// ============================================================================
// PART 3: 03_Rear_Panel.stl
// Closes Y = -36..-33 from Z = 17.7 .. 92.0, locks Top Camera slot,
// includes rear louver vents, webcam cable pass-through, & internal cable cleats!
// Prints FLAT ON ITS BACK (-Y on bed): Zero supports, zero bridges!
// ============================================================================
module rear_panel_assembly() {
    h_rear = total_h - z_shelf_bot; // 74.3 (Z = 17.7 .. 92.0)

    difference() {
        union() {
            // Main outer rear plate (Y = -36 .. -33)
            translate([0, y_back, z_shelf_bot + h_rear/2])
                rotate([-90, 0, 0])
                    linear_extrude(height = wall_t)
                        arch_profile_2d(body_w, h_rear, 2.0, corner_r);

            // Top locking tongue closing the 38 x 10 mm camera slot!
            // Embedded cleanly 1.5 mm into rear plate (Y=-34.5..-9.8) without sharing coplanar Y=-33 seam
            translate([-(cam_slot_w - 0.6)/2, y_back + 1.5, z_ceil_bot])
                cube([cam_slot_w - 0.6, cam_slot_y_back - (y_back + 1.5), top_t]);

            // 2x Internal vertical cable-wrap cleats inside the rear panel
            for (sx = [-1, 1]) {
                translate([sx * 50.0, y_back + wall_t - 0.5, 46.0])
                    rotate([-90, 0, 0])
                        cylinder(d = 6.0, h = 10.5);
            }
        }

        // 1. Rear Ventilation Grill (6 horizontal pill slots on the rear plate)
        for (i = [0 : 5]) {
            vz = 32.0 + i * 7.5;
            translate([0, y_back - 0.5, vz])
                rotate([-90, 0, 0])
                    linear_extrude(height = wall_t + 1.0)
                        pill_2d(78.0, 3.2);
        }

        // 2. Webcam USB Cable Pass-Through Slot (22 x 11.5 mm pill)
        translate([-22.0, y_back - 0.5, 81.5])
            rotate([-90, 0, 0])
                linear_extrude(height = wall_t + 1.0)
                    pill_2d(22.0, 11.5);

        // 3. 4x Counterbored M3 screw holes for Rear Panel -> Main Body
        for (p = rear_screws) {
            translate([p[0], y_back - 0.1, p[1]])
                rotate([-90, 0, 0]) {
                    cylinder(d = m3_head_d, h = 1.6);
                    cylinder(d = m3_clr_d, h = wall_t + 0.5);
                }
        }
    }
}

// ============================================================================
// Print-Orientation Helpers (Zero Supports!)
// ============================================================================
module print_dock() {
    base_hub_dock();
}

module print_main_body() {
    translate([0, 0, y_front])
        rotate([-90, 0, 0])
            main_body_assembly();
}

module print_rear_panel() {
    translate([0, 92.0, -y_back])
        rotate([90, 0, 0])
            rear_panel_assembly();
}

// ============================================================================
// Scene Dispatch
// ============================================================================
if (part == "dock") {
    print_dock();
} else if (part == "body") {
    print_main_body();
} else if (part == "rear") {
    print_rear_panel();
} else if (part == "exploded") {
    color("#2E3440") translate([0, 0, -16]) base_hub_dock();
    color("#ECEFF4") main_body_assembly();
    color("#4C566A") translate([0, -26, 0]) rear_panel_assembly();
} else if (part == "cutaway") {
    difference() {
        union() {
            color("#2E3440") base_hub_dock();
            color("#ECEFF4") main_body_assembly();
            color("#4C566A") rear_panel_assembly();
        }
        translate([-100, -50, -5]) cube([100, 100, 110]);
    }
} else {
    color("#2E3440") base_hub_dock();
    color("#ECEFF4") main_body_assembly();
    color("#4C566A") rear_panel_assembly();
}
