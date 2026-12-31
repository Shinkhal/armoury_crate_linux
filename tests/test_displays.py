"""Regression cases for the display page. No display server required."""
import sys
import unittest

sys.path.insert(0, "src")
from hardware.displays import active_displays, display_name, rate_text, refresh_configuration


class DisplayTests(unittest.TestCase):
    def test_product_id_is_not_a_monitor_name(self):
        self.assertEqual(display_name("eDP-1", "0x1521", 1), "Built-in display")
        self.assertEqual(display_name("HDMI-1", "0x1521", 2), "Display 2")
        self.assertEqual(display_name("DP-1", "ProArt", 2), "ProArt")

    def test_rate_precision(self):
        self.assertEqual(rate_text(144.003), "144 Hz")
        self.assertEqual(rate_text(59.94), "59.94 Hz")
        self.assertEqual(rate_text(0), "Unavailable")

    def test_current_mode_is_distinct_from_preferred_and_logical_size(self):
        internal = ("eDP-1", "BOE", "0x1521", "0")
        mode = ("mode", 1920, 1080, 144.003, 1, [1, 1.25], {"is-current": True})
        preferred = ("preferred", 2560, 1440, 60, 1, [1], {"is-preferred": True})
        outputs = [(internal, [preferred, mode, mode, ("low", 1920, 1080, 48, 1, [1.25], {})], {"is-builtin": True, "display-name": "Laptop panel"})]
        layout = [(0, 0, 1.25, 0, True, [internal], {})]
        info, = active_displays((1, outputs, layout, {}))
        self.assertEqual((info["width"], info["height"]), (1920, 1080))
        self.assertEqual(info["name"], "Laptop panel")
        self.assertEqual(info["scale"], 1.25)
        self.assertEqual(info["rates"], [144.003, 48])
        self.assertTrue(info["primary"])

    def test_inactive_output_is_ignored(self):
        spec = ("DP-1", "Generic", "Office", "0")
        self.assertEqual(active_displays((0, [(spec, [], {})], [], {})), [])

    def test_refresh_change_preserves_the_other_display_and_current_scale(self):
        panel = ("eDP-1", "BOE", "Panel", "0")
        external = ("DP-1", "Vendor", "Monitor", "1")
        modes = [
            ("144", 1920, 1080, 144, 1, [1, 1.25], {"is-current": True}),
            ("120", 1920, 1080, 120, 1, [1], {}),
            ("60-vrr", 1920, 1080, 60, 1, [1, 1.25], {"refresh-rate-mode": "variable"}),
            ("60", 1920, 1080, 60, 1, [1, 1.25], {}),
        ]
        outputs = [(panel, modes, {"color-mode": 2}), (external, modes[:1], {"rgb-range": 2})]
        logical = [(0, 0, 1.25, 0, True, [panel], {}), (1536, 0, 1.0, 1, False, [external], {})]
        state = (7, outputs, logical, {"layout-mode": 1, "supports-changing-layout-mode": True})
        self.assertEqual(active_displays(state)[0]["modes"], ["144", "60"])
        config, options = refresh_configuration(state, "eDP-1", "60")
        self.assertEqual(config, [(0, 0, 1.25, 0, True, [("eDP-1", "60", {"color-mode": ("u", 2)})]),
                                  (1536, 0, 1.0, 1, False, [("DP-1", "144", {"rgb-range": ("u", 2)})])])
        self.assertEqual(options, {"layout-mode": ("u", 1)})
        with self.assertRaises(ValueError):
            refresh_configuration(state, "eDP-1", "120")

    def test_mirrored_display_cannot_change_rate_independently(self):
        panel = ("eDP-1", "BOE", "Panel", "0")
        external = ("DP-1", "Vendor", "Monitor", "1")
        modes = [("144", 1920, 1080, 144, 1, [1], {"is-current": True}),
                 ("60", 1920, 1080, 60, 1, [1], {})]
        state = (7, [(panel, modes, {}), (external, modes, {})],
                 [(0, 0, 1.0, 0, True, [panel, external], {})], {})
        self.assertEqual(active_displays(state)[0]["modes"], ["144"])
        with self.assertRaises(ValueError):
            refresh_configuration(state, "eDP-1", "60")
