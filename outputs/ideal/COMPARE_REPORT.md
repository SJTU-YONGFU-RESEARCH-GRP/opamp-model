# Cross-engine comparison

Peer spread across simulation modules (`python`, `ngspice`, `spectre`). Relative metrics use a **2%** tolerance between modules unless noted otherwise.

| Metric | python | ngspice | spectre | ref | Spread | Limit | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A0 | 80 | 80 | — | 80 | 4.294e-08 dB | 0.1 dB | ok |
| GBW | 10 M | 10 M | — | 10 M | 5.916e-11% | 2% | ok |
| Phase margin | 90.0057 | 90.0057 | — | 90 | 1.836e-07° | 2° | ok |
| CMRR | 90 | 90 | — | 90 | 0 dB | — | — |
| PSRR | 80.0004 | 80.0004 | — | 80 | 2.174e-09 dB | — | n/a |
| Integrated noise RMS | 0 | 0 | — | — | — | 2% | — |
| Slew (+) | 4.86456e+07 | 4.70111e+07 | — | 1e+07 | 3.417% | 2% | FAIL |
| Slew (−) | -1.89014e+07 | -1.83078e+07 | — | -1e+07 | 3.191% | 2% | FAIL |
| THD | — | — | — | — | — | 1 dB | n/a |
| TIA Zt (DC) | 99990 | 99990 | — | — | 5.253e-07% | 2% | ok |
| gm (DC) | 0.001 | 0.001 | — | — | 0% | 2% | n/a |
| Gm gain (DC) | 60 | 60 | — | — | 4.286e-11 dB | — | — |

## Parity skipped

Peer tolerance is not applied when all engines share a python-only / hybrid / TRAN-scaffold source, or when a metric is known to use Python substitution on some engines:

- PSRR
- THD
- gm (DC)

## Tolerance limits

- **A0:** 0.1 dB
- **GBW:** 2%
- **Phase margin:** 2°
- **Integrated noise RMS:** 2%
- **Slew (+):** 2%
- **Slew (−):** 2%
- **THD:** 1 dB
- **TIA Zt (DC):** 2%
- **gm (DC):** 2%

## Failures

- Slew (+): spread 3.417% exceeds limit 2%
- Slew (−): spread 3.191% exceeds limit 2%
