# Troubleshooting

Start with the [requirements and installation instructions](../README.md#requirements).
This guide describes checks; it does not change hardware settings or enable services.

## The app does not start

Launch it from a terminal to see the error:

```sh
# From a source checkout:
./armoury-crate

# For the per-user installed version:
~/.local/bin/armoury-crate
```

An RPM/DEB install also provides `armoury-crate` on the system path.
Run the app as your desktop user in a graphical session, not with `sudo`.

`No module named gi`, a missing Gtk/Adw namespace, or a Cairo import error means
that the Python GTK dependencies are missing from the interpreter being used.
Install PyGObject, GTK 4, libadwaita, and Pycairo with your distribution's package
manager. If you activated a virtual environment, check whether it can access
those system packages. The source installer checks these dependencies.

## GPU modes are unavailable or do not change immediately

The `supergfxctl` executable alone is not enough: the `supergfxd` service must be
available for that backend. The app can also use supported ASUS firmware controls.
Inspect the relevant services on a systemd-based distribution:

```sh
systemctl status asusd supergfxd --no-pager
supergfxctl -s
supergfxctl -g
```

The last two commands list supported modes and read the current mode; they do
not request a mode change. Missing services or a failed command should be resolved
using your distribution's ASUS Linux setup instructions.

After a requested mode change, complete the logout or restart shown by the app.
Choosing **Later** leaves that session action to you; it does not prove that the
new GPU mode is already active. Save your work before completing the transition.
The app reads the active mode after the backend applies it.

The available modes vary with the hardware and backend. A laptop without a
supported mux or firmware interface cannot gain those controls through this app.

## Temperature, fan, or GPU values are unavailable

The app reads Linux interfaces and available vendor tools. Missing hwmon sensors,
DRM readings, or NVIDIA driver support can leave a metric unavailable. A missing
fan reading does not prove that the fan has stopped. Check
[the monitoring guide](monitoring-and-controls.md) for the source of each metric.
Disk rates require two samples before they can be calculated.

For a report, include the driver/kernel versions and say which values are missing;
do not substitute estimated values for unsupported sensors.

## Keyboard effects or battery limits are unavailable

Check that the ASUS utilities and service are installed for your distribution.
Supported effects, brightness levels, and charge controls vary with the keyboard,
firmware, and kernel interfaces. Custom fan curves and unsupported per-key RGB
are not provided.

Lighting choices are saved under
`${XDG_CONFIG_HOME:-~/.config}/armoury-crate/lighting-state.json`. This is app-saved
state; it is not a guarantee of firmware persistence outside the application.
Pending GPU transition information is stored beside it in `gpu-mode-pending.json`.
These locations use the configured XDG directory, or `~/.config` when unset.

## Drive health looks old or is missing

SMART readings require `smartmontools`, a supported drive, and permission to read
its health information. They are cached across app restarts until you choose
**Refresh SMART** in Device Details. The cache is
`${XDG_CACHE_HOME:-~/.cache}/armoury-crate/smart-storage.json` (`~/.cache` when the
XDG cache directory is unset). An omitted field does not itself indicate drive failure.

## Report a problem

Use the [bug-report form](https://github.com/Shinkhal/armoury_crate_linux/issues/new/choose).
Include app version (the source checkout's `VERSION` file or installed package
version), laptop model, distribution, kernel, relevant services, reproduction
steps, and expected/actual results. Redact serial numbers, account names,
hostnames, and any other private information from logs and screenshots.

See [SUPPORT.md](../SUPPORT.md) for help and [SECURITY.md](../SECURITY.md) for
private vulnerability reports. Do not post suspected vulnerabilities as public bugs.
