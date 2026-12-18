"""Battery page UI and interactions."""
import math
import os
import subprocess

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk

from config import *
from components.widgets import *
from hardware.asus import *
from hardware.system import *


class BatteryPage:
    def build_battery(self):
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        outer.add_css_class("main-content")
        outer.add_css_class("battery-page")
        scroll = Gtk.ScrolledWindow(vexpand=True, hscrollbar_policy=Gtk.PolicyType.AUTOMATIC)
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        page.add_css_class("battery-layout")
        page.set_vexpand(True)
        page.add_css_class("section-body")
        page.append(section_header("battery-good-symbolic", "Battery Care",
                                   "Choose a charge limit. Changes apply immediately."))

        self.selected_limit = nearest_charge_limit(None)
        preview = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        preview.add_css_class("battery-preview-panel")
        preview.set_size_request(330, -1)
        preview.set_hexpand(True)
        preview_header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        preview_header.append(label("CHARGE LIMIT", "battery-preview-heading"))
        preview_header.get_first_child().set_wrap(False)
        preview_header.append(Gtk.Box(hexpand=True))
        preview_header.append(label("ASUS FIRMWARE", "battery-preview-badge"))
        preview_header.get_last_child().set_wrap(False)
        preview.append(preview_header)

        battery_art = Gtk.Overlay()
        self.battery_visual = Gtk.DrawingArea()
        self.battery_visual.set_content_width(300)
        self.battery_visual.set_content_height(410)
        self.battery_visual.set_hexpand(True)
        self.battery_visual.add_css_class("battery-visual")
        self.battery_visual.set_draw_func(self.draw_battery_visual)
        self._fill_level = float(self.selected_limit)
        self._fill_tick = None
        self.battery_visual.connect("map", self._start_fill)
        self.battery_visual.connect("unmap", self._stop_fill)
        battery_art.set_child(self.battery_visual)
        self.battery_visual_value = label(f"{self.selected_limit}%", "battery-visual-value")
        self.battery_visual_value.set_halign(Gtk.Align.CENTER)
        self.battery_visual_value.set_valign(Gtk.Align.CENTER)
        battery_art.add_overlay(self.battery_visual_value)
        preview.append(battery_art)
        self.battery_visual_label = label("", "battery-visual-label")
        self.battery_visual_label.set_halign(Gtk.Align.CENTER)
        preview.append(self.battery_visual_label)
        self.battery_visual_hint = label("Selected charge limit", "battery-visual-hint")
        self.battery_visual_hint.set_halign(Gtk.Align.CENTER)
        preview.append(self.battery_visual_hint)

        right = panel()
        right.set_hexpand(True)
        right.append(Gtk.Box(vexpand=True))
        right.append(label("Charging mode", "control-title"))
        right.append(label("Select a limit to apply it immediately.", "section-copy"))
        self.battery_mode_buttons = {}
        self.battery_mode_indicators = {}
        for limit, title, description, caption, _icon in reversed(BATTERY_MODES):
            button = Gtk.Button()
            button.add_css_class("limit-choice")
            button.add_css_class(f"battery-limit-{limit}")
            button.set_tooltip_text(f"{title} · {description}")
            body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, valign=Gtk.Align.CENTER)
            indicator = label("○", "battery-mode-radio")
            for part in (indicator, label(f"{limit}%", "limit-number"),
                         label({60: "Desk", 80: "Daily", 100: "Travel"}[limit], "control-title")):
                part.set_xalign(.5)
                body.append(part)
            button.set_child(body)
            button.connect("clicked", self.on_battery_mode_selected, limit)
            self.battery_mode_buttons[limit] = button
            self.battery_mode_indicators[limit] = indicator
        right.append(centered_tiles(self.battery_mode_buttons.values(), 132, 10))
        self.mode_explanation = label("", "section-copy")
        self.mode_explanation.set_max_width_chars(48)
        right.append(self.mode_explanation)
        right.append(Gtk.Separator())
        right.append(action("Charge to 100% once", self.on_oneshot))
        self.limit_feedback = label("", "battery-feedback")
        self.limit_feedback.set_wrap(True)
        right.append(self.limit_feedback)

        self.limit_feedback.set_max_width_chars(48)
        right.append(Gtk.Box(vexpand=True))
        columns = adaptive_pair(scroll, preview, right, 940)
        columns.set_vexpand(False)
        page.append(workspace(columns, 1240))

        live_footer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        live_footer.add_css_class("battery-live-footer")
        live_header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        live_header.add_css_class("battery-live-header")
        live_header.append(label("LIVE BATTERY STATUS", "battery-section-title"))
        live_header.append(Gtk.Box(hexpand=True))
        live_header.append(label("● LIVE", "battery-live-indicator"))
        live_header.get_first_child().set_wrap(False)
        live_footer.append(live_header)
        live_grid = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        live_grid.set_homogeneous(True)
        live_grid.add_css_class("battery-live-grid")
        self.battery_status_value = self.add_battery_live_item(live_grid, "SAVED CHARGE LIMIT", "—")
        self.battery_level_value = self.add_battery_live_item(live_grid, "BATTERY LEVEL", "—")
        self.battery_power_value = self.add_battery_live_item(live_grid, "POWER SOURCE", "Checking…")
        self.battery_charge_value = self.add_battery_live_item(live_grid, "CHARGE STATE", "Checking…")
        self.battery_control_value = self.add_battery_live_item(live_grid, "CONTROL", "Firmware controlled")
        live_footer.append(live_grid)
        page.append(workspace(live_footer, 1240))

        scroll.set_child(page)
        outer.append(scroll)
        self.set_battery_mode(self.selected_limit)
        return outer

    def add_battery_live_item(self, parent, key, value):
        item = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        item.add_css_class("battery-live-item")
        item.set_hexpand(True)
        item.append(label(key, "battery-live-key"))
        value_label = label(value, "battery-live-value")
        value_label.set_wrap(True)
        value_label.set_xalign(0)
        item.append(value_label)
        parent.append(item)
        return value_label

    def on_apply_limit(self, _button):
        value = self.selected_limit
        self.jobs.submit("battery limit", lambda: self._write_limit(value),
                         lambda result: self._finish_limit(value, result))

    @staticmethod
    def _write_limit(value):
        result = command(["asusctl", "battery", "limit", str(value)])
        if result.returncode != 0 and not set_prop("ChargeControlEndThreshold", GLib.Variant("y", value)):
            return read_limit(), (result.stderr or result.stdout).strip() or "asusd unavailable"
        return read_limit(), None

    def _finish_limit(self, value, result):
        confirmed, error = result
        self._show_limit(confirmed)
        if error:
            self.limit_feedback.set_text(f"Apply failed: {error}")
            self.toast("Could not apply battery limit")
            return
        if confirmed == value:
            self.limit_feedback.set_text(f"Applied and verified: stop charging at {value}%.")
            self.toast(f"Battery limit applied · {value}% verified")
        else:
            self.limit_feedback.set_text(f"Requested {value}%; system reports {confirmed if confirmed is not None else 'no value'}. Please refresh or inspect asusd.")
            self.toast("Battery limit did not verify — see status below")

    def _stop_fill(self, area):
        if self._fill_tick is not None:
            area.remove_tick_callback(self._fill_tick)
            self._fill_tick = None

    def _start_fill(self, area, opening=True):
        self._stop_fill(area)
        target = self.selected_limit
        start = 0.0 if opening else self._fill_level
        if not area.get_mapped() or not area.get_settings().get_property("gtk-enable-animations"):
            self._fill_level = target
            area.queue_draw()
            return
        self._fill_level = start
        began = GLib.get_monotonic_time()
        duration = 650_000 if opening else 380_000

        def frame(widget, clock):
            t = min(1.0, max(0.0, (clock.get_frame_time() - began) / duration))
            self._fill_level = start + (target - start) * (1 - (1 - t) ** 3)
            widget.queue_draw()
            if t >= 1:
                self._fill_tick = None
                return False
            return True

        self._fill_tick = area.add_tick_callback(frame)

    def draw_battery_visual(self, _area, cr, width, height):
        accent = {
            100: (1.0, .72, .20),
            80: (.15, .78, .95),
            60: (.34, .91, .42),
        }.get(self.selected_limit, (.15, .78, .95))

        def rounded_rect(x, y, w, h, radius):
            cr.new_sub_path()
            cr.arc(x + w - radius, y + radius, radius, -math.pi / 2, 0)
            cr.arc(x + w - radius, y + h - radius, radius, 0, math.pi / 2)
            cr.arc(x + radius, y + h - radius, radius, math.pi / 2, math.pi)
            cr.arc(x + radius, y + radius, radius, math.pi, 3 * math.pi / 2)
            cr.close_path()

        center_x = width / 2
        body_w = min(205, width * .48)
        body_h = min(340, height * .78)
        depth = min(21, width * .05)
        left = center_x - (body_w + depth) / 2
        top = (height - body_h) / 2 + 5
        for expand, alpha in ((16, .018), (10, .035), (4, .07)):
            cr.set_source_rgba(*accent, alpha)
            rounded_rect(left - expand, top - expand, body_w + expand * 2, body_h + expand * 2, 18 + expand)
            cr.fill()

        cr.new_path()
        cr.move_to(left + body_w - 2, top + 10)
        cr.line_to(left + body_w + depth, top + 17)
        cr.line_to(left + body_w + depth, top + body_h - 12)
        cr.line_to(left + body_w - 2, top + body_h)
        cr.close_path()
        cr.set_source_rgba(accent[0] * .2, accent[1] * .3, accent[2] * .34, .92)
        cr.fill()

        cr.set_source_rgba(.10, .16, .18, 1)
        rounded_rect(left, top, body_w, body_h, 17)
        cr.fill()
        inner_x = left + 11
        inner_y = top + 12
        inner_w = body_w - 22
        inner_h = body_h - 24
        fill_h = inner_h * getattr(self, "_fill_level", self.selected_limit) / 100
        fill_y = inner_y + inner_h - fill_h
        cr.set_source_rgba(accent[0], accent[1], accent[2], .16)
        rounded_rect(inner_x, inner_y, inner_w, inner_h, 9)
        cr.fill()
        if fill_h > 2:
            radius = min(8, (fill_h - 2) / 2)
            cr.set_source_rgba(*accent, .46)
            rounded_rect(inner_x + 2, fill_y, inner_w - 4, fill_h - 2, radius)
            cr.fill()
        if fill_h > 24:
            cr.set_source_rgba(1, 1, 1, .09)
            rounded_rect(inner_x + 7, fill_y + 5, 5, fill_h - 16, 3)
            cr.fill()
        for segment in range(1, 5):
            y = inner_y + inner_h * segment / 5
            cr.set_source_rgba(.03, .08, .09, .25)
            cr.set_line_width(1)
            cr.move_to(inner_x + 4, y)
            cr.line_to(inner_x + inner_w - 4, y)
            cr.stroke()

        cr.set_source_rgba(*accent, .95)
        cr.set_line_width(2.2)
        rounded_rect(left, top, body_w, body_h, 17)
        cr.stroke()
        cr.set_source_rgba(accent[0] * .58, accent[1] * .66, accent[2] * .7, .96)
        rounded_rect(center_x - 17, top - 10, 34, 12, 5)
        cr.fill()

    def set_battery_mode(self, value):
        value = nearest_charge_limit(value)
        changed = getattr(self, "selected_limit", None) != value
        self.selected_limit = value
        if hasattr(self, "battery_visual_value"):
            self.battery_visual_value.set_text(f"{value}%")
            mode_title = next(title for limit, title, *_rest in BATTERY_MODES if limit == value)
            self.battery_visual_label.set_text(mode_title)
            self.mode_explanation.set_text(next(description for limit, _, description, *_ in BATTERY_MODES
                                                if limit == value))
            if changed:
                self._start_fill(self.battery_visual, opening=False)
            self.battery_visual.queue_draw()
        for limit, button in getattr(self, "battery_mode_buttons", {}).items():
            selected = limit == value
            if selected:
                button.add_css_class("active")
            else:
                button.remove_css_class("active")
            indicator = getattr(self, "battery_mode_indicators", {}).get(limit)
            if indicator is not None:
                indicator.set_text("✓" if selected else "○")

    def on_battery_mode_selected(self, _button, value):
        self.set_battery_mode(value)
        mode = next(title for limit, title, *_rest in BATTERY_MODES if limit == value)
        self.limit_feedback.set_text(f"Applying {mode}…")
        self.on_apply_limit(None)

    def on_limit_changed(self, _scale):
        return

    def on_oneshot(self, _button):
        self.jobs.submit("one-time charge", lambda: command(["asusctl", "battery", "oneshot"]),
                         self._finish_oneshot, periodic=True)

    def _finish_oneshot(self, result):
        if result.returncode == 0:
            self.toast("One-time full charge requested")
        else:
            self.toast("Could not request full charge: " + ((result.stderr or result.stdout).strip() or "asusctl unavailable"))
