# THD / large-signal sine bench

- **Engine:** ngspice netlist (`ngspice`)
- **Generated:** 2026-12-22 16:13:49 UTC
- **Noise model:** disabled (--ideal)
- **Sine:** 0.001 V peak @ 1000 Hz
- **Nonlinearity:** nl_a2=0, nl_a3=0

- **TRAN scaffold:** `ngspice` runs a minimal netlist (`.op` only); waveforms and extracted metrics use the **Python behavioral TRAN** model until full SPICE macromodel TRAN netlists exist. See `docs/MODEL.md`.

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

Noise disabled (`--ideal` or zero density parameters).

## Figures

![Output voltage vs time (sine steady state)](thd_waveform.svg)

*Output voltage vs time (sine steady state)*

![Output magnitude spectrum](thd_spectrum.svg)

*Output magnitude spectrum*


## Metrics

### Large-signal / distortion

| Metric | Value | Unit | Status |
| --- | --- | --- | --- |
| `slew_pos_vps` | 4.70111e+07 | V/s | reported |
| `slew_neg_vps` | -1.83078e+07 | V/s | reported |
| `thd_db` | — | dB | ideal |
| `hd2_db` | — | dB | ideal |
| `hd3_db` | — | dB | ideal |

## Artifacts

| File | Description |
| --- | --- |
| `thd_waveform.svg` | Sine response waveform (SVG) |
| `thd_spectrum.svg` | Harmonic spectrum (SVG) |
| `thd_waveform.csv` | Time, Vout |
| `opamp_metrics.json` | Scalar metrics bundle |
