# Cross-engine comparison

Peer spread across simulation modules (`python`, `ngspice`, `spectre`). Relative metrics use a **2%** tolerance between modules unless noted otherwise.

| Metric | python | ngspice | spectre | ref | Spread | Limit | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A0 | 80 | 80 | 80 | 80 | 4.294e-08 dB | 0.1 dB | ok |
| GBW | 10 M | 10 M | 10 M | 10 M | 5.921e-11% | 2% | ok |
| AC peaking | 0.0095591 | 0.00955912 | 0.0095591 | — | 1.522e-08 dB | 0.5 dB | ok |
| Phase margin | 90.0057 | 90.0057 | 90.0057 | 90 | 1.836e-07° | 2° | ok |
| CMRR | 90 | 90 | 90 | 90 | 0 dB | — | — |
| PSRR | 79.9996 | 79.9996 | 79.9996 | 80 | 1.086e-08 dB | 1 dB | ok |
| PSRR (HF) | 39.9996 | 39.9996 | 39.9996 | — | 1.129e-08 dB | 1 dB | ok |
| Integrated noise RMS | 0.00238848 | 0.00238848 | 0.00238848 | — | 1.209e-05% | 2% | ok |
| Slew (+) | 9.99109e+06 | 9.99832e+06 | 9.99234e+06 | 1e+07 | 0.07233% | 2% | ok |
| Slew (−) | -9.03233e+06 | -8.98462e+06 | -8.98464e+06 | -1e+07 | 0.5296% | 2% | ok |
| THD | -46.0189 | -46.0221 | -46.0669 | — | 0.04797 dB | 1 dB | ok |
| TIA Zt (DC) | 99990 | 99990 | 99990 | — | 5.253e-07% | 2% | ok |
| TIA BW (−3 dB) | 5.54231 M | 5.54231 M | 5.54231 M | — | 1.472e-07% | 2% | ok |
| gm (DC) | 0.001 | 0.001 | 0.001 | — | 4.935e-10% | 2% | ok |
| Gm gain (DC) | 60 | 60 | 60 | — | 4.286e-11 dB | — | — |
| Gm BW (−3 dB) | 317.566 k | 317.566 k | 317.566 k | — | 1.065e-07% | 2% | ok |
| RefBuf Zout (DC) | 0.0049995 | 0.0049995 | 0.0049995 | — | 1.824e-07% | 2% | ok |
| RefBuf Zout (peak) | 6.32542 | 6.32542 | 6.32542 | — | 2.713e-07% | 2% | ok |
| RefBuf Zout peak f | 501.187 k | 501.187 k | 501.187 k | — | 7.437e-08% | 2% | ok |
| RefBuf kickback droop | 0.0011396 | 0.00113964 | 0.0011435 | — | 0.3415% | 2% | ok |
| RefBuf settle (16b) | 2.81453e-06 | 2.81458e-06 | 2.8139e-06 | — | 0.02414% | 2% | ok |
| InAmp Gain (DC) | 19.9991 | 19.9991 | 19.9991 | — | 4.554e-08 dB | 0.1 dB | ok |
| InAmp BW (−3 dB) | 960.899 k | 960.899 k | 960.899 k | — | 3.119e-07% | 2% | ok |
| InAmp CMRR (DC) | 99.9991 | 99.9991 | 99.9991 | — | 1.289e-06 dB | 1 dB | ok |
| InAmp CMRR (HF) | 59.9555 | 59.9555 | 59.9555 | — | 1.41e-08 dB | 1 dB | ok |
| InAmp Noise RMS | 0.000219696 | 0.000219696 | 0.000219696 | — | 1.743e-05% | 2% | ok |
| InAmp gain-switch t | 1.46812e-05 | 1.46778e-05 | 1.46762e-05 | — | 0.03366% | 2% | ok |

## Tolerance limits

- **A0:** 0.1 dB
- **GBW:** 2%
- **AC peaking:** 0.5 dB
- **Phase margin:** 2°
- **PSRR:** 1 dB
- **PSRR (HF):** 1 dB
- **Integrated noise RMS:** 2%
- **Slew (+):** 2%
- **Slew (−):** 2%
- **THD:** 1 dB
- **TIA Zt (DC):** 2%
- **TIA BW (−3 dB):** 2%
- **gm (DC):** 2%
- **Gm BW (−3 dB):** 2%
- **RefBuf Zout (DC):** 2%
- **RefBuf Zout (peak):** 2%
- **RefBuf Zout peak f:** 2%
- **RefBuf kickback droop:** 2%
- **RefBuf settle (16b):** 2%
- **InAmp Gain (DC):** 0.1 dB
- **InAmp BW (−3 dB):** 2%
- **InAmp CMRR (DC):** 1 dB
- **InAmp CMRR (HF):** 1 dB
- **InAmp Noise RMS:** 2%
- **InAmp gain-switch t:** 2%

All checked spreads are within peer-engine limits (default 2% between modules where applicable).
