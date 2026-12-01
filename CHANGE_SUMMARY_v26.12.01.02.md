# HV P2P v26.12.01.02

Correct the macOS Intel SRVR browser-runtime test timeout seen in v26.12.01.01.

The test performed synchronous HTTP requests on the Qt thread and assumed HTTP 204 meant the browser click had already executed. It only acknowledges queueing. A delayed Qt event-loop turn can expire that queued input before it reaches QML. The fixture now services the existing production dispatcher immediately after an accepted request; normal frame age, layout, visibility and control-lease validation still apply.

A 1.35-second UI-thread stall reproduces the original Monitoring timeout with the previous test helper. The corrected test passes the same stall and the complete browser scenario. Desktop CI now runs the retained --stall-after-input regression on macOS Intel, Apple Silicon and Windows.

All five component release IDs advance together, and the PDM embedded dashboard is regenerated for the matching version. Approved gradient styling, Setup/Free-D labels, native macOS config dialogs, localhost support, motion and E-Stop logic, OTA integrity checks and persisted settings are retained from v26.12.01.01.

Source baseline: hudorvis/HV-P2P f125be48b002c3b8cb33effc0f34cf6e928a9016.
Styling reference remains HV P2P CTRL-TS v26.12.01.01.html.
