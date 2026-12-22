# THD / large-signal sine bench

- **Engine:** Python behavioral model (`python`)
- **Generated:** 2026-12-22 17:57:20 UTC
- **Noise model:** enabled
- **Sine:** 0.001 V peak @ 1000 Hz
- **Nonlinearity:** nl_a2=100000, nl_a3=1e+07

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
Input-referred transient noise RMS over the simulated window: **3.515e-06 V** (dashed traces show the noise-free response).

## Figures

![Output voltage vs time (sine steady state)](thd_waveform.svg)

*Output voltage vs time (sine steady state)*

![Output magnitude spectrum](thd_spectrum.svg)

*Output magnitude spectrum*


## Metrics

### Large-signal / distortion

| Metric | Value | Unit | Status |
| --- | --- | --- | --- |
| `slew_pos_vps` | 9.99267e+06 | V/s | reported |
| `slew_neg_vps` | -9.59457e+06 | V/s | reported |
| `thd_db` | -46.0189 | dB | reported |
| `hd2_db` | -46.0355 | dB | reported |
| `hd3_db` | -71.007 | dB | reported |


### Distortion summary

- THD: **-46.02 dB**
- HD2: **-46.04 dB**
- HD3: **-71.01 dB**
- Fundamental magnitude: 10.0083 V

## Artifacts

| File | Description |
| --- | --- |
| `thd_waveform.svg` | Sine response waveform (SVG) |
| `thd_spectrum.svg` | Harmonic spectrum (SVG) |
| `thd_waveform.csv` | Time, Vout |
| `opamp_metrics.json` | Scalar metrics bundle |
