# Spectre testbenches

[![License: CC BY 4.0](https://img.shields.io/badge/License-CC%20BY%204.0-green?logo=creativecommons&logoColor=white)](https://creativecommons.org/licenses/by/4.0/)
[![Cadence Spectre](https://img.shields.io/badge/simulator-Cadence%20Spectre-2ea44f)](#spectre-testbenches)
[![Verilog-A](https://img.shields.io/badge/HDL-Verilog--A%20%2F%20AHDL-00599C)](#spectre-testbenches)
[![Netlists](https://img.shields.io/badge/netlists-16%20decks-orange)](#spectre-testbenches)

Verilog-A decks (`.scs`) targeting `veriloga/configurable_opamp.va`, `configurable_tia.va`, `configurable_gm.va`, `configurable_refbuf.va`, and `configurable_inamp.va`.

| Netlist | Purpose |
| --- | --- |
| `ac_open_loop.scs` | Open-loop AC magnitude/phase Bode |
| `ac_cm.scs` | Common-mode gain (CMRR extraction) |
| `stb_loop.scs` | Loop gain / stability (`STB`) |
| `noise_open_loop.scs` | Input-referred voltage & current noise |
| `psrr.scs` | Supply AC on VDD for PSRR extraction |
| `slew_follower.scs` | Unity-gain follower transient slew & swing bench (`configurable_opamp.va`) |
| `thd_open_loop.scs` | Open-loop coherent transient THD bench (`configurable_opamp.va`) |
| `run_gm_ac.scs` | Transconductance (Gm) AC bench (`configurable_gm.va`) |
| `run_tia_ac.scs` | Transimpedance (TIA) AC bench (`configurable_tia.va` + native `isource`) |
| `refbuf_zout.scs` | Reference Buffer closed-loop `Zout(f)` peaking (`configurable_refbuf.va`) |
| `refbuf_kickback.scs` | Reference Buffer SAR kickback recovery transient (`configurable_refbuf.va`) |
| `inamp_ac.scs` | 3-opamp InAmp/PGA differential AC (`configurable_inamp.va`) |
| `inamp_cmrr.scs` | 3-opamp InAmp/PGA common-mode AC & mismatch CMRR (`configurable_inamp.va`) |
| `inamp_noise.scs` | 3-opamp InAmp/PGA native VA dual-stage `.noise` (`configurable_inamp.va`) |
| `inamp_gain_switch.scs` | 3-opamp InAmp/PGA gain-switch transient (`configurable_inamp.va`) |
| `opamp_include.scs` | Shared Verilog-A include helper |

Requirements:

- Cadence Spectre with Verilog-A (AHDL)
- `spectre` on `PATH`

The Python driver renders netlists under `<output-dir>/logs/netlists/` and rewrites
the template `include` to an absolute `ahdl_include` for `veriloga/configurable_opamp.va`
(so Spectre can run from the output folder).

No external Cadence library cells are required for the behavioral flow.
