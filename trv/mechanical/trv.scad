// =============================================================================
// DIY Matter TRV - printed parts (parametric)
// Units: mm.  z = 0 is the valve seat face (end of the M30x1.5 thread),
// +z points away from the radiator valve towards the display. +y is "up".
//
//   openscad -D 'part="chassis"' -o chassis.stl trv.scad
//   parts: chassis | adapter | nut | plunger | shell | bezel | assembly
//
// Every part is modelled in its installed position and moved to its print
// orientation by print_part() at the bottom.
// =============================================================================
part = "assembly";
$fn = 96;

// ---- envelope -----------------------------------------------------------------
od          = 62;      // outer diameter of the shell
wall        = 2.0;     // shell wall
fit         = 0.4;     // radial gap chassis <-> shell
r_shell_i   = od/2 - wall;
r_ch        = r_shell_i - fit;

z_body0     = 8;       // rear face of the chassis
z_front     = 76;      // front face of the chassis
z_pcb       = 80;      // component side of the PCB (faces the batteries)
pcb_t       = 1.6;
pcb_r       = 28;
pcb_mount_r = 24;      // M3 screws at 210 and 330 deg

// ---- display (MAX7219 8x8 module, e.g. FC-16 single module) -----------------------
disp_w      = 32.5;    // module is square; measure yours
disp_t      = 13.5;    // LED face to the tallest part on the back
disp_gap    = 2.0;     // foam / wiring space between PCB and module
z_disp0     = z_pcb + pcb_t + disp_gap;
z_face      = z_disp0 + disp_t;      // front of bezel = LED face
face_t      = 0.8;     // shell front (touch works through this)
window_t    = 0.6;     // thinner over the LEDs
z_end       = z_face + 0.1 + face_t;

// ---- valve interface: M30 x 1.5 (Heimeier and most others) -----------------------
thread_d     = 30;
thread_pitch = 1.5;
thread_clear = 0.25;   // radial print allowance of the nut thread
flange_r     = 14.0;
flange_t     = 3.0;
tube_r       = 12.8;
cavity_r     = 8.0;    // room for the valve gland
cavity_h     = 11.0;
nut_r        = 19.0;
nut_thread   = 9.0;    // thread engagement on the valve
lip_t        = 2.6;
lip_bore_r   = 13.1;

// ---- drive train -----------------------------------------------------------------------
bore_r       = 6.2;    // plunger guide
plunger_r    = 6.0;
plunger_len  = 14.5;
rib_w        = 1.6;    // anti-rotation ribs on the plunger
rib_r        = 7.1;
rib_len      = 6.0;
groove_w     = 2.1;
groove_r     = 7.4;
z_groove1    = 33.0;
socket_r     = 13.0;   // adapter socket in the chassis
z_socket1    = 16.2;
z_bulk0      = 37.8;   // thrust bulkhead (takes the valve force, not the gearbox)
bulk_t       = 3.0;
shaft_hole_d = 5.0;
motor_w      = 12.4;   // N20 gearbox/motor cross-section 12 x 10 plus clearance
motor_h      = 10.4;
z_enc        = 66;     // from here up the pocket is round for the encoder board
enc_d        = 17;
z_tip_closed = 10.5;   // plunger tip fully extended
z_tip_open   = 17.0;   // plunger tip fully retracted
m3_pilot     = 2.6;    // self-tapping into plastic
m3_clear     = 3.4;
adapter_screw_z = 12.0;
adapter_screw_a = [30, 150, 270];

// ---- batteries: 3 x AA around the motor ---------------------------------------------
bay_a        = [30, 150, 270];
bay_r        = 20.6;   // radius of the cell centres
bay_w        = 15.0;
bay_len      = 54.5;   // channel length; contact plates sit 1 mm behind each end
z_bay1       = 72.6;
z_bay0       = z_bay1 - bay_len;
contact_w    = 10.0;   // width of your stamped AA contact plates
contact_t    = 0.9;    // slot thickness
contact_lip  = 1.0;
contact_win  = 7.5;    // opening for spring / button

// ---- bayonet shell lock -------------------------------------------------------------
lug_a        = [90, 210, 330];
lug_w        = 6.0;
lug_key_w    = 8.0;    // the +Y lug is wider to give the shell one locked orientation
lug_z0       = 9.5;
lug_z1       = 12.0;
lug_h        = 1.0;    // lug height above the chassis surface
twist        = 25;     // degrees to lock

// ---- bezel ---------------------------------------------------------------------------
plate_t      = 2.0;
frame_wall   = 1.6;
frame_z0     = 88;
leg_d        = 7.5;
sht_w        = 14.0;   // SHT31 breakout pocket (board stands on its long edge)
sht_t        = 3.6;
sht_y        = -21.0;
sht_depth    = 11.0;

