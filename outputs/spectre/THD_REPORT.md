# THD / large-signal sine bench

- **Engine:** Cadence Spectre (`spectre`)
- **Generated:** 2026-12-22 17:59:01 UTC
- **Noise model:** enabled
- **Sine:** 0.001 V peak @ 1000 Hz
- **Nonlinearity:** nl_a2=100000, nl_a3=1e+07

- **TRAN scaffold:** `spectre` runs a minimal netlist (`.op` only); waveforms and extracted metrics use the **Python behavioral TRAN** model until full SPICE macromodel TRAN netlists exist. See `docs/MODEL.md`.

### Macromodel parameters

| Parameter | Value | Unit |
| --- | --- | --- |
| A0 | 80 | dB |
| GBW (param) | 1e+07 | Hz |
| Rin | 1e+12 | Ω |
| Cin | 1e-12 | F |
| Rout | 100 | Ω |
| Cout | 2e-12 | F |
| CMRR (param) | 90 | dB |
| PSRR (param) | 80 | dB |
| loop β (STB) | 1 | — |

## Transient noise

White input density: **5 nV/√Hz**; flicker @ 1 Hz: **50 nV/√Hz** (ef=1); flicker corner: **100 Hz**; seed=1.
Input-referred transient noise RMS over the simulated window: **3.597e-07 V** (dashed traces show the noise-free response).

## Figures

![Output voltage vs time (sine steady state)](thd_waveform.svg)

*Output voltage vs time (sine steady state)*

![Output magnitude spectrum](thd_spectrum.svg)

*Output magnitude spectrum*


## Metrics

### Large-signal / distortion

| Metric | Value | Unit | Status |
| --- | --- | --- | --- |
| `slew_pos_vps` | 1e+07 | V/s | reported |
| `slew_neg_vps` | -9.47042e+06 | V/s | reported |
| `thd_db` | -46.0512 | dB | reported |
| `hd2_db` | -46.071 | dB | reported |
| `hd3_db` | -70.3682 | dB | reported |


### Distortion summary

- THD: **-46.05 dB**
- HD2: **-46.07 dB**
- HD3: **-70.37 dB**
- Fundamental magnitude: 10.0076 V

## Artifacts

| File | Description |
| --- | --- |
| `thd_waveform.svg` | Sine response waveform (SVG) |
| `thd_spectrum.svg` | Harmonic spectrum (SVG) |
| `thd_waveform.csv` | Time, Vout |
| `opamp_metrics.json` | Scalar metrics bundle |
