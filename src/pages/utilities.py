"""Linux display, sound, service and desktop integration."""
import platform
import re
import shutil

from gi.repository import Gdk, Gio, GLib, Gtk

from components.widgets import action, clear_children, label, panel, screen
from components.widgets import hardware_art, adaptive_pair, workspace
from hardware.displays import (MUTTER, MUTTER_PATH, display_name, rate_text, read_brightness,
                               read_mutter, set_brightness, set_refresh_rate)
from config import TELEMETRY_REFRESH_SECONDS
from hardware.asus import command
from preferences import BUILD, INTERVALS, RELEASES, release_status


def row(title, detail, control):
    group = Gtk.Box(spacing=14)
    copy = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, hexpand=True)
    copy.append(label(title, "control-title"))
    if detail:
        copy.append(label(detail, "section-copy"))
    group.append(copy)
    control.set_valign(Gtk.Align.CENTER)
    group.append(control)
    group.add_css_class("suite-row")
    return group


OUTPUT = "@DEFAULT_AUDIO_SINK@"
INPUT = "@DEFAULT_AUDIO_SOURCE@"


def sound_state(target=OUTPUT):
    result = command(["wpctl", "get-volume", target], timeout=3)
    match = re.search(r"Volume:\s*([0-9]+(?:\.[0-9]+)?)", result.stdout or "")
    if result.returncode or not match:
        return None
    return round(float(match.group(1)) * 100), "MUTED" in result.stdout


def service_status():
    info = {}
    for tool, service in (("asusctl", "asusd"), ("supergfxctl", "supergfxd")):
        result = command([tool, "--version"], timeout=3)
        version = (result.stdout or "").strip().splitlines()
        status = command(["systemctl", "is-active", service], timeout=3)
        info[tool] = (version[0][:80] if version and result.returncode == 0 else
                      "Version unavailable" if shutil.which(tool) else "Not installed",
                      (status.stdout or "").strip() or "Unknown")
    return info