// ---- USB-C service port (HRO TYPE-C-31-M-12, right-angle, faces +X) ---------------
usb_board_y  = -4.0;    // KiCad board coordinates; board is flipped about X in assembly
usb_y        = -usb_board_y;
usb_face_x   = 28.0;    // receptacle mating plane, from connector placement on the PCB
usb_face_w   = 8.34;    // HRO mating face width
usb_body_w   = 8.94;    // HRO shell/body width along the tangent
usb_face_h   = 2.56;    // HRO mating face height
usb_body_d   = 7.35;    // HRO body depth from mating face, along X
usb_body_h   = 7.9;     // STEP envelope below the component-side PCB plane
usb_z        = z_pcb - usb_face_h/2;
usb_open_w   = 10.0;    // clears the 8.94 mm body width at the shell wall
usb_open_h   = 4.0;     // clears the 2.56 mm mating face vertically
usb_outer_x  = sqrt((od/2)*(od/2) - usb_y*usb_y);
usb_plug_nose_w = 8.3;
usb_plug_nose_h = 2.4;
usb_plug_mate_depth = 4.0;
usb_plug_body_w = 12.0;
usb_plug_body_h = 6.0;
usb_plug_len = 20.0;    // straight plug/strain-relief clearance outside the shell
usb_body_clear = 0.4;

function lug_width(i) = i == 0 ? lug_key_w : lug_w;
usb_body_x0 = usb_face_x - usb_body_d;
usb_body_z0 = z_pcb - usb_body_h;
usb_plug_outer_x = max(od/2, usb_outer_x) + 0.25;

eps = 0.01;

// =============================================================================
module rot(a) { rotate([0, 0, a]) children(); }

// sinusoidal M-thread approximation: an eccentric circle swept along a helix.
module thread_cutter(d_major, pitch, length, clear) {
    r_root  = d_major/2 + clear;
    r_crest = d_major/2 - 0.5413*pitch + clear;
    r0 = (r_root + r_crest)/2;
    e  = (r_root - r_crest)/2;
    linear_extrude(height = length, twist = -360*length/pitch,
                   slices = ceil(length/pitch*48), convexity = 10)
        translate([e, 0]) circle(r = r0);
}

module bay_cut() {            // one U-shaped battery channel, opening outwards (+x)
    translate([0, 0, z_bay0]) linear_extrude(bay_len) {
        translate([bay_r, 0]) circle(d = bay_w);
        translate([bay_r, -bay_w/2]) square([r_ch, bay_w]);
    }
    for (end = [0, 1]) {
        zs = end ? z_bay1 + contact_lip : z_bay0 - contact_lip - contact_t;
        zw = end ? z_bay1 - eps : z_bay0 - contact_lip - eps;
        // plate slot, slides in from outside
        translate([bay_r - contact_w/2 - 0.3, -contact_w/2 - 0.25, zs])
            cube([r_ch, contact_w + 0.5, contact_t]);
        // window for the spring / button
        translate([bay_r - contact_win/2, -contact_win/2, zw])
            cube([r_ch, contact_win, contact_lip + 2*eps]);
        // relief for the solder tab
        translate([r_ch - 2.4, -contact_w/2 - 0.25, end ? zs : zs - 2.5])
            cube([4, contact_w + 0.5, contact_t + 2.5]);
    }
    // finger scallop to pop the cell out
    translate([r_ch + 6.5, 0, (z_bay0 + z_bay1)/2]) rotate([90, 0, 0])
        cylinder(r = 11, h = bay_w + 2*eps, center = true);
}

