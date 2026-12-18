"""Device-level System Configuration page modeled on Armoury Crate."""

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Gio, GObject, Gtk

from components.widgets import hardware_art, label, section_header


class SystemConfigurationPage:
    _CARDS = (
        ("Win Key", "input-keyboard-symbolic", "Windows key behavior", False),
        ("ROG Key", "starred-symbolic", "Dedicated hardware key", False),
        ("Normal Function key", "input-keyboard-symbolic", "F1–F12 keys use their normal function", False),
        ("Touch Pad", "input-touchpad-symbolic", "Enable or disable the touchpad", True),
        ("Boot Up Sound", "audio-speakers-symbolic", "Startup sound", False),
        ("Modern Standby Assistant", "weather-clear-night-symbolic", "Suspend and battery behavior", False),
        ("Panel Power Saver", "video-display-symbolic", "Lower display refresh rate on battery", False),
        ("Power mode synchronization", "power-profile-balanced-symbolic", "Sync desktop power mode with ASUS profile", False),
    )

    def _tab(self, title, destination, selected=False):
        button = Gtk.Button(label=title)
        button.add_css_class("system-config-tab")
        if selected:
            button.add_css_class("selected")
        button.connect("clicked", self._on_tab_clicked, destination)
        return button

    def _on_tab_clicked(self, _button, destination):
        self.system_config_stack.set_visible_child_name(destination)
        if destination == "gpu":
            self.refresh_gpu_state()
        elif destination == "lighting" and not self.jobs.busy("brightness"):
            self.refresh_lighting_state()
        for name, button in self.system_config_tabs.items():
            button.remove_css_class("selected")
            if name == destination:
                button.add_css_class("selected")

    def _config_card(self, title, icon_name, description, supported):
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        card.add_css_class("config-tile")
        card.set_tooltip_text(description)
        card.append(Gtk.Box(vexpand=True))
        icon = Gtk.Image.new_from_icon_name(icon_name)
        icon.set_pixel_size(46 if supported else 32)
        card.append(icon)
        name = label(title, "control-title")
        name.set_xalign(.5)
        name.set_justify(Gtk.Justification.CENTER)
        name.set_max_width_chars(21)
        card.append(name)
        if supported:
            card.remove_css_class("config-tile")
            card.set_tooltip_text(None)
            button = self.touchpad_button(card, "hardware-tile")
            card.append(Gtk.Box(vexpand=True))
            return button
        card.add_css_class("not-supported")
        reason = label("Unavailable", "disabled-label")
        reason.set_xalign(.5)
        card.append(reason)
        card.set_tooltip_text(description + " · No supported control in this Linux build.")
        card.append(Gtk.Box(vexpand=True))
        return card

    def _layout_controls(self, adjustment, *_):
        width = adjustment.get_page_size()
        columns = 6 if width >= 1400 else 4 if width >= 920 else 3 if width >= 700 else 2
        side = max(176, min(226, int((width - 64 - 16 * (columns - 1)) / columns)))
        if (columns, side) == getattr(self, "_tile_layout", None):
            return
        self._tile_layout = columns, side
        manager = self.controls_grid.get_layout_manager()
        for i, tile in enumerate(self.control_tiles):
            cell = manager.get_layout_child(tile)
            cell.set_property("column", i % columns)
            cell.set_property("row", i // columns)
            tile.set_size_request(side, side)

    def touchpad_button(self, body, style):
        if not hasattr(self, "_touchpad_buttons"):
            self._touchpad_buttons = []
            source = Gio.SettingsSchemaSource.get_default()
            schema = source.lookup("org.gnome.desktop.peripherals.touchpad", True) if source else None
            self.touchpad = None
            if schema and schema.has_key("send-events"):
                self.touchpad = Gio.Settings.new_full(schema, None, None)
                for signal in ("changed", "writable-changed"):
                    self.touchpad.connect(signal + "::send-events", self._sync_touchpad)

        button = Gtk.Button()
        button.add_css_class(style)
        status = label("", "touchpad-state")
        status.set_xalign(.5)
        status.set_justify(Gtk.Justification.CENTER)
        body.append(status)
        button.set_child(body)
        self._touchpad_buttons.append((button, status))
        button.connect("clicked", self._change_touchpad)
        button.connect("map", self._sync_touchpad)
        self._sync_touchpad()
        return button

    def _sync_touchpad(self, *_):
        mode = self.touchpad.get_string("send-events") if self.touchpad else None
        state = {"enabled": "On", "disabled": "Off",
                 "disabled-on-external-mouse": "Auto"}.get(mode, "Unavailable")
        writable = self.touchpad is not None and self.touchpad.is_writable("send-events")
        hint = {"enabled": "Turn touchpad off", "disabled": "Turn touchpad on",
                "disabled-on-external-mouse": "Off with an external mouse. Click to enable unconditionally."}
        for button, status in self._touchpad_buttons:
            status.set_text(state)
            button.set_sensitive(writable and mode in hint)
            button.set_tooltip_text(hint.get(mode) if writable else "Touchpad control unavailable")
            if mode == "enabled":
                status.add_css_class("touchpad-on")
            else:
                status.remove_css_class("touchpad-on")

    def _change_touchpad(self, _button):
        settings = self.touchpad
        if settings is None:
            return
        current = settings.get_string("send-events")
        target = "disabled" if current == "enabled" else "enabled"
        if (not settings.is_writable("send-events")
                or not settings.set_string("send-events", target)
                or settings.get_string("send-events") != target):
            self.toast("Could not change the touchpad setting")
        self._sync_touchpad()

    def _settings_shortcut(self, destination, icon, title, subtitle, source):
        button = Gtk.Button()
        button.add_css_class("control-button")
        button.add_css_class("shortcut-" + destination)
        button.set_tooltip_text(subtitle)
        button.add_css_class("hardware-tile")
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, valign=Gtk.Align.CENTER)
        box.append(hardware_art("gpu" if destination == "gpu" else "keyboard", 112, icon))
        for caption, style in ((title, "control-title"), ("", "shortcut-value")):
            value = label(caption, style)
            value.set_xalign(.5)
            value.set_justify(Gtk.Justification.CENTER)
            value.set_max_width_chars(23)
            box.append(value)
        source.bind_property("label", value, "label", GObject.BindingFlags.SYNC_CREATE)
        button.set_child(box)
        button.connect("clicked", self._on_tab_clicked, destination)
        return button

    def build_system_configuration(self):
        outer = Gtk.ScrolledWindow(vexpand=True)
        outer.add_css_class("main-content")
        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        content.add_css_class("section-body")
        outer.set_child(content)
        content.append(section_header("preferences-system-symbolic", "System Configuration",
                                      "Manage laptop controls, graphics and keyboard lighting."))
        tabs = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        tabs.add_css_class("system-config-tabs")
        self.system_config_tabs = {}
        for title, destination in (("Controls", "system"), ("GPU Performance", "gpu"), ("Aura Lighting", "lighting")):
            tab = self._tab(title, destination, destination == "system")
            tabs.append(tab)
            self.system_config_tabs[destination] = tab
        content.append(tabs)
        self.system_config_stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE,
                                             transition_duration=140)
        self.system_config_stack.set_vhomogeneous(False)
        self.system_config_stack.set_hhomogeneous(False)
        controls = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        gpu = self.build_gpu(outer)
        lighting = self.build_lighting(outer)
        graphics_link = self._settings_shortcut("gpu", "video-display-symbolic", "Graphics",
                                                "Choose a GPU mode for your workload.", self.gpu_current_badge)
        lighting_link = self._settings_shortcut("lighting", "input-keyboard-symbolic", "Keyboard",
                                                "Set Aura effects, colours and brightness.", self.selected_effect_title)
        controls.set_halign(Gtk.Align.CENTER)
        controls.set_valign(Gtk.Align.CENTER)
        controls.set_margin_top(24)
        controls.set_margin_bottom(24)
        self.system_config_stack.set_vexpand(True)
        battery = Gtk.Button()
        battery.add_css_class("hardware-tile")
        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, valign=Gtk.Align.CENTER)
        icon = Gtk.Image.new_from_icon_name("battery-good-symbolic")
        icon.set_pixel_size(48)
        body.append(icon)
        for text, style in (("Battery Care", "control-title"), ("Charge limits", "section-copy")):
            caption = label(text, style)
            caption.set_xalign(.5)
            body.append(caption)
        battery.set_child(body)
        battery.connect("clicked", lambda *_: self.nav_buttons["battery"].set_active(True))
        self.control_tiles = [graphics_link, lighting_link, battery]
        for card in sorted(self._CARDS, key=lambda item: not item[-1]):
            self.control_tiles.append(self._config_card(*card))
        self.control_tiles.append(self._config_card("Slash Lighting", "display-brightness-symbolic",
                                                     "Slash light bar", False))
        self.controls_grid = Gtk.Grid(column_spacing=16, row_spacing=16,
                                      column_homogeneous=True, row_homogeneous=True)
        for i, tile in enumerate(self.control_tiles):
            self.controls_grid.attach(tile, i % 4, i // 4, 1, 1)
        controls.append(self.controls_grid)
        adjustment = outer.get_hadjustment()
        adjustment.connect("notify::page-size", self._layout_controls)
        self._layout_controls(adjustment)
        self.system_config_stack.add_named(controls, "system")
        self.system_config_stack.add_named(gpu, "gpu")
        self.system_config_stack.add_named(lighting, "lighting")
        content.append(self.system_config_stack)
        return outer
