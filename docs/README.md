# opamp-model documentation

[![License: CC BY 4.0](https://img.shields.io/badge/License-CC%20BY%204.0-green?logo=creativecommons&logoColor=white)](https://creativecommons.org/licenses/by/4.0/)
[![Docs](https://img.shields.io/badge/docs-reference-blue)](#documents)
[![Macromodel](https://img.shields.io/badge/opamp-P0%2FP1%2FP2%20enhanced-2ea44f)](#verilog-a-macromodel-enhancements-configurable_opampva)
[![Reference](https://img.shields.io/badge/flicker%20noise-NEWCAS%202021-informational)](https://ieeexplore.ieee.org/document/9462742)

Index for the **opamp-model** package (voltage op-amp, TIA, Gm, Reference Buffer, and InAmp/PGA macromodels; multi-engine benches; reporting).

## Documents

| Document | Purpose |
| --- | --- |
| [MODEL.md](MODEL.md) | Macromodel equations, impedance/noise/large-signal, peer-engine rules |
| [bench_spec.md](bench_spec.md) | Bench stimuli, per-engine support, outputs, default sweeps |
| [metrics_catalog.md](metrics_catalog.md) | Metric names, units, implementation status |
| [golden_metrics.yaml](golden_metrics.yaml) | Optional transistor-level reference targets |
| [Flicker Noise Analysis on Chopper Amplifier (IEEE Xplore)](https://ieeexplore.ieee.org/document/9462742) | Flicker noise modeling reference (device-level; NEWCAS 2021) |

## Quick reference

| Engine | AC / STB / CMRR | Noise | PSRR | Slew / THD | TIA / Gm AC | RefBuf / InAmp |
| --- | --- | --- | --- | --- | --- | --- |
| **python** | Full macromodel | Full macromodel | Full macromodel | Full macromodel | Full macromodel | Full macromodel (`refbuf.py`, `inamp.py`) |
| **ngspice** | Native `ac_open_loop.cir`, `stb_loop.cir`, `ac_cm.cir` (`wrdata`) | Native `.noise` thermal + config 1/f (`ngspice_native_noise_merge`) | Native `psrr.cir` (`ngspice_psrr`) | Native `slew_follower.cir`, `thd_open_loop.cir` (`wrdata`) | Native `run_tia_ac.cir`, `run_gm_ac.cir` (`wrdata`) | Native `refbuf_*.cir`, `inamp_*.cir` (`wrdata` + `.noise`) |
| **spectre** | Native VA `ac_open_loop.scs`, `stb_loop.scs`, `ac_cm.scs` (PSF) | Native VA `.noise` PSF (`spectre_noise_psf`) | Native VA `psrr.scs` (`spectre_psrr`) | Native VA `slew_follower.scs`, `thd_open_loop.scs` (PSF) | Native VA `run_tia_ac.scs`, `run_gm_ac.scs` (PSF) | Native VA `refbuf_*.scs`, `inamp_*.scs` (PSF) |

Run all benches:

```bash
./scripts/run_all_simulations.sh --skip-missing
```

Results land under `outputs/<engine>/` with per-bench `*_REPORT.md`, `opamp_metrics.json`, CSV/SVG sweeps, and a top-level `REPORT.md`. Cross-engine parity is checked with `scripts/compare_engines.py` (25 tolerance-checked metrics across `outputs/COMPARE_REPORT.md`).

## Flicker noise (op-amp macromodel)

Open-loop flicker follows [Flicker Noise Analysis on Chopper Amplifier (IEEE Xplore)](https://ieeexplore.ieee.org/document/9462742) device equations (Eq. 1, Coram `KF`/`AF`, Verilog-A `flicker_noise`). Chopper/system-level noise is **out of scope** for this package.

| Layer | Scope |
| --- | --- |
| **Python** | `en_flicker_1hz_v_per_sqrt_hz`, `en_flicker_ef`, `in_white_a_per_sqrt_hz`, `in_flicker_1hz_a_per_sqrt_hz`, `in_flicker_ef`, `kf`/`af`/`bias_current_a`, computed `en_flicker_corner_hz` (`flicker_corner_frequency`) |
| **Verilog-A** | Ground-referenced `n_noi` voltage `white_noise` + `flicker_noise` and input current noise on `configurable_opamp.va` |
| **Benches** | `run_noise.py` (open-loop across Python, ngspice, and Spectre) |

See [MODEL.md — Noise](MODEL.md#noise).

### Legacy parameter note

The pre-paper pair `en_flicker_at_1hz_v_per_sqrt_hz` + `en_flicker_corner_hz` (scale-factor form) remains supported as constructor/CLI aliases during migration. New configs and `golden_metrics.yaml` prefer **`en_flicker_1hz_v_per_sqrt_hz`** (true density at 1 Hz) and **`en_flicker_ef`** (exponent `EF`); the computed corner frequency is exported in `opamp_metrics.json` under `noise.en_flicker_corner_hz`.

## Verilog-A macromodel enhancements (`configurable_opamp.va`, `configurable_tia.va`, `configurable_gm.va`)

`veriloga/configurable_opamp.va` exposes the full 43-parameter macromodel synchronized with `OpampConfig`, `OpampNoiseConfig`, and CLI helpers while remaining backward compatible (optional non-idealities default to `0.0`):

- **P0:** Ground-referenced internal voltage noise node (`n_noi`) eliminates dual-supply DC shift and `RIN_OHM^2` flicker scaling, enabling native Spectre `.noise` PSF parity (`spectre_noise_psf`).
- **P1:** Multi-pole/zero AC (`FP2_HZ`, `FP3_HZ`, `FZ_HZ`), DC precision (`VOS_V`, `IB_A`, `IOS_A`), common-mode input impedance (`RCM_OHM`, `CCM_F`), negative-supply `–PSRR` (`PSRR_MINUS_DB`, `PSRR_MINUS_POLE_HZ`), input-referred current noise (`IN_WHITE_A_PER_SQRT_HZ`, `IN_FLICKER_1HZ_A_PER_SQRT_HZ`, `IN_FLICKER_EF`), asymmetric anti-windup slew limiting (`SR_V_PER_S`, `SR_NEG_V_PER_S` via `n_dom`), soft rail clamping (`VOH_DROP_V`, `VOL_DROP_V`), internal series `ROUT_OHM` + shunt `COUT_F` + smooth `ISC_A` clamp (`ENABLE_INTERNAL_ROUT`), and live temperature drift (`ENABLE_TEMP_DRIFT`, `TNOM_C`, `*_TC_*`).
- **P2:** Frequency-dependent CMRR pole (`CMRR_POLE_HZ`), quiescent supply current (`IQ_A`), and weak polynomial harmonic distortion (`THD_A2`, `THD_A3`).
- **TIA, Gm, RefBuf & InAmp VA modules:** `veriloga/configurable_tia.va` implements an inverting op-amp TIA with current-input port `iin` shorted to `inn`, feedback `RF_OHM || CF_F`, input shunt `RIN_OHM || (CIN_F + CS_F)`, and multi-pole `FP2_HZ`/`FP3_HZ`/`FZ_HZ`; `veriloga/configurable_gm.va` implements a VCCS OTA with optional `tanh` saturation (`IMAX_A`), DC bias (`IBIAS_A`), and `ROUT_OHM || COUT_F`; `veriloga/configurable_refbuf.va` models a SAR ADC reference buffer with inductive closed-loop `Zout(f)` peaking under `Cload`/`ESR` and kickback charge-injection recovery; `veriloga/configurable_inamp.va` models a 3-opamp InAmp/PGA with `G = 1 + 2*RF/RG` or `GAIN_CODE`, gain error/drift, gain- and frequency-dependent CMRR, input impedance mismatch, dual-stage noise, and PGA gain-switch transient.

## Engine parity & current notes

| Area | Status |
| --- | --- |
| AC / STB / AC comp / CMRR / PSRR | Native across Python, ngspice, and Spectre (25/25 peer tolerance checks total) |
| Spectre noise | Native VA `.noise` PSF extraction (`spectre_noise_psf`) with PSF unit metadata detection |
| ngspice noise | Native ngspice `.noise` thermal amplification (`Rn`) merged with config 1/f flicker (`ngspice_native_noise_merge`) |
| Slew / THD | Native TRAN across Python, ngspice (`slew_follower.cir`, `thd_open_loop.cir`), and Spectre (`slew_follower.scs`, `thd_open_loop.scs`) |
| TIA / Gm AC | Native across Python, ngspice (`run_tia_ac.cir`, `run_gm_ac.cir`), and Spectre (`run_tia_ac.scs`, `run_gm_ac.scs`) |
| Reference Buffer & InAmp / PGA | Native zero-replay across Python, ngspice (`refbuf_*.cir`, `inamp_*.cir`), and Spectre (`configurable_refbuf.va`, `configurable_inamp.va`) |
| Passive `Zin` / `Zout` scalars | Analytical `impedance.py` from `OpampConfig` (`zin_ohm`, `zout_ohm`) |

`compare_engines.py` checks cross-engine spread across all three simulators and marks parity **n/a** only when a metric falls back to a non-comparable source in `PARITY_SKIP_SOURCES`. `golden_metrics.yaml` provides an optional reference column only.

## Planned work

- Native ngspice 1/f flicker synthesis without analytical flicker merge
- Negative-supply `–PSRR` and `Zin`/`Zout` standalone SPICE/Spectre bench scripts
- Optional pole/zero fitting directly from measured Bode sweeps
