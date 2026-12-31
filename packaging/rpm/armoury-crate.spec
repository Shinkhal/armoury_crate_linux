Name:           armoury-crate
Version:        %{pkg_version}
Release:        1
Summary:        GTK control center for supported ASUS laptops
License:        MIT
URL:            https://github.com/Shinkhal/armoury_crate_linux
BuildArch:      noarch
Requires:       python3-gobject
Requires:       python3-cairo
Requires:       gtk4
Requires:       libadwaita
Requires:       asusctl
Requires:       supergfxctl
Requires:       smartmontools
Requires:       pciutils
Requires:       procps-ng

%description
Community-built Armoury Crate-inspired controls for Linux, including ASUS
profiles, battery limits, keyboard lighting and GPU mode management.

%prep

%build

%install
install -Dpm 0755 %{_sourcedir}/armoury-crate %{buildroot}%{_bindir}/armoury-crate
install -d %{buildroot}%{_datadir}/armoury-crate
cp -a %{_sourcedir}/src %{buildroot}%{_datadir}/armoury-crate/
install -Dpm 0644 %{_sourcedir}/io.github.armourycrate.desktop %{buildroot}%{_datadir}/applications/io.github.armourycrate.desktop
install -Dpm 0644 %{_sourcedir}/armoury-crate.svg %{buildroot}%{_datadir}/icons/hicolor/scalable/apps/armoury-crate.svg

%files
%{_bindir}/armoury-crate
%{_datadir}/armoury-crate/src
%{_datadir}/applications/io.github.armourycrate.desktop
%{_datadir}/icons/hicolor/scalable/apps/armoury-crate.svg

%changelog
* Thu Dec 31 2026 Shinkhal Sinha <shinkhalsinha@gmail.com> - 1.0.2-1
- Apply audio volume changes as sliders move
- Add GNOME display brightness and refresh-rate controls

* Tue Dec 08 2026 Shinkhal Sinha <shinkhalsinha@gmail.com> - 0.4.2-1
- Use service-managed GPU state and simplify GPU switching to one logout prompt

* Wed Nov 25 2026 Shinkhal Sinha <shinkhalsinha@gmail.com> - 0.4.1-1
- Make GUI regression tests skip cleanly when GTK/PyGObject is unavailable

* Tue Nov 24 2026 Shinkhal Sinha <shinkhalsinha@gmail.com> - 0.4.0-1
- Add System Configuration with embedded GPU and Lighting views
- Improve GPU switching reliability and redesign Device Details
- Remove redundant Operating Mode navigation

* Mon Nov 16 2026 Shinkhal Sinha <shinkhalsinha@gmail.com> - 0.3.0-1
- Add the Device Details view with CPU, memory, GPU, and storage telemetry
- Persist SMART data until the user requests a refresh and install smartmontools
- Improve hybrid GPU telemetry, battery aggregation, and application smoke checks

* Mon Nov 16 2026 Shinkhal Sinha <shinkhalsinha@gmail.com> - 0.2.9-1
- Add Pycairo dependency, correct mixed-unit battery percentage calculation,
  fix hybrid GPU selection and vendor attribution, and add CI import smoke tests

* Mon Nov 16 2026 Shinkhal Sinha <shinkhalsinha@gmail.com> - 0.2.8-1
- Fix mixed-unit battery aggregation, GPU device identification, sensor
  label validation, and restore dashboard scrolling

* Mon Nov 16 2026 Shinkhal Sinha <shinkhalsinha@gmail.com> - 0.2.7-1
- Refine dashboard layout, telemetry cards, and sidebar sizing

* Sun Nov 15 2026 Shinkhal Sinha <shinkhalsinha@gmail.com> - 0.2.6-1
- Move NVIDIA telemetry off the GTK thread and add capability and regression checks

* Sun Nov 15 2026 Shinkhal Sinha <shinkhalsinha@gmail.com> - 0.2.5-1
- Stabilize telemetry, fan detection, packaging, and release validation

* Sun Nov 15 2026 Shinkhal Sinha <shinkhalsinha@gmail.com> - 0.2.3-1
- Add live device resource monitoring and running application usage
- Improve dashboard, keyboard lighting controls, and profile switching

* Sat Nov 14 2026 Shinkhal Sinha <shinkhalsinha@gmail.com> - 0.1.0-1
- Initial package
