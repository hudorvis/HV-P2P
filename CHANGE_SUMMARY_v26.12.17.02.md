# HV P2P v26.12.17.02 | Changes from v26.12.01.03

**Candidate for native build and bench review, 17 December 2026**

- **v26.12.17.02 test correction** keeps the simulated W1P stationary across a delayed status refresh. The CTRL-only banner assertion and all application and firmware logic from v26.12.17.01 are retained. The remaining changes below were introduced in v26.12.17.01.
- **SRVR motion** limits repeats to the last valid decision, preserves zero and stop requests, checks timestamps and peers and rechecks a stop arriving during a calculation. Centred zero-deadband recalls now work.
- **W1P** distinguishes a valid zero timestamp at clock rollover from an absent velocity command. The 500 ms watchdog setting and physical brake and DI0 logic remain unchanged.
- **Setup and files** validate imports and backups, keep the selected drive mode after unrelated edits and align requested profiles with W1P bounds. Review any profile previously set above 20 m/s.
- **Free-D** has independent packet timing and clears stale displayed rates. **Run** retains its layout and uses explicit panel width references and a diagram font fallback.
- **PDM** returns retained history after a RAM buffer wrap. The embedded page and SRVR recover the available samples. SD data format and settings storage are preserved.
- **CTRL and CTRL-TS** keep the prior application behaviour and styling with the shared release version. No WSI or W3P board image was added.
- **Validation** adds the SRVR runtime, W1P watchdog and PDM ring checks to the release process. Optional Chromium and Free-D measurement tools are included.

The [audit](DEEP_CODE_AUDIT_v26.12.17.02.md) records the measurements and outstanding gates. This source ZIP contains no compiled applications or flash images.
