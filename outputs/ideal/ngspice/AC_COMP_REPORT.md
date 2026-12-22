# AC compensation / gain peaking

- **Engine:** ngspice netlist (`ngspice`)
- **Generated:** 2026-12-22 16:13:36 UTC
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
| GBW | 5.0009e+06 Hz |
| Peak excess | -0.001584 dB |
| Peak frequency | 501187 Hz |

## Figures

![Open-loop Bode with GBW and peaking markers](ac_comp.svg)

*Open-loop Bode with GBW and peaking markers*


## Metrics

### AC / open-loop (incl. peaking)

| Metric | Value | Unit | Status |
| --- | --- | --- | --- |
| `a0_db` | 80 | dB | reported |
| `gbw_hz` | 10 M | Hz | reported |
| `phase_margin_deg` | 90.0057 | deg | reported |
| `gain_margin_db` | — | dB | reported |
| `peak_db` | -0.00158447 | dB | reported |
| `peak_freq_hz` | 501.187 k | Hz | reported |


## Artifacts

| File | Description |
| --- | --- |
| `ac_comp.svg` | Peaking Bode plot (SVG) |
| `ac_bode.csv` | Open-loop Bode (from AC sim) |
| `opamp_metrics.json` | Scalar metrics bundle |
