# ngspice testbenches

[![License: CC BY 4.0](https://img.shields.io/badge/License-CC%20BY%204.0-green?logo=creativecommons&logoColor=white)](https://creativecommons.org/licenses/by/4.0/)
[![ngspice](https://img.shields.io/badge/ngspice-36+-blueviolet)](https://ngspice.sourceforge.io/)
[![Netlists](https://img.shields.io/badge/netlists-12%20decks-orange)](#ngspice-testbenches)
[![Export](https://img.shields.io/badge/output-wrdata%20Bode-informational)](#ngspice-testbenches)

| Netlist | Script | Description |
| --- | --- | --- |
| `ac_open_loop.cir` | `run_ac.py --ngspice` | Open-loop AC (VCVS + RC, optional `fp2_hz` / `fz_hz`) |
| `ac_cm.cir` | `run_ac.py --ngspice` | Common-mode gain (CMRR extraction) |
| `stb_loop.cir` | `run_stb.py --ngspice` | Stability / loop gain (`loop_beta` applied in Python) |
| `noise_open_loop.cir` | `run_noise.py --ngspice` | Open-loop noise AC transfer netlist |
| `psrr.cir` | `run_psrr.py --ngspice` | Supply AC on VDD; single-pole PSRR feedthrough (`vm(out)`) |
| `slew_follower.cir` | `run_slew.py --ngspice` | Unity-gain follower transient slew bench |
| `slew_stub.cir` | `run_slew.py --ngspice` | TRAN toolchain stub (`.op`); step data from Python |
| `thd_open_loop.cir` | `run_thd.py --ngspice` | Open-loop transient THD bench |
| `thd_stub.cir` | `run_thd.py --ngspice` | TRAN toolchain stub (`.op`); THD data from Python |
| `gm_ac.cir` / `run_gm_ac.cir` | `run_gm_ac.py --ngspice` | Transconductance (Gm) AC testbenches |
| `run_tia_ac.cir` | `run_tia_ac.py --ngspice` | Transimpedance (TIA) AC testbench |

The dominant pole follows `wp = 2π·GBW/A0` with `Rlp·Clp = 1/wp` (see netlist comments).
Optional `fp2_hz` / `fz_hz` add a second RC pole and B-source zero (see `render_ngspice_ac_netlist`).
Common-mode ACM is measured via `ac_cm.cir` for CMRR extraction in `run_ac.py`.

AC/STB runs export Bode data with `wrdata` (frequency, `vdb(out)`, `vp(out)`).