module chassis() {
    difference() {
        union() {
            translate([0, 0, z_body0]) cylinder(r = r_ch, h = z_front - z_body0);
            // PCB screw posts and the rest under the antenna end
            for (a = [210, 330]) rot(a) translate([pcb_mount_r, 0, z_front - eps])
                cylinder(d = 8, h = z_pcb - z_front + eps);
            intersection() {
                translate([-4, 26.6, z_front - eps]) cube([8, 3, z_pcb - z_front + eps]);
                cylinder(r = r_ch, h = 200);
            }
            // Bayonet lugs: the wider +Y lug keys the shell to the USB port.
            for (i = [0 : len(lug_a) - 1]) {
                a = lug_a[i];
                w = lug_width(i);
                rot(a) translate([r_ch - 1, -w/2, lug_z0])
                    cube([1 + lug_h, w, lug_z1 - lug_z0]);
            }
        }
        // adapter socket, plunger guide, shaft hole, motor pocket
        translate([0, 0, z_body0 - eps]) cylinder(r = socket_r, h = z_socket1 - z_body0 + eps);
        translate([0, 0, z_socket1 - eps]) cylinder(r = bore_r, h = z_bulk0 - z_socket1 + eps);
        for (a = [0, 120, 240]) rot(a) translate([0, -groove_w/2, z_socket1 - eps])
            cube([groove_r, groove_w, z_groove1 - z_socket1]);
        translate([0, 0, z_bulk0 - eps]) cylinder(d = shaft_hole_d, h = bulk_t + 2*eps);
        translate([-motor_w/2, -motor_h/2, z_bulk0 + bulk_t]) cube([motor_w, motor_h, 100]);
        translate([0, 0, z_enc]) cylinder(d = enc_d, h = 100);
        // radial screws that hold the valve adapter
        for (a = adapter_screw_a) rot(a) translate([0, 0, adapter_screw_z]) rotate([0, 90, 0]) {
            cylinder(d = m3_clear, h = r_ch + 1);
            translate([0, 0, r_ch - 3.4]) cylinder(d = 6.4, h = 5);
        }
        // batteries
        for (a = bay_a) rot(a) bay_cut();
        // Relief for the USB-C receptacle body below the component-side PCB face.
        // The body occupies x=20.65..28, y=-0.47..8.47, z=72.1..80.
        translate([usb_body_x0 - usb_body_clear,
                   usb_y - usb_body_w/2 - usb_body_clear,
                   usb_body_z0 - usb_body_clear])
            cube([usb_body_d + 2*usb_body_clear,
                  usb_body_w + 2*usb_body_clear,
                  z_front - usb_body_z0 + usb_body_clear + eps]);
        // wiring: three axial channels and one ring channel on the outside
        for (a = [60, 180, 300]) rot(a) translate([r_ch - 2.2, -1.3, z_body0 + 4])
            cube([3, 2.6, z_front - z_body0]);
        translate([0, 0, 13.3]) difference() {
            cylinder(r = r_ch + 1, h = 2.2);
            translate([0, 0, -eps]) cylinder(r = r_ch - 2.0, h = 2.2 + 2*eps);
        }
        // PCB screw pilots
        for (a = [210, 330]) rot(a) translate([pcb_mount_r, 0, z_pcb - 13])
            cylinder(d = m3_pilot, h = 14);
    }
}

module adapter() {
    difference() {
        union() {
            cylinder(r = flange_r, h = flange_t);
            cylinder(r = tube_r, h = z_socket1 - 0.2);
        }
        translate([0, 0, -eps]) cylinder(r = cavity_r, h = cavity_h + eps);
        translate([0, 0, cavity_h - eps]) cylinder(r1 = cavity_r, r2 = bore_r, h = cavity_r - bore_r);
        cylinder(r = bore_r, h = 100);
        for (a = adapter_screw_a) rot(a) translate([0, 0, adapter_screw_z]) rotate([0, 90, 0])
            cylinder(d = m3_pilot, h = tube_r + 1);
    }
}

module nut() {
    z0 = -nut_thread;
    z1 = flange_t + lip_t;
    difference() {
        translate([0, 0, z0]) cylinder(r = nut_r, h = z1 - z0);
        translate([0, 0, z0 - eps]) thread_cutter(thread_d, thread_pitch, flange_t - z0 + eps, thread_clear);
        translate([0, 0, z0 - eps]) cylinder(r1 = thread_d/2 + 0.8, r2 = thread_d/2 - 0.6, h = 1.4);
        cylinder(r = lip_bore_r, h = z1 + 1);
        for (i = [0 : 17]) rot(i*20) translate([nut_r + 0.9, 0, z0 - eps])
            cylinder(r = 2, h = z1 - z0 + 2*eps, $fn = 24);
    }
}

// tip position: z_tip (between z_tip_closed and z_tip_open)
module plunger(z_tip = z_tip_open) {
    nut_z = 9.5;                 // M4 nut pocket, measured from the tip
    translate([0, 0, z_tip]) difference() {
        union() {
            cylinder(r = plunger_r, h = plunger_len);
            for (a = [0, 120, 240]) rot(a) translate([0, -rib_w/2, plunger_len - rib_len])
                cube([rib_r, rib_w, rib_len]);
        }
        translate([0, 0, 2.0]) cylinder(d = 4.6, h = plunger_len);      // lead screw clearance
        rot(60) translate([-4.3, -3.65, nut_z]) cube([20, 7.3, 3.5]);   // M4 nut slides in sideways
    }
}

