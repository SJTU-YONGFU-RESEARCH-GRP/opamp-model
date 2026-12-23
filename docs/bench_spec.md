# Testbench specification

Self-contained bench definitions for **opamp-model**. Metric names and default sweeps were derived from a historical Cadence characterization flow; no external library or schematic is required to run this package.

## Multi-engine rule

Each engine (**python**, **ngspice**, **spectre**) runs its **own** implementation of the macromodel in [MODEL.md](MODEL.md). No engine is “golden”; reported metrics come from that engine’s simulation and extractor. `compare_engines.py` checks cross-engine spread across 14 tolerance-checked metrics (with parity **n/a** only when an engine falls back to a source in `PARITY_SKIP_SOURCES`) and displays an optional reference column from `golden_metrics.yaml` (transistor-level reference only).

## Default frequency sweep (AC / STB / noise / PSRR / TIA / Gm)

Configured via ``OpampConfig.sweep`` (``BenchSweepConfig``):

| Parameter | Default | Netlist rendering |
| --- | --- | --- |
| Start | 1 Hz | Parameterized (`f_start`) in ngspice & Spectre decks |
| Stop | 100 MHz | Parameterized (`f_stop`) in ngspice & Spectre decks |
| Scale | Logarithmic | `.ac dec` (ngspice) / `ac start=... stop=... dec=...` (Spectre) |
| Points per decade | 10 | Parameterized (`dec`) in ngspice & Spectre decks |

Both ngspice and Spectre netlists receive ``f_start``, ``f_stop``, and ``dec`` from ``OpampConfig.sweep`` at render time.

## Engine support matrix

| Bench | Script | python | ngspice | spectre |
| --- | --- | --- | --- | --- |
| AC open-loop & CMRR | `run_ac.py` | Full | `ac_open_loop.cir`, `ac_cm.cir` (`wrdata`) | `ac_open_loop.scs`, `ac_cm.scs` (PSF) |
| STB loop gain | `run_stb.py` | Full | `stb_loop.cir` (`loop_beta` in netlist, `wrdata`) | `stb_loop.scs` (`loop_beta` in netlist, PSF) |
| Noise | `run_noise.py` | Full | `noise_open_loop.cir` native thermal + config 1/f (`ngspice_native_noise_merge`) | `noise_open_loop.scs` native VA `.noise` (`spectre_noise_psf`) |
| PSRR | `run_psrr.py` | Full | `psrr.cir` (`ngspice_psrr`) | `psrr.scs` + VA (`spectre_psrr`) |
| AC compensation | `run_ac_comp.py` | Full | `ac_open_loop.cir` (`wrdata`) | `ac_open_loop.scs` (PSF) |
| Slew rate | `run_slew.py` | Full | `slew_follower.cir` (`ngspice_tran_wrdata`) | `slew_follower.scs` + VA (`spectre_tran_psf`) |
| THD | `run_thd.py` | Full | `thd_open_loop.cir` (`ngspice_tran_wrdata`) | `thd_open_loop.scs` + VA (`spectre_tran_psf`) |
| TIA AC | `run_tia_ac.py` | Full | `run_tia_ac.cir` (`ngspice_wrdata`) | `run_tia_ac.scs` + `configurable_tia.va` (PSF) |
| Gm AC | `run_gm_ac.py` | Full | `run_gm_ac.cir` (`ngspice_wrdata`) | `run_gm_ac.scs` + `configurable_gm.va` (PSF) |

Batch runner ``scripts/run_all_simulations.sh`` invokes all nine benches for all available engines (`python`, `ngspice`, `spectre`), aggregates `REPORT.md` per engine, and runs `scripts/compare_engines.py`.

## Benches

### AC (`run_ac.py`)

| Output | Definition | Unit |
| --- | --- | --- |
| `Aol_Gain` | Open-loop differential gain | dB |
| `ACM` | Common-mode gain | dB |
| `CMRR` | ``Aol - ACM`` (dB) | dB |
| `Zin`, `Zout` | ``|Rin‖Cin|``, ``|Rout‖Cout|`` vs f | Ω |

**Artifacts:** ``ac_bode.csv``, ``ac_bode.svg``, ``ac_bode_phase.svg``, ``cmrr.csv``, ``cmrr.svg``, ``cmrr_rejection.svg``, ``impedance.svg``, ``impedance_zout.svg``, ``AC_REPORT.md``.

