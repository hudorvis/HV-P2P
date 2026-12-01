# HV P2P v26.12.01.01

- Apply the approved HV RH/CTRL-TS charcoal gradient styling to SRVR panels, navigation, action buttons, link cards, fields and readouts. Desktop and browser share the QML components and retain independent viewport sizing and lossless PNG delivery.
- Apply matching shallow vertical gradients to CTRL-TS LVGL panels, AUX buttons, link pills and severity-dependent status banners. Keep coordinates, values, icons, AUX confirmation logic, touch queues and transport unchanged. ESP32 uses native two-stop gradients without blurred shadows.
- Setup labels: Joystick Direction, E-Stop in both CTRL and W1P panels, Motor Direction. Protocol and log role identifiers stay intact.
- Widen both preset banks' Save/Recall buttons so Confirm? and its countdown fit at supported desktop sizes.
- Enable localhost:5760 on the SRVR computer, retaining exact Host/Origin checks and restricting the localhost alias to loopback connections.
- Use native macOS configuration Save/Load dialogs on the desktop. Browser dialogs remain inside their own view.
- Give Geometry the same boxed column-heading treatment as Free-D Input/Output. Labels are Point / X (Tracking) / Y (Sag) / Z (Offset).
- Version all five components and complete GitHub packaging together. Rebuild embedded PDM dashboard assets for the new version; keep calibration, settings, SD logs and monitoring logic intact.

Source baseline: hudorvis/HV-P2P commit 028aebb89945593f88afe886c9f262bf6285fad6 (v26.11.16.05).
Styling approval: HV P2P CTRL-TS v26.12.01.01.html, based on HV-RH-CTRL-v26.11.30.10.html.
See TEST_RESULTS_v26.12.01.01.txt for checks actually completed. GitHub/native and physical checks are separate gates.