module shell() {
    difference() {
        translate([0, 0, z_body0]) cylinder(r = od/2, h = z_end - z_body0);
        translate([0, 0, z_body0 - eps]) cylinder(r = r_shell_i, h = z_end - face_t - z_body0 + eps);
        // thinner window over the LED matrix
        translate([-(disp_w + 1)/2, -(disp_w + 1)/2, z_end - face_t - eps])
            cube([disp_w + 1, disp_w + 1, face_t - window_t + eps]);
        // bayonet: axial entry, then twist counter-clockwise (seen from the front)
        r_g = r_ch + lug_h + fit;
        for (i = [0 : len(lug_a) - 1]) {
            a = lug_a[i];
            w = lug_width(i);
            rot(a + twist) translate([0, -w/2 - 0.4, z_body0 - eps])
                cube([r_g, w + 0.8, lug_z1 + 0.4 - z_body0]);
            rot(a) translate([0, 0, lug_z0 - 0.3]) rotate_extrude(angle = twist)
                square([r_g, lug_z1 - lug_z0 + 0.7]);
            rot(a) translate([0, -w/2 - 0.4, lug_z0 - 0.3])
                cube([r_g, w + 0.8, lug_z1 - lug_z0 + 0.7]);
        }
        // vents for the SHT31 (bottom, front)
        for (a = [-24, -12, 0, 12, 24]) rot(270 + a) translate([r_shell_i - 1, -0.8, z_face - 12])
            cube([wall + 2, 1.6, 9]);
        // Service opening. The bayonet fixes this at +X when the shell is locked.
        // It clears the 8.94 x 2.56 mm HRO TYPE-C-31-M-12 receptacle shell
        // with 0.53 mm side and 0.72 mm vertical clearance per side.
        // Extend inward far enough to clear the curved wall at both aperture edges.
        translate([r_shell_i - 3, usb_y - usb_open_w/2, usb_z - usb_open_h/2])
            cube([wall + 6, usb_open_w, usb_open_h]);
        // engraved touch icons on the front: "-" left, "+" right, ring on top
        translate([0, 0, z_end - 0.2]) linear_extrude(1) {
            translate([-25.2, -0.6]) square([5, 1.2]);
            translate([20.2, -0.6]) square([5, 1.2]);
            translate([22.1, -2.5]) square([1.2, 5]);
            translate([0, 22.7]) difference() { circle(d = 5); circle(d = 2.8); }
        }
    }
    // detent bumps so the shell does not untwist by itself
    for (a = lug_a) rot(a + twist*0.55) translate([r_ch + lug_h + fit, 0, lug_z0 - 0.3])
        cylinder(r = 0.6, h = lug_z1 - lug_z0 + 0.7, $fn = 16);
}

module bezel() {
    z_plate = z_face - plate_t;
    z_leg0  = z_pcb + pcb_t;
    win     = disp_w + 0.5;
    difference() {
        union() {
            translate([0, 0, z_plate]) cylinder(r = r_ch, h = plate_t);
            // frame that centres the display module
            intersection() {
                translate([-(win/2 + frame_wall), -(win/2 + frame_wall), frame_z0])
                    cube([win + 2*frame_wall, win + 2*frame_wall, z_plate - frame_z0 + eps]);
                cylinder(r = r_ch, h = 200);
            }
            // legs: two screw legs and one rest over the antenna end
            for (a = [210, 330]) rot(a) translate([pcb_mount_r, 0, z_leg0])
                cylinder(d = leg_d, h = z_face - z_leg0);
            intersection() {
                translate([-4, 26.6, z_leg0]) cube([8, 3, z_plate - z_leg0 + eps]);
                cylinder(r = r_ch, h = 200);
            }
            // SHT31 holder
            translate([-sht_w/2 - 1.2, sht_y - sht_t/2 - 1.2, z_plate - sht_depth - 1.2])
                cube([sht_w + 2.4, sht_t + 2.4, sht_depth + 1.2 + eps]);
        }
        translate([-win/2, -win/2, frame_z0 - eps]) cube([win, win, 100]);
        for (a = [210, 330]) rot(a) translate([pcb_mount_r, 0, 0]) {
            cylinder(d = m3_clear, h = 200);
            translate([0, 0, z_face - 3.2]) cylinder(d = 6.2, h = 10);
        }
        // SHT31 pocket, open to the front, windowed towards the shell vents
        translate([-sht_w/2, sht_y - sht_t/2, z_plate - sht_depth]) cube([sht_w, sht_t, 100]);
        translate([-sht_w/2 + 2, sht_y - sht_t/2 - 2, z_plate - sht_depth + 2])
            cube([sht_w - 4, 3, sht_depth - 4]);
        // seats for the copper-tape electrodes (0.2 deep) and slots for the tails
        translate([0, 0, z_face - 0.2]) linear_extrude(1) intersection() {
            circle(r = r_ch - 1.2);
            union() {
                translate([-r_ch, -7]) square([r_ch - win/2 - 2.6, 20]);
                translate([win/2 + 2.6, -7]) square([r_ch, 20]);
                translate([-10, win/2 + 2.6]) square([20, r_ch]);
            }
        }
        for (s = [-1, 1]) translate([s*(win/2 + 3.6) - 0.6, 0, z_plate - eps]) cube([1.2, 6, plate_t + 1]);
        translate([-3, win/2 + 3.0, z_plate - eps]) cube([6, 1.2, plate_t + 1]);
    }
}

