# opamp-model

[![License: CC BY 4.0](https://img.shields.io/badge/License-CC%20BY%204.0-green?logo=creativecommons&logoColor=white)](https://creativecommons.org/licenses/by/4.0/)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-3776ab?logo=python&logoColor=white)](https://www.python.org/downloads/)
[![Version](https://img.shields.io/badge/version-0.4.0-blue?logo=semver&logoColor=white)](CHANGELOG.md)
[![Verilog-A](https://img.shields.io/badge/HDL-Verilog--A-00599C)](#project-layout)
[![Macromodels](https://img.shields.io/badge/models-Op--Amp%20%7C%20TIA%20%7C%20Gm-orange)](#features)
[![Simulators](https://img.shields.io/badge/simulators-Python%20%7C%20ngspice%20%7C%20Spectre-blueviolet)](#multi-engine-workflow)
[![Configurable Op-Amp](https://img.shields.io/badge/opamp-P0%2FP1%2FP2%20enhanced-2ea44f)](docs/README.md#verilog-a-macromodel-enhancements-configurable_opampva-configurable_tiava-configurable_gmva)
[![Tests](https://img.shields.io/badge/tests-pytest-0A9EDC?logo=pytest&logoColor=white)](#development)
[![Code Style: Ruff](https://img.shields.io/badge/code%20style-ruff-D7FF64?logo=ruff&logoColor=black)](#development)

**Configurable behavioral macromodels for amplifiers** — voltage op-amps, transimpedance (TIA), and transconductance (Gm) blocks — with one shared equation set across Python, ngspice, and Cadence Spectre.

From a single parameter set you can run AC/STB, AC peaking, noise, CMRR/PSRR, slew, THD, TIA, and Gm benches; compare all three engines peer-to-peer (no golden simulator, 14/14 tolerance-checked metrics passing); and ship a typed Python API, Verilog-A macromodels, and SPICE/Spectre testbenches. Macromodel equations and parity rules are documented in [docs/MODEL.md](docs/MODEL.md).

- **Repository:** [SJTU-YONGFU-RESEARCH-GRP/opamp-model](https://github.com/SJTU-YONGFU-RESEARCH-GRP/opamp-model)
- **License:** CC BY 4.0 ([LICENSE](LICENSE))
- **Engines:** **python** — full analytical/numerical macromodel; **ngspice** — native AC/STB/CMRR/PSRR/TRAN/TIA/Gm (`wrdata`) + native thermal `.noise` with config 1/f merge; **spectre** — native Verilog-A AC/STB/CMRR/PSRR/noise/TRAN/TIA/Gm via PSF — [quick reference](docs/README.md#quick-reference)
- **Planned:** Native ngspice 1/f flicker synthesis, standalone `–PSRR` and `Zin`/`Zout` SPICE benches ([docs/metrics_catalog.md](docs/metrics_catalog.md))

## Table of contents

- [Why this model?](#why-this-model)
- [Features](#features)
- [Requirements](#requirements)
- [Installation](#installation)
- [Quick start](#quick-start)
  - [Run a single bench](#run-a-single-bench)
  - [Run all benches](#run-all-benches)
  - [Engine support (summary)](#engine-support-summary)
- [Python API](#python-api)
- [Scripts and CLI](#scripts-and-cli)
- [Multi-engine workflow](#multi-engine-workflow)
- [Simulation results](#simulation-results)
- [Metrics and outputs](#metrics-and-outputs)
- [Project layout](#project-layout)
- [Documentation](#documentation)
- [Development](#development)
- [Independence](#independence)
- [Citation](#citation)
- [License](#license)

## Why this model?

Full transistor-level op-amp netlists are slow to simulate inside multi-block systems and are rarely portable across vendors, PDKs, or open-source tools. **`opamp-model`** provides a compact, datasheet-calibratable macromodel layer for rapid system design and verification:

- **Higher-level system modeling:** Simulate analog front-ends (AFEs), active filters, sensor readouts, transimpedance (`TIA`) and transconductance (`Gm`) stages, and ADC drivers at orders-of-magnitude higher speed than transistor netlists.
- **Signal-chain co-design optimization:** Jointly optimize `A0`, `GBW`, multi-pole phase margin (`FP2`/`FP3`/`FZ`), `CMRR`/`±PSRR` roll-off, input-referred voltage/current white and flicker noise (`en`/`in`), DC precision (`VOS`/`IB`/`IOS`), asymmetric slew rate, output swing/current limit (`ISC`), temperature drift, and power (`IQ`) directly against ADC noise floors and settling budgets.
- **Datasheet-grounded calibration:** Map real commercial parts (e.g., TI `OPA2227`, ADI `ADA4898-2`) straight into verified Verilog-A instances with quantified extraction uncertainty, fit residuals, and Cadence Spectre parity gates.
- **Multi-engine portability:** Run the same equation set peer-to-peer in Python, open-source ngspice, and Cadence Spectre so early design trade-offs translate cleanly into circuit verification.

## Features

| Area | What is included |
| --- | --- |
| **Models** | 43-parameter voltage op-amp (`configurable_opamp.va`: 3-pole + zero AC, CMRR/±PSRR poles, `ZID`/`ZIC`, DC `VOS`/`IB`/`IOS`/`IQ`, voltage & current noise, asymmetric anti-windup slew limiting, soft rail & `ISC` clamping, internal `ROUT`/`COUT`, weak `A2`/`A3` THD, live temp drift); native Python/ngspice/Verilog-A TIA (`configurable_tia.va`) and Gm (`configurable_gm.va`) macromodels |
| **Engines** | `python` (closed-form / numerical), `ngspice` (`testbench/ngspice/*.cir`, `wrdata` + `.noise`), `spectre` (`veriloga/*.va` + `testbench/spectre/*.scs`, PSF) |
| **Benches** | `run_ac.py`, `run_stb.py`, `run_noise.py`, `run_psrr.py`, `run_ac_comp.py`, `run_slew.py`, `run_thd.py`, `run_tia_ac.py`, `run_gm_ac.py` |
| **Artifacts** | Per-bench `*_REPORT.md`, standalone 1-plot-per-image SVGs, CSV sweeps, `opamp_metrics.json`, engine-level `REPORT.md`, cross-engine `COMPARE_REPORT.md` |

No engine is treated as golden: each simulator produces its own curves and metrics (see [docs/bench_spec.md](docs/bench_spec.md)).

## Requirements

- **Python** 3.10+ (NumPy, Matplotlib, `psf-parser`, PyYAML — installed via `pyproject.toml`)
- **Optional:** [ngspice](https://ngspice.sourceforge.io/) on `PATH` for `testbench/ngspice/` netlists
- **Optional:** Cadence Spectre on `PATH` for `testbench/spectre/` and `veriloga/*.va`

## Installation

```bash
cd opamp-model
./scripts/install_python.sh
source .venv/bin/activate
```

Runtime-only install (no pytest/ruff):

```bash
./scripts/install_python.sh --no-dev
```

Editable install without the helper script:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

## Quick start

```bash
pytest
./scripts/check_independence.sh
./scripts/run_all_simulations.sh --skip-missing
```

Open `outputs/<engine>/REPORT.md` for Markdown reports with embedded SVG figures, and `outputs/COMPARE_REPORT.md` for the peer-engine spread summary.

### Run a single bench

Default engine is Python; results go to `outputs/python/` unless `--output-dir` is set.

```bash
python scripts/run_ac.py --output-dir outputs/python
python scripts/run_stb.py --output-dir outputs/python
python scripts/run_noise.py --output-dir outputs/python
python scripts/run_psrr.py --output-dir outputs/python
python scripts/run_ac_comp.py --output-dir outputs/python
python scripts/run_slew.py --output-dir outputs/python
python scripts/run_thd.py --output-dir outputs/python
python scripts/run_tia_ac.py --output-dir outputs/python
python scripts/run_gm_ac.py --output-dir outputs/python
```

Example with ngspice or Spectre:

```bash
python scripts/run_ac.py --simulator ngspice --output-dir outputs/ngspice
python scripts/run_ac.py --simulator spectre --output-dir outputs/spectre
```

Common macromodel overrides (defaults match [docs/golden_metrics.yaml](docs/golden_metrics.yaml)):

```bash
python scripts/run_ac.py --a0-db 80 --gbw-hz 10e6 --fp2-hz 20e6 --fp3-hz 80e6 --cmrr-db 90 --ideal
```

### Run all benches

```bash
./scripts/run_all_simulations.sh --skip-missing
```

Options: `--output-root DIR`, `--skip-missing` (skip ngspice/Spectre when binaries or license are absent), `--ideal` (linear small-signal only). All nine benches — including AC, STB, noise, PSRR, AC comp, TIA, Gm, slew, and THD — run natively on every available engine.

### Engine support (summary)

| Bench | python | ngspice | spectre |
| --- | --- | --- | --- |
| AC / STB / CMRR / AC comp | Full | Native `.cir` (`wrdata`) | Native VA `.scs` (PSF) |
| Noise | Full | Native `.noise` thermal + config 1/f (`ngspice_native_noise_merge`) | Native VA `.noise` PSF (`spectre_noise_psf`) |
| PSRR | Full | Native `psrr.cir` (`ngspice_psrr`) | Native VA `psrr.scs` (`spectre_psrr`) |
| Slew / THD | Full | Native `slew_follower.cir`, `thd_open_loop.cir` (`wrdata`) | Native VA `slew_follower.scs`, `thd_open_loop.scs` (PSF) |
| TIA / Gm AC | Full | Native `run_tia_ac.cir`, `run_gm_ac.cir` (`wrdata`) | Native VA `run_tia_ac.scs`, `run_gm_ac.scs` (PSF) |

See [docs/bench_spec.md](docs/bench_spec.md) for artifacts and netlist paths.

## Python API

```python
from opamp_model import (
    GmConfig,
    OpampConfig,
    OpampNoiseConfig,
    TiaConfig,
    simulate_ac,
    simulate_cmrr,
    simulate_gm_ac,
    simulate_noise,
    simulate_psrr,
    simulate_stb,
    simulate_tia_ac,
)

cfg = OpampConfig(a0_db=80.0, gbw_hz=10e6)
noise = OpampNoiseConfig()
ac = simulate_ac(cfg, noise)
stb = simulate_stb(cfg, noise)
cmrr = simulate_cmrr(cfg)
psrr = simulate_psrr(cfg)
n = simulate_noise(cfg, noise)
tia = simulate_tia_ac(cfg, TiaConfig())
gm = simulate_gm_ac(GmConfig())
```

Exported symbols are listed in [`src/opamp_model/__init__.py`](src/opamp_model/__init__.py). Configuration dataclasses live in [`src/opamp_model/config.py`](src/opamp_model/config.py).

## Scripts and CLI

| Script | Purpose |
| --- | --- |
| `scripts/install_python.sh` | Create `.venv` and editable install |
| `scripts/run_ac.py` | Open-loop Bode, CMRR curve, impedance plots |
| `scripts/run_stb.py` | Loop gain, GBW, phase margin |
| `scripts/run_noise.py` | Spot and integrated noise |
| `scripts/run_psrr.py` | PSRR vs frequency (`psrr_db`, `psrr_hf_db`) |
| `scripts/run_ac_comp.py` | Gain peaking near GBW (`peak_db`, `peak_freq_hz`) |
| `scripts/run_slew.py` | Unity-gain step response and slew rate |
| `scripts/run_thd.py` | Coherent transient THD / HD2 / HD3 |
| `scripts/run_tia_ac.py` | Transimpedance amplifier (TIA) closed-loop AC |
| `scripts/run_gm_ac.py` | Transconductance (Gm) closed-loop AC |
| `scripts/run_all_simulations.sh` | Batch all nine benches across all available engines |
| `scripts/write_engine_report.py` | Aggregate `REPORT.md` for an engine |
| `scripts/compare_engines.py` | Cross-engine spread check on `opamp_metrics.json` |
| `scripts/check_independence.sh` | Guard against legacy repo imports |

Shared CLI flags: `--simulator {python,ngspice,spectre}`, `--output-dir`, `--ideal`, and all 43 macromodel/noise parameters (`--a0-db`, `--gbw-hz`, `--fp2-hz`, `--fp3-hz`, `--fz-hz`, `--cmrr-db`, `--cmrr-pole-hz`, `--psrr-db`, `--psrr-pole-hz`, `--psrr-minus-db`, `--rin-ohm`, `--rcm-ohm`, `--rout-ohm`, `--vos-v`, `--ib-a`, `--ios-a`, `--iq-a`, `--isc-a`, `--enable-internal-rout`, `--enable-temp-drift`, `--loop-beta`, noise args, …). See [`src/opamp_model/cli_helpers.py`](src/opamp_model/cli_helpers.py).

## Multi-engine workflow

```text
  docs/MODEL.md (equations)
        │
        ├── Python (src/opamp_model/)
        ├── ngspice (testbench/ngspice/*.cir)
        └── Spectre (veriloga/*.va + testbench/spectre/*.scs)
        │
        ▼
  scripts/run_*.py  →  outputs/<engine>/
```

`docs/golden_metrics.yaml` holds optional transistor-level reference targets; it is **not** an engine truth file. No engine is golden — see [docs/MODEL.md](docs/MODEL.md#engine-parity-current).

### Compare engines

After running benches for each engine, check peer spread against compare limits (14 checked metrics: A0 `0.1 dB`, GBW `2%`, AC peaking `0.5 dB`, phase margin `2°`, PSRR / PSRR HF `1 dB`, integrated noise RMS `2%`, slew +/− `2%`, THD `1 dB`, TIA Zt & BW `2%`, gm & Gm BW `2%`):

```bash
./scripts/run_all_simulations.sh --skip-missing
python scripts/compare_engines.py --output-root outputs
```

Optional reference column from `docs/golden_metrics.yaml` (not used for pass/fail). Writes `outputs/COMPARE_REPORT.md` with spread, limit, and status columns. Exit code is non-zero when spread exceeds tolerance on any comparable metric.

## Simulation results

Measured three-engine comparison across **Python**, **ngspice**, and **Cadence Spectre** (with `veriloga/configurable_opamp.va`, `configurable_tia.va`, and `configurable_gm.va`) generated by `./scripts/run_all_simulations.sh` and `scripts/compare_engines.py` (`outputs/COMPARE_REPORT.md`). All **14/14** tolerance-checked cross-engine metrics pass within peer limits.

### Three-engine parity table (`outputs/COMPARE_REPORT.md`)

| Metric | Python | ngspice | Spectre | Ref | Spread | Limit | Status |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | :---: |
| A0 (dB) | 80 | 80 | 80.0001 | 80 | `0.0001373 dB` | `0.1 dB` | ok |
| GBW (Hz) | 10 M | 10 M | 10.0002 M | 10 M | `0.001778%` | `2%` | ok |
| AC peaking (dB) | 0.0095591 | 0.00955912 | 0.00957389 | — | `1.479e-05 dB` | `0.5 dB` | ok |
| Phase margin (°) | 90.0057 | 90.0057 | 90.0057 | 90 | `9.139e-06°` | `2°` | ok |
| CMRR (dB) | 90 | 90 | 90.0001 | 90 | `0.0001373 dB` | — | — |
| PSRR (dB) | 79.9996 | 79.9996 | 79.9996 | 80 | `1.086e-08 dB` | `1 dB` | ok |
| PSRR (HF) (dB) | 39.9996 | 39.9996 | 39.9996 | — | `1.129e-08 dB` | `1 dB` | ok |
| Integrated noise RMS (V) | `0.00238848` | `0.00238848` | `0.00238848` | — | `1.209e-05%` | `2%` | ok |
| Slew (+) (V/s) | `9.99109e+06` | `9.99832e+06` | `9.99234e+06` | `1e+07` | `0.07233%` | `2%` | ok |
| Slew (−) (V/s) | `-9.03233e+06` | `-8.98462e+06` | `-8.98464e+06` | `-1e+07` | `0.5296%` | `2%` | ok |
| THD (dB) | -46.0189 | -45.1847 | -46.0669 | — | `0.8822 dB` | `1 dB` | ok |
| TIA Zt (DC) (Ω) | 99990 | 99990 | 99990 | — | `5.253e-07%` | `2%` | ok |
| TIA BW (−3 dB) (Hz) | 5.54231 M | 5.54231 M | 5.54231 M | — | `1.472e-07%` | `2%` | ok |
| gm (DC) (S) | 0.001 | 0.001 | 0.001 | — | `4.935e-10%` | `2%` | ok |
| Gm gain (DC) (dB) | 60 | 60 | 60 | — | `4.286e-11 dB` | — | — |
| Gm BW (−3 dB) (Hz) | 317.566 k | 317.566 k | 317.566 k | — | `1.065e-07%` | `2%` | ok |

Additional scalar highlights (`outputs/python/opamp_metrics.json`):
- **Impedance (1 Hz):** `zin_ohm = 157.2 GΩ`, `zout_ohm = 100 Ω`
- **Spot noise (1 kHz) & corner:** `en_in = 5.24 nV/√Hz`, `en_out = 37.08 µV/√Hz`, `en_flicker_corner_hz = 100 Hz`
- **Harmonics:** `HD2 = -46.04 dB`, `HD3 = -71.01 dB`
- **Per-engine reports:** [`outputs/python/REPORT.md`](outputs/python/REPORT.md), [`outputs/ngspice/REPORT.md`](outputs/ngspice/REPORT.md), [`outputs/spectre/REPORT.md`](outputs/spectre/REPORT.md)

### Key simulation plots

#### Open-Loop Gain (`AC`)

![Open-Loop Gain](outputs/python/ac_bode.svg)

#### Open-Loop Phase (`AC`)

![Open-Loop Phase](outputs/python/ac_bode_phase.svg)

#### Loop-Gain Magnitude (`STB`)

![Loop-Gain Magnitude](outputs/python/stb_bode.svg)

#### Loop-Gain Phase (`STB`)

![Loop-Gain Phase](outputs/python/stb_bode_phase.svg)

#### Common-Mode Gain (`ACM`)

![ACM](outputs/python/cmrr.svg)

#### CMRR Rejection

![CMRR](outputs/python/cmrr_rejection.svg)

#### PSRR

![PSRR](outputs/python/psrr.svg)

#### Output Noise Spectrum

![Noise Spectrum](outputs/python/noise_spectrum.svg)

#### Input-Referred White / Flicker Noise Breakdown

![Input Noise Breakdown](outputs/python/noise_breakdown.svg)

#### Output-Referred White / Flicker Noise Breakdown

![Output Noise Breakdown](outputs/python/noise_breakdown_out.svg)

#### Step Response / Slew

![Slew Response](outputs/python/slew.svg)

#### THD Harmonic Spectrum

![THD Spectrum](outputs/python/thd_spectrum.svg)

#### TIA Transimpedance Magnitude (`|Zt|`)

![TIA Zt Magnitude](outputs/python/tia_zt.svg)

#### TIA Transimpedance Phase

![TIA Zt Phase](outputs/python/tia_zt_phase.svg)

#### Gm Closed-Loop Gain

![Gm Gain](outputs/python/gm_ac_bode.svg)

#### Gm Closed-Loop Phase

![Gm Phase](outputs/python/gm_ac_bode_phase.svg)

## Metrics and outputs

Each engine directory under `outputs/<engine>/` accumulates metrics across benches:

| File | Content |
| --- | --- |
| `opamp_metrics.json` | Merged scalars: `ac`, `stb`, `impedance`, `cmrr_psrr`, `noise`, `large_signal`, `tia`, `gm` |
| `AC_REPORT.md`, `STB_REPORT.md`, `NOISE_REPORT.md`, `PSRR_REPORT.md`, `AC_COMP_REPORT.md` | Small-signal & noise bench reports + SVGs |
| `SLEW_REPORT.md`, `THD_REPORT.md` | Large-signal transient bench reports (all 3 engines) |
| `TIA_REPORT.md`, `GM_AC_REPORT.md` | TIA and Gm AC bench reports (all 3 engines) |
| `REPORT.md` | Index of bench reports and standalone SVG gallery |
| `*.csv`, `*.svg` | Sweep data (gitignored) and standalone SVGs |
| `logs/` | Simulation logs, rendered netlists, Verilog-A copies (gitignored) |

Default frequency sweep: 1 Hz–100 MHz, 10 points per decade ([docs/bench_spec.md](docs/bench_spec.md)).

## Project layout

```text
opamp-model/
├── LICENSE
├── CHANGELOG.md
├── pyproject.toml
├── docs/
│   ├── README.md            # Documentation index + engine quick reference
│   ├── MODEL.md             # Equations, impedance/noise, engine parity
│   ├── bench_spec.md        # Benches, outputs, netlists
│   ├── metrics_catalog.md   # Metric names and status
│   └── golden_metrics.yaml  # Optional reference targets
├── veriloga/
│   ├── configurable_opamp.va # 43-param P0/P1/P2 voltage op-amp macromodel
│   ├── configurable_tia.va   # Inverting TIA macromodel (iin -> inn, Rf||Cf, FP2/FP3/FZ)
│   └── configurable_gm.va    # Transconductance (Gm/OTA) macromodel
├── src/opamp_model/         # Python package
├── testbench/
│   ├── ngspice/             # 9 SPICE netlists
│   └── spectre/             # 10 Spectre decks
├── scripts/                 # Install, benches, batch runner, comparison
├── tests/                   # pytest suite
└── outputs/                 # Generated reports, SVGs, and JSON metrics (sim caches ignored)
```

## Documentation

| Document | Purpose |
| --- | --- |
| [docs/README.md](docs/README.md) | Documentation index and [engine quick reference](docs/README.md#quick-reference) |
| [docs/MODEL.md](docs/MODEL.md) | Macromodel equations, impedance/noise/large-signal, [engine parity](docs/MODEL.md#engine-parity-current) |
| [docs/bench_spec.md](docs/bench_spec.md) | Bench definitions, per-engine support, outputs, netlists |
| [docs/metrics_catalog.md](docs/metrics_catalog.md) | Metric names, units, status (`reported` / `param` / `ideal` / `planned`) |
| [docs/golden_metrics.yaml](docs/golden_metrics.yaml) | Optional transistor-level reference targets |
| [Flicker Noise Analysis on Chopper Amplifier (IEEE Xplore)](https://ieeexplore.ieee.org/document/9462742) | Flicker noise modeling reference (NEWCAS 2021) |
| [testbench/ngspice/README.md](testbench/ngspice/README.md) | ngspice netlist notes |
| [testbench/spectre/README.md](testbench/spectre/README.md) | Spectre deck notes |

## Development

```bash
source .venv/bin/activate
pytest
ruff check src tests scripts
ruff format src tests scripts
```

Tests live under `tests/` (AC, STB, noise, CM/PS, transient, engines, independence, reporting, P1 sync/parity regressions).

## Independence

This package is self-contained: it must not import or reference legacy `adc-model/` or `OPAMP_RAK/` paths. CI-style checks:

```bash
./scripts/check_independence.sh
```

Implementation: [`tests/test_independence.py`](tests/test_independence.py), [`src/opamp_model/independence.py`](src/opamp_model/independence.py).

## Citation

If you use `opamp-model` or its flicker-noise macromodel in your research, please cite our NEWCAS 2021 paper ([IEEE Xplore](https://ieeexplore.ieee.org/document/9462742)):

```bibtex
@inproceedings{zhou2021flicker,
  author    = {Zhou, Ting and Gao, Zhuo and Huang, Jiajie and Lu, Yewangqing and Chen, Mingyi and Li, Yongfu},
  title     = {Flicker Noise Analysis on Chopper Amplifier},
  booktitle = {IEEE International New Circuits and Systems Conference (NEWCAS)},
  year      = {2021},
  doi       = {10.1109/NEWCAS50681.2021.9462742},
}
```

## License

This work is licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). See [LICENSE](LICENSE) for the deed notice.

Copyright (c) 2026 SJTU-YONGFU-RESEARCH-GRP.
