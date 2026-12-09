# Armoury Crate for Linux (unofficial)

[![CI](https://github.com/Shinkhal/armoury_crate_linux/actions/workflows/ci.yml/badge.svg)](https://github.com/Shinkhal/armoury_crate_linux/actions/workflows/ci.yml)
[![Latest release](https://img.shields.io/github/v/release/Shinkhal/armoury_crate_linux)](https://github.com/Shinkhal/armoury_crate_linux/releases/latest)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

[Download RPM / DEB](https://github.com/Shinkhal/armoury_crate_linux/releases/latest) ·
[Installation](#installation) ·
[Hardware support](#hardware-support) ·
[Troubleshooting](docs/troubleshooting.md) ·
[Report a bug](https://github.com/Shinkhal/armoury_crate_linux/issues/new/choose)

A community-built GTK4/libadwaita control center for supported ASUS laptops. It is an independent project and is not affiliated with or endorsed by ASUS. ASUS, ROG, TUF, and Armoury Crate are trademarks of their respective owners.

## Features

- Dashboard with device, processor, graphics, operating-system, CPU, memory, storage, battery, fan, and GPU-mode details.
- Device page with **Resource Monitor**, **Running Applications**, and **Device Details** views. The monitor plots live CPU/GPU, memory, disk, and fan telemetry, with four metric levels and 1-, 5-, or 10-minute history views. Device Details summarizes CPU, memory, graphics, physical drives, and available SMART health. SMART results are stored in the user's cache directory until **Refresh SMART** is selected. Sensor coverage depends on the hardware and available Linux drivers.
- Running application usage grouped by process name, with CPU and resident-memory readings.
- ASUS Quiet, Balanced, and Performance profiles, plus supported battery charge-limit controls.
- Keyboard backlight controls and supported Aura effects, with a multi-row effect picker, color presets, and the native color picker.
- Integrated/hybrid GPU mode through `supergfxctl`.

GPU switching uses the running `supergfxd` service when available, with ASUS firmware controls as a fallback. Selecting a mode requests the change directly. The app then prompts for the logout or restart required by the backend. Save your work first, or choose **Later** and complete that action from the desktop menu. **Log out now** proceeds without a second GNOME confirmation. The active mode updates after the transition completes.

Telemetry is read from Linux interfaces such as `/proc`, `/sys`, hwmon, and available vendor utilities. Missing or unsupported sensors are shown as unavailable; support varies by laptop, firmware, GPU, and installed drivers.

See [the monitoring and hardware support guide](docs/monitoring-and-controls.md) for metric levels, data sources, and known limitations.

## Hardware support

The development/reference laptop is an **ASUS TUF Gaming A15 FA506IHRB**.
This is not a compatibility guarantee for every ASUS, ROG, or TUF model. The app
uses the interfaces your kernel, firmware, drivers, and installed services expose.

| Feature | Backend / requirement | Limitations |
| --- | --- | --- |
| CPU, RAM, disk and process monitoring | Linux `/proc`, `/sys`, hwmon, and `ps` | Available metrics vary by kernel and sensor exposure. |
| GPU monitoring | `nvidia-smi` or DRM sysfs / hwmon | Driver-dependent; unsupported values remain unavailable. |
| Quiet / Balanced / Performance | `asusctl`, with desktop/D-Bus fallbacks | Only profiles exposed by the backend can be applied. |
| Battery charge limit | ASUS service or kernel battery interface | Model- and firmware-dependent. |
| Keyboard brightness and Aura | `asusctl` / ASUS firmware | Effects depend on keyboard support; no emulated per-key RGB. |
| GPU modes | Running `supergfxd`, with supported ASUS firmware fallback | Offered modes and required logout/restart depend on the backend. |
| Drive health | `smartmontools` | Requires an accessible supported drive; results are cached. |

See the [monitoring and controls guide](docs/monitoring-and-controls.md) for
telemetry sources and [troubleshooting](docs/troubleshooting.md) for unavailable
controls. Custom fan curves are not implemented.

## Project information

- [Contributing](CONTRIBUTING.md)
- [Code of Conduct](CODE_OF_CONDUCT.md)
- [Security policy](SECURITY.md)
- [Support](SUPPORT.md)
- [Troubleshooting](docs/troubleshooting.md)
- [Changelog](CHANGELOG.md)
- [License](LICENSE)
- [Citation metadata](CITATION.cff)

## Source layout

- `src/app.py` and `src/window.py` provide startup and the shared application shell.
- `src/pages/` contains the dashboard, device, system-configuration, battery, lighting, and GPU views. Scenario profile controls are part of the dashboard.
- `src/components/` contains reusable GTK widgets; `src/hardware/` contains Linux telemetry and ASUS control integrations.
- `src/config.py` and `src/styles.py` hold app settings and shared GTK styling.
- `assets/` contains optional artwork and UI icons.
- `packaging/` contains RPM and DEB build definitions.
- `install.sh` checks ASUS hardware compatibility and runtime dependencies, offers to install missing packages from configured distribution repositories, then installs the app for the current user. `uninstall.sh` removes the app files without removing system dependencies.

Hardware support varies by laptop and firmware. Unsupported controls are not emulated: this app does not provide custom fan curves or per-key RGB where the firmware exposes no Linux interface.

## Requirements

- A Linux desktop with Python 3, GTK 4, libadwaita, PyGObject, and Pycairo.
- `asusctl` for ASUS profile, battery, and keyboard-lighting controls.
- `supergfxctl` for GPU mode switching.
- `ps` (from `procps`) for the Running Applications view.
- `smartmontools` for storage health data; support depends on the drive and its permissions.
- `nvidia-smi` is optional and used for NVIDIA telemetry when available; AMD/Linux DRM sysfs sensors are used where exposed.
- An ASUS laptop with the corresponding kernel/firmware interfaces.

## Installation

### Option 1: release packages

Download the `.rpm` or `.deb` from the
[latest release](https://github.com/Shinkhal/armoury_crate_linux/releases/latest).
Install ASUS service packages from repositories supported by your distribution
first; the app packages do not bundle `asusd` or `supergfxd`.

Install the downloaded file with your distribution's package manager. For example,
from the directory containing the download:

```sh
# Fedora / RPM-based distributions (DNF)
sudo dnf install ./armoury-crate-*.noarch.rpm

# Debian / Ubuntu (APT)
sudo apt install ./armoury-crate_*_all.deb
```

These are alternative installation commands for the matching package format.
Package availability for ASUS services varies by distribution.

### Option 2: per-user source install

Clone the repository, then run the installer as your normal desktop user:

```sh
git clone https://github.com/Shinkhal/armoury_crate_linux.git
cd armoury_crate_linux
./install.sh
```

The installer requests elevated privileges only for system package operations;
do not run the graphical application as root.

The installer checks for `asusctl`, `supergfxctl`, GTK 4, libadwaita, PyGObject, Pycairo, `pciutils`, and `procps`. It supports APT, DNF/YUM, Pacman, Zypper, APK, XBPS, Emerge, and Eopkg based distributions. It asks before installing missing packages and uses `sudo` for system package operations. On Fedora it offers the Terra repository; on Arch it offers the signed OGC repository. Other distributions need the ASUS utility packages available in their configured repositories. NixOS needs its declarative service configuration, so the installer reports that requirement instead of editing `/etc/nixos` automatically. ASUS Linux's supported distro list and package availability change over time; check its [current distro documentation](https://github.com/OpenGamingCollective/asusctl/blob/main/docs/getting-started/supported-distributions.md) if a package is missing. Hardware support also depends on the laptop model, kernel, and firmware.

The source installer places the app in the current user's `~/.local` directories.
Launch **Armoury Crate** from the desktop application menu or run:

```sh
~/.local/bin/armoury-crate
```

To run the checkout without installing it, first install the runtime dependencies,
then run `./armoury-crate` from the repository root.

To remove a per-user source installation:

```sh
./uninstall.sh
```

For an RPM/DEB installation, remove `armoury-crate` with the same distribution
package manager used to install it. The source uninstaller does not remove
system-installed packages.

## Troubleshooting and support

If a control is unavailable, the app will not invent hardware support. Check
[the troubleshooting guide](docs/troubleshooting.md) for startup/import errors,
GPU transitions, missing sensors, keyboard effects, and cached SMART readings.
For bugs, use the [issue forms](https://github.com/Shinkhal/armoury_crate_linux/issues/new/choose)
and include the laptop model, app version, distribution, kernel, relevant service
state, and steps to reproduce. Remove private details from logs before posting.

## Development and package builds

Contributor setup and verification commands are in [CONTRIBUTING.md](CONTRIBUTING.md).
CI runs unit tests on Python 3.10 and 3.12 and checks application imports with GTK
installed. A passing CI run does not establish hardware support on an untested model.

### Build packages

RPM and DEB packages are built for tagged releases and attached to the GitHub release. Both packages require `asusctl` and `supergfxctl`, in addition to the GTK/Python runtime dependencies. Install the matching service packages from repositories supported by your distribution before installing Armoury Crate.

To build packages locally, install `rpmbuild` and `dpkg-deb`, then run:

```sh
./packaging/build-packages.sh
```

Artifacts are written to `dist/`.

## Artwork

The repository intentionally excludes images and artwork extracted from ASUS Windows packages. The application uses desktop symbolic-icon fallbacks when optional local artwork is absent. Do not redistribute ASUS assets without permission from the rights holder.

## Safety

This app can change supported hardware settings. Review the source before running it, and only use it on hardware you own or are authorized to manage. It does not bundle privileged services or perform automatic installation of system packages.