// ---- non-printed reference geometry (assembly view only) --------------------------------
module mock() {
    color("silver") for (a = bay_a) rot(a) translate([bay_r, 0, z_bay0 + 3.5]) cylinder(d = 14.5, h = 50.5);
    color("dimgray") translate([-6, -5, z_bulk0 + bulk_t]) cube([12, 10, 24]);
    color("goldenrod") translate([0, 0, 19.5]) cylinder(d = 4, h = z_bulk0 + bulk_t - 19.5);
    color("goldenrod") translate([0, 0, z_bulk0 - 5.8]) cylinder(d = 8, h = 5.8, $fn = 6);
    color("green") translate([0, 0, z_pcb]) difference() {
        cylinder(r = pcb_r, h = pcb_t);
        for (a = [210, 330]) rot(a) translate([pcb_mount_r, 0, -1]) cylinder(d = 3.2, h = 5);
    }
    color("darkgreen") translate([-9, 0, z_pcb - 3.1]) cube([18, 25.5, 3.1]);
    color("firebrick") translate([-disp_w/2, -disp_w/2, z_disp0]) cube([disp_w, disp_w, disp_t]);
    // Simplified HRO connector envelope below the PCB's battery-facing component side.
    color("dimgray")
        translate([usb_body_x0, usb_y - usb_body_w/2, usb_body_z0])
            cube([usb_body_d, usb_body_w, usb_body_h]);
    // The receptacle face is recessed ~2.74 mm behind the curved shell exterior.
    color("silver")
        translate([usb_face_x - 0.2, usb_y - usb_face_w/2, usb_z - usb_face_h/2])
            cube([0.2, usb_face_w, usb_face_h]);
    // Non-printed male metal nose reaches the recessed face through the shell wall.
    color("silver")
        translate([usb_face_x - usb_plug_mate_depth,
                   usb_y - usb_plug_nose_w/2, usb_z - usb_plug_nose_h/2])
            cube([usb_plug_outer_x - usb_face_x + usb_plug_mate_depth,
                  usb_plug_nose_w, usb_plug_nose_h]);
    // Non-printed housing/strain-relief clearance: 20 mm straight outside the shell.
    color([0.1, 0.1, 0.1, 0.55])
        translate([usb_plug_outer_x, usb_y - usb_plug_body_w/2,
                   usb_z - usb_plug_body_h/2])
            cube([usb_plug_len, usb_plug_body_w, usb_plug_body_h]);
}

module cutaway(on) {
    difference() {
        children();
        if (on) translate([-100, -100, -50]) cube([200, 100, 200]);   // remove y < 0
    }
}

module assembly(cut = true) {
    color("whitesmoke") cutaway(cut) chassis();
    color("orange") cutaway(cut) adapter();
    color("steelblue") cutaway(cut) nut();
    color("tomato") cutaway(cut) plunger(z_tip_open);
    color("khaki") cutaway(cut) bezel();
    color("lightslategray") cutaway(cut) shell();
    cutaway(cut) mock();
}

// ---- print orientation ---------------------------------------------------------------
module print_part() {
    if (part == "chassis") translate([0, 0, -z_body0]) chassis();                   // rear face down, no supports
    else if (part == "adapter") adapter();                                           // flange down
    else if (part == "nut") translate([0, 0, flange_t + lip_t]) rotate([180, 0, 0]) nut();   // lip down
    else if (part == "plunger") translate([0, 0, -z_tip_open]) plunger();            // tip down
    else if (part == "shell") translate([0, 0, z_end]) rotate([180, 0, 0]) shell();  // front face down
    else if (part == "bezel") translate([0, 0, z_face]) rotate([180, 0, 0]) bezel(); // front face down
    else if (part == "assembly_full") assembly(false);
    else assembly(true);
}
print_part();