Historical Cadence extraction (documentation only):

- `Aol_Gain`: `dB20((VF("/OUTP") / VF("/VIN1")))`
- `ACM`: `dB20((VF("/OUTP1") / VF("/VIN1")))`
- `CMRR`: `dB20((VF("/OUTP") / VF("/VIN1")) / (VF("/OUTP1") / VF("/VIN1")))`

**Netlists:** ``testbench/ngspice/ac_open_loop.cir``, ``testbench/ngspice/ac_cm.cir``, ``testbench/spectre/ac_open_loop.scs``, ``testbench/spectre/ac_cm.scs``.

### STB (`run_stb.py`)

| Output | Definition |
| --- | --- |
| Loop gain magnitude | dB vs frequency |
| Loop gain phase | degrees vs frequency |
| GBW | Frequency where \|loop gain\| = 0 dB |
| Phase margin | Phase at GBW + 180° (see `MODEL.md`) |
| Gain margin | dB at −180° phase crossing |

``loop_beta`` is rendered directly into ``stb_loop.cir`` and ``stb_loop.scs`` (preserving ``ac_bode.csv`` untouched).

**Artifacts:** ``stb_bode.csv``, ``stb_bode.svg``, ``stb_bode_phase.svg``, ``STB_REPORT.md``.

**Netlists:** ``testbench/ngspice/stb_loop.cir``, ``testbench/spectre/stb_loop.scs``.

### Noise (`run_noise.py`)

| Output | Definition | Unit |
| --- | --- | --- |
| Output noise spectrum | ``e_out(f) = e_n(f) · |A_ol(f)|`` | V/√Hz |
| Input-referred spot @ 1 kHz | Interpolated ``e_n`` | V/√Hz |
| Integrated noise | RMS over analysis band | V |

**Artifacts:** ``noise_spectrum.csv``, ``noise_spectrum.svg``, ``noise_breakdown.svg``, ``noise_breakdown_out.svg``, ``NOISE_REPORT.md``.

**Netlists:** ``testbench/ngspice/noise_open_loop.cir``, ``testbench/spectre/noise_open_loop.scs``.