class Utilities:
    def open_panel(self, _, panel_name):
        choices = {
            "display": (["gnome-control-center", "display"], ["systemsettings", "kcm_kscreen"], ["xfce4-display-settings"]),
            "sound": (["gnome-control-center", "sound"], ["systemsettings", "kcm_pulseaudio"], ["pavucontrol"]),
            "color": (["gnome-control-center", "color"], ["systemsettings", "kcm_colord"]),
        }
        for args in choices[panel_name]:
            if shutil.which(args[0]):
                try:
                    Gio.Subprocess.new(args, Gio.SubprocessFlags.NONE)
                    return
                except GLib.Error:
                    continue
        self.toast("Open this control in your desktop settings.")

    def build_display(self):
        outer, box = screen("video-display-symbolic", "Display Settings",
                            "Connected monitors, desktop scaling and colour management.")
        self.monitors = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.display_rows = []
        self.display_width = outer.get_hadjustment()
        self.display_width.connect("notify::page-size", self.layout_displays)
        box.append(workspace(self.monitors))
        brightness = panel()
        self.brightness_reading = label("Checking…", "readout")
        brightness.append(row("Brightness", "Display backlight", self.brightness_reading))
        self.brightness_slider = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
        self.brightness_slider.set_draw_value(False)
        self.brightness_slider.add_css_class("ac-slider")
        self.brightness_slider.update_property([Gtk.AccessibleProperty.LABEL], ["Display brightness"])
        self.brightness_slider.set_sensitive(False)
        self.brightness_handler = self.brightness_slider.connect("value-changed", self.change_brightness)
        self.brightness_connector = None
        brightness.append(self.brightness_slider)
        box.append(workspace(brightness))
        tools = panel()
        buttons = Gtk.Box(spacing=10)
        buttons.append(action("Rescan", self.refresh_displays))
        buttons.append(action("Colour profiles", self.open_panel, "color"))
        buttons.append(action("Display settings", self.open_panel, "display", primary=True))
        tools.append(row("Desktop controls", "Arrange monitors, change modes or manage colour.", buttons))
        box.append(workspace(tools))
        self.display_proxy = None
        Gio.DBusProxy.new_for_bus(Gio.BusType.SESSION, Gio.DBusProxyFlags.DO_NOT_AUTO_START,
                                 None, MUTTER, MUTTER_PATH, MUTTER, None, self.watch_display)
        return outer

    def watch_display(self, _, result):
        if self.closed_for_updates:
            return
        try:
            self.display_proxy = Gio.DBusProxy.new_for_bus_finish(result)
        except GLib.Error:
            return
        self.display_proxy.connect("g-signal", self.display_signal)
        self.display_proxy.connect("g-properties-changed", self.display_properties_changed)

    def display_signal(self, _, sender, name, parameters):
        if name == "MonitorsChanged" and self.stack.get_visible_child_name() == "display":
            self.refresh_displays()

    def display_properties_changed(self, _, changed, invalidated):
        if self.stack.get_visible_child_name() == "display":
            if changed.lookup_value("Backlight", None) is not None or "Backlight" in invalidated:
                self.refresh_brightness()

    def refresh_brightness(self):
        self.jobs.submit("display brightness", read_brightness, self.show_brightness, periodic=True)

    def show_brightness(self, state):
        self.brightness_connector = state[0] if state is not None else None
        self.brightness_slider.set_sensitive(state is not None)
        if state is None:
            self.brightness_reading.set_text("Unavailable")
            return
        _, percent = state
        with self.brightness_slider.handler_block(self.brightness_handler):
            self.brightness_slider.set_value(percent)
        self.brightness_reading.set_text(f"{percent}%")

    def change_brightness(self, slider):
        connector = self.brightness_connector
        percent = round(slider.get_value())
        self.brightness_reading.set_text(f"{percent}%")

        def done(result):
            success, state = result
            self.show_brightness(state)
            if not success:
                self.toast("Could not change display brightness.")

        self.jobs.submit("display brightness", lambda: set_brightness(connector, percent), done)

    def layout_displays(self, adjustment, *_):
        wide = adjustment.get_page_size() >= 850
        for pair in self.display_rows:
            pair.set_orientation(Gtk.Orientation.HORIZONTAL if wide else Gtk.Orientation.VERTICAL)

    def refresh_displays(self, *_):
        # GDK runs on GTK. Mutter supplies the actual mode and fractional scale.
        if not self.jobs.busy("display mode change"):
            self.jobs.submit("display modes", read_mutter, self.show_displays)
        self.refresh_brightness()

    def change_refresh_rate(self, selector, _, output):
        selected = selector.get_selected()
        modes = output["modes"]
        if selected >= len(modes) or self.jobs.busy("display mode change"):
            return
        self.monitors.set_sensitive(False)

        def done(success):
            self.monitors.set_sensitive(True)
            if not success:
                self.toast("Could not change the refresh rate.")
            self.refresh_displays()

        self.jobs.submit("display mode change",
                         lambda: set_refresh_rate(output["connector"], modes[selected]), done)

    def show_displays(self, outputs):
        clear_children(self.monitors)
        if not outputs:
            displays = Gdk.Display.get_default().get_monitors()
            for i in range(displays.get_n_items()):
                item = displays.get_item(i)
                bounds = item.get_geometry()
                port = item.get_connector() or ""
                outputs.append(dict(name=display_name(port, item.get_model(), i + 1),
                                    connector=port, primary=False, width=bounds.width,
                                    height=bounds.height, hz=item.get_refresh_rate() / 1000,
                                    scale=item.get_scale_factor(), physical=False))
        if not outputs:
            self.monitors.append(label("No active displays reported.", "section-copy"))
        self.display_rows.clear()
        for output in outputs:
            pair = Gtk.Box(spacing=14)
            pair.set_homogeneous(True)
            visual = panel()
            visual.add_css_class("equipment")
            port = output["connector"] or "Display"
            visual.append(label(port + ("  ·  PRIMARY" if output["primary"] else ""), "kicker"))
            visual.append(hardware_art("monitor", 308, "video-display-symbolic"))
            model = label(output["name"], "readout")
            model.set_xalign(.5)
            visual.append(model)
            pair.append(visual)
            info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, homogeneous=True)
            physical = output["physical"]
            size = f"{output['width']} × {output['height']} px"
            scale = f"{output['scale']:.0%}" if physical else f"{output['scale']}×"
            for title, value, detail in (
                ("Resolution" if physical else "Logical size", size,
                 "Active display mode" if physical else "Desktop coordinates"),
                ("Refresh rate", rate_text(output["hz"]), ""),
                ("Scale" if physical else "GTK scale", scale,
                 "Desktop scaling" if physical else "Toolkit scale factor"),
            ):
                stat = panel()
                stat.set_valign(Gtk.Align.FILL)
                modes = output.get("modes", [])
                if title == "Refresh rate" and len(modes) > 1:
                    reading = Gtk.DropDown.new_from_strings([rate_text(hz) for hz in output["rates"]])
                    reading.set_selected(modes.index(output["current_mode"]))
                    reading.update_property([Gtk.AccessibleProperty.LABEL], ["Refresh rate"])
                    reading.connect("notify::selected", self.change_refresh_rate, output)
                else:
                    reading = label(value, "readout")
                if title == "Refresh rate" and output["hz"] > 0:
                    reading.set_tooltip_text(f"{output['hz']:.3f} Hz")
                line = row(title, detail, reading)
                line.set_valign(Gtk.Align.CENTER)
                line.set_vexpand(True)
                stat.append(line)
                info.append(stat)
            pair.append(info)
            self.display_rows.append(pair)
            self.monitors.append(pair)
        self.layout_displays(self.display_width)

    def build_audio(self):
        outer, box = screen("audio-volume-high-symbolic", "Audio",
                            "Adjust the default PipeWire playback and recording devices.")
        self.channels = {}
        speakers = self.audio_card(OUTPUT, "Output volume", "speakers", "audio-speakers-symbolic")
        mic = self.audio_card(INPUT, "Microphone", "microphone", "audio-input-microphone-symbolic")
        audio = adaptive_pair(outer, speakers, mic, 900)
        audio.set_homogeneous(True)
        box.append(workspace(audio))
        devices = panel()
        devices.append(row("Inputs and outputs", "Choose your default playback and recording devices.",
                           action("Sound settings", self.open_panel, "sound")))
        box.append(workspace(devices))
        return outer

    def audio_card(self, target, title, art, fallback):
        card = panel()
        card.add_css_class("equipment")
        card.append(label("PLAYBACK" if target == OUTPUT else "RECORDING", "kicker"))
        card.append(hardware_art(art, 264, fallback))
        reading = label("Checking…", "readout")
        card.append(row(title, "Default device", reading))
        slider = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
        slider.set_draw_value(False)
        slider.add_css_class("ac-slider")
        slider.update_property([Gtk.AccessibleProperty.LABEL], [title])
        handler = slider.connect("value-changed", self.change_volume, target)
        card.append(slider)
        mute = action("Mute", self.audio_write, "set-mute", "toggle", target)
        card.append(mute)
        self.channels[target] = slider, reading, mute, handler
        self.show_volume(None, target)
        return card

    def change_volume(self, slider, target):
        _, reading, mute, _ = self.channels[target]
        percent = round(slider.get_value())
        reading.set_text(f"{percent}%" + (" · Muted" if mute.get_label() == "Unmute" else ""))
        self.audio_write(None, "set-volume", f"{percent}%", target)

    def audio_write(self, _, verb, value, target=OUTPUT):
        def update():
            result = command(["wpctl", verb, target, value], timeout=3)
            return result.returncode, sound_state(target)

        def done(result):
            code, state = result
            if verb != "set-mute" or not self.jobs.busy("volume " + target):
                self.show_volume(state, target)
            else:
                self.channels[target][2].set_sensitive(state is not None)
                self.channels[target][2].set_label("Unmute" if state and state[1] else "Mute")
            if code:
                self.toast("Could not change the audio device.")

        key = "volume " + target
        if verb == "set-mute":
            key = "mute " + target
            self.channels[target][2].set_sensitive(False)
        self.jobs.submit(key, update, done)

    def show_volume(self, state, target=OUTPUT):
        slider, reading, mute, handler = self.channels[target]
        slider.set_sensitive(state is not None)
        mute.set_sensitive(state is not None and not self.jobs.busy("mute " + target))
        if state is None:
            reading.set_text("Unavailable")
            mute.set_label("Mute")
            return
        percent, muted = state
        with slider.handler_block(handler):
            slider.set_range(0, max(100, percent))
            slider.set_value(percent)
        reading.set_text(f"{percent}%" + (" · Muted" if muted else ""))
        mute.set_label("Unmute" if muted else "Mute")

    def build_updates(self):
        outer, box = screen("software-update-available-symbolic", "Update Center",
                            "Check application releases and inspect the ASUS services on this laptop.")
        card = panel()
        card.append(row("Armoury Crate Linux", f"Source version {BUILD}",
                        action("Check for updates", self.check_updates, primary=True)))
        self.release_text = label("Checks GitHub on request. Updates are installed manually.", "section-copy")
        card.append(self.release_text)
        link = Gtk.LinkButton.new_with_label(RELEASES, "View releases on GitHub")
        link.set_halign(Gtk.Align.START)
        card.append(link)
        box.append(card)
        self.services = panel()
        self.services.append(label("Checking services…", "section-copy"))
        box.append(self.services)
        return outer

    def check_updates(self, *_):
        self.release_text.set_text("Checking GitHub…")
        self.jobs.submit("release check", release_status, self.release_text.set_text, periodic=True)

    def show_services(self, services):
        clear_children(self.services)
        self.services.append(label("SYSTEM SERVICES", "kicker"))
        for name, (version, status) in services.items():
            self.services.append(row(name, version, label(status, "control-state-text")))
        self.services.append(label("Manage service packages with your distribution’s package manager.", "section-copy"))

    def build_settings(self):
        outer, box = screen("preferences-system-symbolic", "Settings",
                            "Set your startup preferences and inspect this installation.")
        card = panel()
        expanded = Gtk.Switch()
        expanded.set_active(self.prefs.expanded)
        expanded.connect("notify::active", self.set_expanded)
        card.append(row("Expanded navigation", "Show page names on startup.", expanded))
        options = ["Default"] + [f"{n} s" for n in INTERVALS]
        interval = Gtk.DropDown.new_from_strings(options)
        interval.set_selected((None, *INTERVALS).index(self.prefs.interval))
        interval.connect("notify::selected", self.change_interval)
        card.append(row("Dashboard refresh", "Longer intervals reduce background work.", interval))
        box.append(card)
        about = panel()
        about.append(label("ABOUT", "kicker"))
        about.append(row("Armoury Crate Linux", "Unofficial community project for ASUS laptops.",
                         label(BUILD, "control-state-text")))
        about.append(row("Linux kernel", platform.machine(), label(platform.release(), "section-copy")))
        about.append(row("GTK", "Desktop interface", label(f"{Gtk.get_major_version()}.{Gtk.get_minor_version()}", "section-copy")))
        box.append(about)
        return outer

    def set_expanded(self, switch, _):
        self.prefs.expanded = switch.get_active()
        self.sidebar_menu_button.set_active(not self.prefs.expanded)
        self.save_preferences()

    def change_interval(self, selector, _):
        self.prefs.interval = (None, *INTERVALS)[selector.get_selected()]
        self.save_preferences()
        GLib.source_remove(self.telemetry_timer_id)
        self.start_status_timer()

    def start_status_timer(self):
        seconds = self.prefs.interval or max(1, round(TELEMETRY_REFRESH_SECONDS))
        self.telemetry_timer_id = GLib.timeout_add_seconds(seconds, self.refresh_timer)
        self.status_footer.set_text(f"Live status · {seconds} s")

    def visit_page(self, name, rescan=False):
        if name == "library":
            if self.apps is None or rescan:
                self.scan_apps()
            else:
                self.render_library()
        elif name == "display":
            self.refresh_displays()
        elif name == "audio":
            for target in (OUTPUT, INPUT):
                self.jobs.submit("volume " + target, lambda target=target: sound_state(target),
                                 lambda state, target=target: self.show_volume(state, target), periodic=True)
        elif name == "updates":
            self.jobs.submit("service status", service_status, self.show_services, periodic=True)
