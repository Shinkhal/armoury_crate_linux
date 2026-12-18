"""Keep physical output modes separate from toolkit coordinates."""
from math import isfinite
import re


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
    layout = {spec[0]: (scale, primary)
              for _, _, scale, _, primary, specs, _ in logical for spec in specs}
    result = []
    for spec, modes, props in outputs:
        connector, _, model, _ = spec
        current = next((m for m in modes if m[-1].get("is-current")), None)
        if not current or connector not in layout:
            continue
        scale, primary = layout[connector]
        _, width, height, hz, *_ = current
        name = display_name(connector, props.get("display-name") or model,
                            len(result) + 1, props.get("is-builtin"))
        rates = sorted({m[3] for m in modes if m[1:3] == current[1:3]
                        and isfinite(m[3]) and m[3] > 0}, reverse=True)
        result.append(dict(rates=rates, name=name, connector=connector, primary=primary,
                           width=width, height=height, hz=hz, scale=scale, physical=True))
    return sorted(result, key=lambda item: not item["primary"])


def read_mutter():
    from gi.repository import Gio, GLib
    bus_name = "org.gnome.Mutter.DisplayConfig"
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        state = bus.call_sync(bus_name, "/org/gnome/Mutter/DisplayConfig", bus_name,
                              "GetCurrentState", None, None, Gio.DBusCallFlags.NO_AUTO_START,
                              1600, None)
        return active_displays(state.unpack())
    except (GLib.Error, ValueError, TypeError, IndexError, AttributeError, KeyError):
        return []