ngspice runs native ``.noise`` on an isolated thermal resistor ``Rn`` amplified through the multi-pole AC stage and RSS-merges analytical 1/f flicker (`ngspice_native_noise_merge`). Spectre runs native VA ``white_noise`` + ``flicker_noise`` on ``n_noi`` and reads the `.noise` PSF directly (`spectre_noise_psf`) with PSF metadata unit detection. See [MODEL.md](MODEL.md#noise-engine-details).

Metrics: ``en_white_v_per_sqrt_hz``, ``en_flicker_1hz_v_per_sqrt_hz``, ``en_flicker_corner_hz`` (computed white/flicker PSD intersection), ``en_in_spot_1khz_v_per_sqrt_hz``, ``en_out_spot_1khz_v_per_sqrt_hz``, ``integrated_noise_rms_v``. CLI: ``--en-white-nv-per-sqrt-hz``, ``--en-flicker-1hz-nv-per-sqrt-hz``, ``--en-flicker-ef``, ``--in-white-pa-per-sqrt-hz``, ``--in-flicker-1hz-pa-per-sqrt-hz``, ``--in-flicker-ef``, ``--kf``, ``--af``, ``--bias-current-a``.

### PSRR (`run_psrr.py`)

| Output | Definition | Unit |
| --- | --- | --- |
| `psrr_db` | DC PSRR ``-20 log10 |H_ps(jω)|`` | dB |
| `psrr_hf_db` | High-frequency PSRR at ``100 × psrr_pole_hz`` | dB |
| `PSRR(f)` | Supply rejection vs frequency | dB |

**Artifacts:** ``psrr.csv``, ``psrr.svg``, ``PSRR_REPORT.md``.

**Netlists:** ``testbench/ngspice/psrr.cir``, ``testbench/spectre/psrr.scs``.

### Slew rate (`run_slew.py`)

| Output | Definition | Unit |
| --- | --- | --- |
| SR+ / SR− | Max dVout/dt on unity-gain follower step (10–90 %) | V/s |

**Artifacts:** ``slew_step.csv``, ``slew.svg``, ``slew_noise.svg``, ``SLEW_REPORT.md``.

**Netlists:** ``testbench/ngspice/slew_follower.cir``, ``testbench/spectre/slew_follower.scs``.

### THD (`run_thd.py`)

| Output | Definition |
| --- | --- |
| THD | Total harmonic distortion on coherent sinusoidal steady state |
| HD2, HD3 | Individual harmonic levels |

Disabled when ``--ideal`` or ``nl_a2`` / ``nl_a3`` are zero.

**Artifacts:** ``thd_waveform.csv``, ``thd_spectrum.csv``, ``thd_waveform.svg``, ``thd_spectrum.svg``, ``THD_REPORT.md``.

**Netlists:** ``testbench/ngspice/thd_open_loop.cir``, ``testbench/spectre/thd_open_loop.scs``.

### TIA (`run_tia_ac.py`)

| Output | Definition | Unit |
| --- | --- | --- |
| `Zt` | Closed-loop transimpedance Vout/Iin (or Vout/Vin for voltage TIA) | Ω or V/V |
| Bandwidth | −3 dB frequency of `Zt` | Hz |

**Artifacts:** ``tia_zt.csv``, ``tia_zt.svg``, ``tia_zt_phase.svg``, ``TIA_REPORT.md``.

**Netlists:** ``testbench/ngspice/run_tia_ac.cir``, ``testbench/spectre/run_tia_ac.scs`` (with ``veriloga/configurable_tia.va``).

### Gm (`run_gm_ac.py`)

| Output | Definition | Unit |
| --- | --- | --- |
| `gm` | Transconductance vs frequency | S |
| `Rout` | Output resistance | Ω |
| `Gain (DC)` | Loaded transfer DC gain `20 log10(gm · Rout)` | dB |
| Bandwidth | −3 dB frequency of loaded transfer | Hz |

**Artifacts:** ``gm_ac_bode.csv``, ``gm_ac_bode.svg``, ``gm_ac_bode_phase.svg``, ``gm_vs_f.svg``, ``GM_AC_REPORT.md``.

**Netlists:** ``testbench/ngspice/run_gm_ac.cir``, ``testbench/spectre/run_gm_ac.scs`` (with ``veriloga/configurable_gm.va``).

### AC compensation / gain peaking (`run_ac_comp.py`)

Reuses the open-loop AC simulation from `run_ac.py` (same engines). Near GBW, reports **`peak_db`**: maximum excess gain (dB) over an ideal single-pole rolloff in `[0.1×GBW, 10×GBW]`, plus **`peak_freq_hz`**.

| Output | Definition | Unit |
| --- | --- | --- |
| `peak_db` | Max gain excess over 1-pole ideal near GBW | dB |
| `peak_freq_hz` | Frequency of `peak_db` | Hz |

**Artifacts:** ``ac_comp.svg``, ``ac_comp_phase.svg``, ``AC_COMP_REPORT.md``; merges ``peak_db`` and ``peak_freq_hz`` into ``opamp_metrics.json`` → ``ac``.

## Unified outputs

Each engine directory ``outputs/<engine>/`` accumulates:

| File | Content |
| --- | --- |
| `opamp_metrics.json` | Scalar metrics by section (merged across benches) |
| `AC_REPORT.md`, `STB_REPORT.md`, `NOISE_REPORT.md`, `PSRR_REPORT.md`, `AC_COMP_REPORT.md`, `SLEW_REPORT.md`, `THD_REPORT.md`, `TIA_REPORT.md`, `GM_AC_REPORT.md` | Per-bench Markdown + embedded SVGs |
| `REPORT.md` | Index of bench reports and standalone SVG gallery |
| `logs/` | Simulation logs, rendered netlists, Verilog-A copies (gitignored) |

## Port naming (documentation)

Historical net names used only in docs and golden targets:

| Net | Role |
| --- | --- |
| `/VIN1` | Differential input reference |
| `/OUTP` | Main output |
| `/OUTP1` | Auxiliary / CM test output |
| `/VSS` | Negative supply / ground |
| `/IPRB0` | STB injection probe |

Behavioral models use abstract ports `inp`, `inn`, `out`, `vdd`, `vss` (plus `iin` on `configurable_tia.va` and `iout` on `configurable_gm.va`).
