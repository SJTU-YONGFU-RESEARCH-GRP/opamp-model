# ngspice testbenches

[![License: CC BY 4.0](https://img.shields.io/badge/License-CC%20BY%204.0-green?logo=creativecommons&logoColor=white)](https://creativecommons.org/licenses/by/4.0/)
[![ngspice](https://img.shields.io/badge/ngspice-36+-blueviolet)](https://ngspice.sourceforge.io/)
[![Netlists](https://img.shields.io/badge/netlists-15%20decks-orange)](#ngspice-testbenches)
[![Export](https://img.shields.io/badge/output-wrdata%20Bode-informational)](#ngspice-testbenches)

| Netlist | Script | Description |
| --- | --- | --- |
| `ac_open_loop.cir` | `run_ac.py --ngspice` | Open-loop AC (VCVS + RC, optional `fp2_hz` / `fp3_hz` / `fz_hz`) |
| `ac_cm.cir` | `run_ac.py --ngspice` | Common-mode gain (CMRR extraction with optional `cmrr_pole_hz`) |
| `stb_loop.cir` | `run_stb.py --ngspice` | Stability / loop gain (`loop_beta` applied in netlist) |
| `noise_open_loop.cir` | `run_noise.py --ngspice` | Open-loop `.noise` + AC (isolated `Rn` thermal noise + `fp2`/`fp3`/`fz`) |
| `psrr.cir` | `run_psrr.py --ngspice` | Supply AC on VDD; proper-zero PSRR feedthrough (`vm(out)`) |
| `slew_follower.cir` | `run_slew.py --ngspice` | Unity-gain follower transient slew & swing-clamped bench |
| `thd_open_loop.cir` | `run_thd.py --ngspice` | Open-loop transient THD bench |
| `run_gm_ac.cir` | `run_gm_ac.py --ngspice` | Transconductance (Gm) AC testbench |
| `run_tia_ac.cir` | `run_tia_ac.py --ngspice` | Transimpedance (TIA) AC testbench |
| `refbuf_zout.cir` | `run_refbuf.py --ngspice` | Reference Buffer closed-loop `Zout(f)` peaking under `Cload`/`ESR` |
| `refbuf_kickback.cir` | `run_refbuf.py --ngspice` | Reference Buffer SAR capacitive-DAC kickback droop & N-bit recovery |
| `inamp_ac.cir` | `run_inamp.py --ngspice` | 3-opamp InAmp/PGA closed-loop differential AC (`G = 1 + 2*RF/RG`) |
| `inamp_cmrr.cir` | `run_inamp.py --ngspice` | 3-opamp InAmp/PGA common-mode AC & input-impedance mismatch CMRR |
| `inamp_noise.cir` | `run_inamp.py --ngspice` | 3-opamp InAmp/PGA dual-stage `.noise` (input + output voltage/current noise) |
| `inamp_gain_switch.cir` | `run_inamp.py --ngspice` | 3-opamp InAmp/PGA gain-switch settling transient |

The dominant pole follows `wp = 2π·GBW/A0` with `Rlp·Clp = 1/wp` (see netlist comments).
Optional `fp2_hz` / `fz_hz` add a second RC pole and B-source zero (see `render_ngspice_ac_netlist`).
Common-mode ACM is measured via `ac_cm.cir` for CMRR extraction in `run_ac.py`.

AC/STB runs export Bode data with `wrdata` (frequency, `vdb(out)`, `vp(out)`).
