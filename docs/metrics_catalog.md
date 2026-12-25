# Op-amp metrics catalog

Target figures of merit for **opamp-model**, mapped to benches and implementation status.

## Status legend

| Status | Meaning |
| --- | --- |
| **reported** | Written to `opamp_metrics.json` from simulation or extraction |
| **param** | Derived from macromodel parameters (not a separate simulation) |
| **ideal** | Disabled by `--ideal` or zero nonlinearity/noise |
| **planned** | Bench or model path documented here; not wired yet |
| **scaffold** | Netlist runs but curves/metrics fall back to Python |

## Small-signal / AC / STB

| Metric | Unit | Bench | Status |
| --- | --- | --- | --- |
| Open-loop gain `a0_db` | dB | AC | **reported** (python, ngspice, spectre) |
| Unity-gain BW `gbw_hz` | Hz | AC / STB | **reported** (python, ngspice, spectre) |
| Phase margin `phase_margin_deg` | deg | STB | **reported** (python, ngspice, spectre) |
| Gain margin `gain_margin_db` | dB | STB | **reported** (may be null if no −180° crossing) |
| Gain peaking `peak_db` | dB | AC comp | **reported** (`run_ac_comp.py`, all 3 engines) |
| Gain peaking frequency `peak_freq_hz` | Hz | AC comp | **reported** (`run_ac_comp.py`, all 3 engines) |
| Second pole / zero fit | Hz | AC | **planned** (optional fit from Bode) |

## Impedance

| Metric | Unit | Bench | Status |
| --- | --- | --- | --- |
| `zin_ohm` @ 1 Hz | Ω | AC | **reported** (`python_macromodel`, `impedance.py`) |
| `zout_ohm` @ 1 Hz | Ω | AC | **reported** (`python_macromodel`, `impedance.py`) |
| `rin_ohm`, `cin_f`, `rout_ohm`, `cout_f` | Ω / F | AC | **param** (`OpampConfig`) |
| `Zin(f)`, `Zout(f)` curves | Ω | AC | **reported** (`impedance.svg`, `impedance_zout.svg`) |

## CMRR / PSRR

| Metric | Unit | Bench | Status |
| --- | --- | --- | --- |
| `cmrr_db` at DC | dB | AC | **reported** (python, ngspice, spectre) |
| `acm_db` at DC | dB | AC | **reported** (python, ngspice, spectre) |
| `CMRR(f)`, `ACM(f)` curves | dB | AC | **reported** (`cmrr.csv`, `cmrr.svg`, `cmrr_rejection.svg`) |
| `psrr_db` at DC | dB | PSRR | **reported** (`psrr_macromodel` / `ngspice_psrr` / `spectre_psrr`) |
| `psrr_hf_db` @ `100 × psrr_pole_hz` | dB | PSRR | **reported** (`psrr_macromodel` / `ngspice_psrr` / `spectre_psrr`) |
| `psrr_vs_f` / `PSRR(f)` curve | dB | PSRR | **reported** (`psrr.csv`, `psrr.svg`) |

## Noise

