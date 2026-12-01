# Approved HV interface styling

Approved 1 December 2026 for HV P2P CTRL-TS and SRVR, and as the default visual standard for future ESP32 touchscreen projects.

Reference: HV P2P CTRL-TS v26.12.01.01.html and HV-RH-CTRL-v26.11.30.10.html.

| Surface | Top | Middle | Bottom |
| --- | --- | --- | --- |
| Screen | #141b20 | — | #0f1316 |
| Panel | #20282d | #1a2126 at 46% | #171c20 |
| Button / link card | #293136 | #1d2429 at 46% | #171c20 |
| Selected | #2a3b40 | #233137 at 48% | #1f2b2f |
| Readout | #11191e | #141c21 at 46% | #171f24 |

Cyan #26d5ff headings, lime #72ed21 secondary values, white #f0f2f1 primary values, muted #aeb4b1 labels, border #4a4f52. Preserve red/amber/green safety meanings. Use subtle highlights, compact rounded borders and crisp text; avoid blurred text or raster assets for labels.

For LVGL 8 on ESP32 use native vertical two-stop gradients, opaque panels and no blurred shadows. Keep motion, safety, update screens and confirmation behaviour independent of styling. Existing projects keep their approved layout and controls unless a layout change is requested. SRVR uses shared QML components for desktop and browser rendering; typography stays at the existing native platform font. Touchscreen typography remains Montserrat.
