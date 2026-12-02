from math import acos, degrees, dist, hypot
import unittest

from shapely.affinity import rotate, translate
from shapely.geometry import Point, Polygon
from turret_offset_review import get_frame_holes, get_frame_opening, get_offset_layout
from working_oomp_populate import get_frame_options, get_part
from working_svg import get_disc_pattern


class CommonClampTests(unittest.TestCase):
    def test_one_printed_profile_and_cutout_fits_every_catalogue_disc(self):
        reference = None
        for option in get_frame_options():
            with self.subTest(option=option):
                geometry = get_part(**option)["oobb_details"]
                housing = geometry["housing"]
                guide = geometry["guide"]
                face = housing["face_axle_radius_mm"]
                layout = get_offset_layout(pattern=get_disc_pattern(**geometry), **geometry)
                station = layout["stations"][0]
                profile = {
                    "outline": [(round(x-face, 8), y) for x, y in station["outline"]],
                    "bolts": [(x-face, y) for x, y in station["bolt_positions"]],
                    "common_clamp": guide["common_clamp"],
                    "face_bolt": housing["face_bolt"],
                    "boss_start": layout["boss_start"]-face,
                    "pocket": (layout["axle_x"]-face, layout["pocket_end"]-face,
                               layout["axle_y"], layout["pocket_half_width"]),
                }
                if reference is None:
                    reference = profile
                self.assertEqual(reference, profile)
                self.assertAlmostEqual(hypot(layout["axle_x"], layout["axle_y"]+layout["station_y"]),
                                       housing["disc_radius_mm"] + guide["od_mm"]/2 + guide["bearing_running_clearance_mm"])
                self.assertGreater(layout["roller_gap"], 2.5)
                # Keep the disc bolt holes clear even when the larger hex head overhangs the rim.
                self.assertGreater(layout["running_clearance"], 0)
                bore_sweep = layout["outer_hole_radius"] + geometry["m6_hole_diameter_mm"]/2
                self.assertGreaterEqual(layout["retainer_tip"] - bore_sweep, 2)
                self.assertGreater(layout["pocket_margin"], 0)

    def test_fixed_axle_and_open_rounded_pocket(self):
        for option in get_frame_options():
            for clearance in (0.25, 0.5, 0.75):
                with self.subTest(option=option, clearance=clearance):
                    self.check_pocket(option, clearance)

    def check_pocket(self, option, clearance):
        geometry = get_part(bearing_running_clearance_mm=clearance, **option)["oobb_details"]
        guide = geometry["guide"]
        clamp = guide["common_clamp"]
        layout = get_offset_layout(pattern=get_disc_pattern(**geometry), **geometry)
        face = geometry["housing"]["face_axle_radius_mm"]
        x = layout["axle_x"]
        y = layout["axle_y"] + layout["station_y"]
        self.assertAlmostEqual(x-face, clamp["edge_x_mm"])
        self.assertAlmostEqual(hypot(x,y)-geometry["housing"]["disc_radius_mm"]-guide["od_mm"]/2,clearance)
        opening = get_frame_opening(layout=layout, **geometry)
        self.assertGreater(opening.boundary.distance(Point(x,y))-guide["od_mm"]/2, .74)
        # Probe both straight flanks from inside the disc opening to the rounded end.
        r = layout["pocket_half_width"]
        for sign in (-1,1):
            for offset in (1,2,3):
                self.assertTrue(opening.contains(Point(x-offset,y+sign*(r-.02))))
                self.assertFalse(opening.contains(Point(x-offset,y+sign*(r+.02))))
        footprint = translate(Polygon(layout["stations"][0]["outline"]), yoff=layout["station_y"])
        self.assertGreater(footprint.distance(Point(0,0)), geometry["housing"]["disc_radius_mm"])
        self.assertEqual((guide["width_mm"]+2*guide["washer_thickness_mm"]-geometry["depth"])/2, 1.5)
        bolt = geometry["housing"]["face_bolt"]
        nut_end = clamp["nut_pocket_start_mm"]+5
        self.assertGreaterEqual(bolt["length_mm"]-guide["width_mm"]/2, nut_end)
        self.assertGreater(clamp["outer_x_mm"],nut_end)

    def test_housing_corner_turns_and_frame_grid(self):
        for option in get_frame_options():
            with self.subTest(option=option):
                geometry = get_part(**option)["oobb_details"]
                layout = get_offset_layout(pattern=get_disc_pattern(**geometry), **geometry)
                outline = layout["stations"][0]["outline"]
                for i, point in enumerate(outline):
                    before = outline[i-1]
                    after = outline[(i+1)%len(outline)]
                    dot = sum((p-a)*(b-p) for a,p,b in zip(before,point,after))
                    cosine = dot/(dist(point,before)*dist(point,after))
                    self.assertLess(degrees(acos(max(-1,min(1,cosine)))), 6)
                holes = get_frame_holes(layout=layout, **geometry)
                self.assertTrue(holes)
                for angle in layout["angles"]:
                    footprint = rotate(translate(Polygon(outline),yoff=layout["station_y"]),angle,origin=(0,0))
                    for x,y,radius in holes:
                        self.assertGreaterEqual(footprint.distance(Point(x,y)), radius+1-1e-6)