Paper reference: [Flicker Noise Analysis on Chopper Amplifier (IEEE Xplore)](https://ieeexplore.ieee.org/document/9462742) ([local PDF](Flicker_Noise_Analysis_on_Chopper_Amplifier.pdf)).

| Metric / Key | Unit | Bench | Status |
| --- | --- | --- | --- |
| `en_white_v_per_sqrt_hz` | V/√Hz | Noise | **param** (or **ideal** with `--ideal`) |
| `en_flicker_1hz_v_per_sqrt_hz` | V/√Hz | Noise | **param** — true density at 1 Hz (paper `pwr` / Spectre `flicker_noise`) |
| `en_flicker_corner_hz` | Hz | Noise | **param** (`OpampNoiseConfig`) — computed white/flicker PSD intersection via `flicker_corner_frequency(noise)` (exact JSON key in `opamp_metrics.json`; `OpampNoiseConfig` also accepts it as a legacy constructor alias) |
| `en_flicker_ef` | — | Noise | **param** (config) — voltage PSD exponent `EF` (default `1.0`) |
| `in_white_a_per_sqrt_hz` | A/√Hz | Noise | **param** (config) — input-referred white current noise density |
| `in_flicker_1hz_a_per_sqrt_hz` | A/√Hz | Noise | **param** (config) — input-referred flicker current density at 1 Hz |
| `in_flicker_ef` | — | Noise | **param** (config) — current PSD exponent `EF` (default `1.0`) |
| `kf`, `af`, `bias_current_a` | — / A | Noise | **param** (config) — Coram `Pn = KF·\|I\|^AF` flicker bias model |
| `en_in_spot_1khz_v_per_sqrt_hz` | V/√Hz | Noise | **reported** (`python_macromodel` / `ngspice_native_noise_merge` / `spectre_noise_psf`) |
| `en_out_spot_1khz_v_per_sqrt_hz` | V/√Hz | Noise | **reported** (`python_macromodel` / `ngspice_native_noise_merge` / `spectre_noise_psf`) |
| `integrated_noise_rms_v` | V | Noise | **reported** (`python_macromodel` / `ngspice_native_noise_merge` / `spectre_noise_psf`) |

## Large-signal / distortion

| Metric | Unit | Bench | Status |
| --- | --- | --- | --- |
| `slew_pos_vps` / `slew_neg_vps` | V/s | Slew | **reported** (measured 10–90 % step on python, ngspice, spectre) or **param** |
| Output swing | V | — | **param** (`vswing_high_v`, `vswing_low_v`, `voh_drop_v`, `vol_drop_v`) |
| `thd_db` / `hd2_db` / `hd3_db` | dB | THD | **reported** (python, ngspice, spectre) or **ideal** |

## TIA / Gm (derived)

| Metric | Unit | Bench | Status |
| --- | --- | --- | --- |
| Transimpedance DC `zt_dc_ohm` / `zt_dc_db` | Ω / dB | TIA AC | **reported** (`run_tia_ac.py`, python, ngspice, spectre) |
| `Zt(f)` curve | Ω | TIA AC | **reported** (`tia_zt.csv`, `tia_zt.svg`, `tia_zt_phase.svg`) |
| TIA bandwidth `bandwidth_hz` (−3 dB) | Hz | TIA AC | **reported** (python, ngspice, spectre) |
| Transconductance `gm_s` | S | Gm AC | **reported** (`run_gm_ac.py`, python, ngspice, spectre) |
| Output resistance `rout_ohm` | Ω | Gm AC | **reported** (python, ngspice, spectre) |
| Loaded gain (DC) `gain_db` | dB | Gm AC | **reported** (`gm_ac_bode.svg`, `gm_ac_bode_phase.svg`) |
| Gm bandwidth `bandwidth_hz` (−3 dB) | Hz | Gm AC | **reported** (python, ngspice, spectre) |
| `gm(f)` curve | S | Gm AC | **reported** (`gm_vs_f.svg`) |

## Reference Buffer & InAmp / PGA (v0.5.0)

| Metric | Unit | Bench | Status |
| --- | --- | --- | --- |
| `zout_dc_ohm` / `zout_peak_ohm` / `zout_peak_freq_hz` | Ω / Hz | RefBuf | **reported** (`run_refbuf.py`, python, ngspice, spectre) |
| `droop_peak_v` / `settling_time_s` (0.5 LSB @ 16-bit) | V / s | RefBuf | **reported** (`run_refbuf.py`, python, ngspice, spectre) |
| `gain_dc_db` / `bandwidth_hz` (`G = 1 + 2*RF/RG`) | dB / Hz | InAmp | **reported** (`run_inamp.py`, python, ngspice, spectre) |
| `cmrr_dc_db` / `cmrr_hf_db` | dB | InAmp | **reported** (`run_inamp.py`, python, ngspice, spectre) |
| `en_rti_1khz_v_per_sqrt_hz` / `integrated_noise_rms_v` | V/√Hz / V | InAmp | **reported** (`run_inamp.py`, python, ngspice, spectre) |
| `switch_settling_time_s` (0.01%) | s | InAmp | **reported** (`run_inamp.py`, python, ngspice, spectre) |

## Unified report file (`opamp_metrics.json`)

Each engine directory merges metrics across benches via ``preserve_metrics_sections``:

```json
{
  "engine": "python",
  "config": { "a0_db": 80, "gbw_hz": 10000000, ... },
  "ac": { "a0_db": { "value": 80, "unit": "dB", "status": "reported", "source": "python_macromodel" }, "peak_db": { ... }, ... },
  "stb": { ... },
  "impedance": { "zin_ohm": { ... }, ... },
  "cmrr_psrr": { "cmrr_db": { ... }, "psrr_db": { ... }, "psrr_hf_db": { ... }, ... },
  "noise": { "en_white_v_per_sqrt_hz": { ... }, "en_flicker_corner_hz": { ... }, ... },
  "large_signal": { "slew_pos_vps": { ... }, "slew_neg_vps": { ... }, "thd_db": { ... }, ... },
  "tia": { "zt_dc_ohm": { ... }, "zt_dc_db": { ... }, "bandwidth_hz": { ... } },
  "gm": { "gm_s": { ... }, "rout_ohm": { ... }, "gain_db": { ... }, "bandwidth_hz": { ... } },
  "refbuf": { "zout_dc_ohm": { ... }, "zout_peak_ohm": { ... }, "droop_peak_v": { ... }, "settling_time_s": { ... } },
  "inamp": { "gain_dc_db": { ... }, "bandwidth_hz": { ... }, "cmrr_dc_db": { ... }, "integrated_noise_rms_v": { ... }, "switch_settling_time_s": { ... } }
}
```

Markdown reports (generated for `python`, `ngspice`, and `spectre`):

```text
outputs/<engine>/AC_REPORT.md
outputs/<engine>/STB_REPORT.md
outputs/<engine>/NOISE_REPORT.md
outputs/<engine>/PSRR_REPORT.md
outputs/<engine>/AC_COMP_REPORT.md
outputs/<engine>/SLEW_REPORT.md
outputs/<engine>/THD_REPORT.md
outputs/<engine>/TIA_REPORT.md
outputs/<engine>/GM_AC_REPORT.md
outputs/<engine>/REFBUF_REPORT.md
outputs/<engine>/INAMP_REPORT.md
outputs/<engine>/REPORT.md           # index + standalone SVG gallery
outputs/<engine>/opamp_metrics.json
outputs/<engine>/*.csv, *.svg
outputs/<engine>/logs/               # gitignored
```
