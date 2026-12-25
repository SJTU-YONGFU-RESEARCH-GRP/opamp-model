# Reference Buffer bench (Zout + SAR kickback)

- **Engine:** Python behavioral model (`python`)

## Macromodel parameters

| Parameter | Value | Unit |
| --- | --- | --- |
| Vref | 2.5 | V |
| A0 | 80 | dB |
| GBW | 1e+07 | Hz |
| Rout (open-loop) | 50 | Ω |
| Cload | 1e-07 | F |
| ESR | 1 | Ω |
| Q_kick | 2e-11 | C |
| t_kick | 2e-08 | s |
| SAR resolution | 16 | bit (0.5 LSB = 1.907e-05 V) |

## Metrics

| Metric | Value | Unit |
| --- | --- | --- |
| `zout_dc_ohm` | 0.0049995 | Ω |
| `zout_peak_ohm` | 6.32542 | Ω |
| `zout_peak_freq_hz` | 501187 | Hz |
| `peaking_db` | 16.19 | dB |
| `droop_peak_v` | 0.0011396 | V |
| `settling_time_s` | 2.81453e-06 | s |
| `lsb_error_band_v` | 1.90735e-05 | V |

## Figures

![Closed-loop Zout(f)](refbuf_zout.svg)

![SAR Kickback Recovery](refbuf_kickback.svg)

## Artifacts

| File | Description |
| --- | --- |
| `refbuf_zout.csv` | Frequency, |Zout|, Zout (dBΩ), phase |
| `refbuf_kickback.csv` | Time, Vout, Ikick, error |
| `refbuf_zout.svg` | Closed-loop Zout(f) with inductive peak |
| `refbuf_kickback.svg` | SAR kickback droop & N-bit recovery |
