"""Keep physical output modes separate from toolkit coordinates."""
from math import isfinite
import re

MUTTER = "org.gnome.Mutter.DisplayConfig"
MUTTER_PATH = "/org/gnome/Mutter/DisplayConfig"
PROPERTIES = "org.freedesktop.DBus.Properties"


def rate_text(hz):
    if not hz or not isfinite(hz) or hz <= 0:
        return "Unavailable"
    if abs(hz - round(hz)) < .01:
        return f"{round(hz)} Hz"
    return f"{hz:.2f}".rstrip("0").rstrip(".") + " Hz"


def display_name(connector, model, number, builtin=False):
    integrated = builtin or connector.lower().startswith(("edp", "lvds", "dsi"))
    name = (model or "").strip()
    if not name or re.fullmatch(r"0x[0-9a-f]+|unknown|unidentified", name, re.I):
        return "Built-in display" if integrated else f"Display {number}"
    return name


def active_displays(state):
    _, outputs, logical, _ = state
    layout = {spec[0]: (scale, primary, len(specs) > 1)
              for _, _, scale, _, primary, specs, _ in logical for spec in specs}
    result = []
    for spec, modes, props in outputs:
        connector, _, model, _ = spec
        current = next((m for m in modes if m[-1].get("is-current")), None)
        if not current or connector not in layout:
            continue
        scale, primary, mirrored = layout[connector]
        _, width, height, hz, *_ = current
        name = display_name(connector, props.get("display-name") or model,
                            len(result) + 1, props.get("is-builtin"))
        options = {hz: current[0]}
        if not mirrored:
            for mode_id, w, h, rate, _, scales, properties in modes:
                if ((w, h) == (width, height) and isfinite(rate) and rate > 0 and scale in scales
                        and properties.get("refresh-rate-mode", "fixed") ==
                        current[-1].get("refresh-rate-mode", "fixed")):
                    options.setdefault(rate, mode_id)
        rates = sorted(options, reverse=True)
        result.append(dict(rates=rates, modes=[options[rate] for rate in rates],
                           current_mode=current[0], name=name, connector=connector, primary=primary,
                           width=width, height=height, hz=hz, scale=scale, physical=True))
    return sorted(result, key=lambda item: not item["primary"])


def mutter_call(method, parameters=None, interface=MUTTER):
    from gi.repository import Gio

    bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    result = bus.call_sync(MUTTER, MUTTER_PATH, interface, method, parameters, None,
                           Gio.DBusCallFlags.NO_AUTO_START, 1600, None)
    return result.unpack()


def read_mutter():
    from gi.repository import GLib

    try:
        outputs = active_displays(mutter_call("GetCurrentState"))
    except (GLib.Error, ValueError, TypeError, IndexError, AttributeError, KeyError):
        return []
    try:
        allowed, = mutter_call("Get", GLib.Variant("(ss)", (MUTTER, "ApplyMonitorsConfigAllowed")),
                               PROPERTIES)
    except GLib.Error:
        allowed = True  # Older Mutter versions do not expose this property.
    if not allowed:
        for output in outputs:
            output["modes"] = []
    return outputs


def refresh_configuration(state, connector, mode_id):
    """Build a full layout with one mode changed, or reject a stale selection."""
    _, outputs, logical, properties = state
    target = next((output for output in active_displays(state)
                   if output["connector"] == connector), None)
    if target is None or mode_id not in target["modes"] or mode_id == target["current_mode"]:
        raise ValueError("Refresh rate is no longer selectable")

    monitors = {spec: (modes, props) for spec, modes, props in outputs}
    config = []
    for x, y, scale, transform, primary, specs, _ in logical:
        group = []
        for spec in specs:
            modes, props = monitors[spec]
            port = spec[0]
            current, = (mode[0] for mode in modes if mode[-1].get("is-current"))
            settings = {key: (kind, props[source]) for key, kind, source in (
                ("underscanning", "b", "is-underscanning"), ("color-mode", "u", "color-mode"),
                ("rgb-range", "u", "rgb-range"),
            ) if source in props}
            group.append((port, mode_id if port == connector else current, settings))
        config.append((x, y, scale, transform, primary, group))
    options = {}
    if properties.get("supports-changing-layout-mode"):
        options["layout-mode"] = ("u", properties["layout-mode"])
    leased = [spec for spec, _, props in outputs if props.get("is-for-lease")]
    if leased:
        options["monitors-for-lease"] = ("a(ssss)", leased)
    return config, options


def set_refresh_rate(connector, mode_id):
    from gi.repository import GLib

    try:
        state = mutter_call("GetCurrentState")
        config, options = refresh_configuration(state, connector, mode_id)
        for *_, group in config:
            for _, _, settings in group:
                for key, (kind, value) in settings.items():
                    settings[key] = GLib.Variant(kind, value)
        options = {key: GLib.Variant(kind, value) for key, (kind, value) in options.items()}
        # Persistent changes use GNOME Shell's confirmation and automatic rollback.
        mutter_call("ApplyMonitorsConfig", GLib.Variant("(uua(iiduba(ssa{sv}))a{sv})",
                    (state[0], 2, config, options)))
        return True
    except (GLib.Error, ValueError, KeyError):
        return False


def backlight(connector=None):
    from gi.repository import GLib

    (serial, outputs), = mutter_call("Get", GLib.Variant("(ss)", (MUTTER, "Backlight")), PROPERTIES)
    output = next((item for item in outputs if item["active"] and item["max"] > item["min"]
                   and (connector is None or connector == item["connector"])), None)
    return serial, output


def read_brightness(connector=None):
    from gi.repository import GLib

    try:
        _, output = backlight(connector)
    except GLib.Error:
        return None
    if output is None:
        return None
    percent = round(100 * (output["value"] - output["min"]) / (output["max"] - output["min"]))
    return output["connector"], max(0, min(100, percent))


def set_brightness(connector, percent):
    from gi.repository import GLib

    try:
        serial, output = backlight(connector)
        if output is None:
            return False, None
        value = output["min"] + round((output["max"] - output["min"]) * percent / 100)
        mutter_call("SetBacklight", GLib.Variant("(usi)", (serial, connector, value)))
    except GLib.Error:
        return False, read_brightness()
    return True, read_brightness(connector)
