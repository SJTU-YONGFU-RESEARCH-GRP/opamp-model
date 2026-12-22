# AC compensation / gain peaking

- **Engine:** Cadence Spectre (`spectre`)
- **Generated:** 2026-12-22 17:58:37 UTC
- **Metric:** `peak_db` — max excess gain over ideal single-pole rolloff in [0.1×GBW, 1e+01×GBW]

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

## Summary

| Quantity | Value |
| --- | --- |
| GBW | 9.98901e+06 Hz |
| Peak excess | 0.009574 dB |
| Peak frequency | 1e+06 Hz |

## Figures

![Open-loop Bode with GBW and peaking markers](ac_comp.svg)

*Open-loop Bode with GBW and peaking markers*


## Metrics

### AC / open-loop (incl. peaking)

| Metric | Value | Unit | Status |
| --- | --- | --- | --- |
| `a0_db` | 80.0001 | dB | reported |
| `gbw_hz` | 10.0002 M | Hz | reported |
| `phase_margin_deg` | 90.0057 | deg | reported |
| `gain_margin_db` | — | dB | reported |
| `peak_db` | 0.00957389 | dB | reported |
| `peak_freq_hz` | 1 M | Hz | reported |


## Artifacts

| File | Description |
| --- | --- |
| `ac_comp.svg` | Peaking Bode plot (SVG) |
| `ac_bode.csv` | Open-loop Bode (from AC sim) |
| `opamp_metrics.json` | Scalar metrics bundle |
