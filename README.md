# opamp-model

[![License: CC BY 4.0](https://img.shields.io/badge/License-CC%20BY%204.0-green?logo=creativecommons&logoColor=white)](https://creativecommons.org/licenses/by/4.0/)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-3776ab?logo=python&logoColor=white)](https://www.python.org/downloads/)
[![Version](https://img.shields.io/badge/version-0.3.0-blue?logo=semver&logoColor=white)](CHANGELOG.md)
[![Verilog-A](https://img.shields.io/badge/HDL-Verilog--A-00599C)](#project-layout)
[![Macromodels](https://img.shields.io/badge/models-Op--Amp%20%7C%20TIA%20%7C%20Gm-orange)](#features)
[![Simulators](https://img.shields.io/badge/simulators-Python%20%7C%20ngspice%20%7C%20Spectre-blueviolet)](#multi-engine-workflow)
[![Configurable Op-Amp](https://img.shields.io/badge/opamp-P0%2FP1%2FP2%20enhanced-2ea44f)](docs/README.md#verilog-a-macromodel-enhancements-configurable_opampva)
[![Tests](https://img.shields.io/badge/tests-pytest-0A9EDC?logo=pytest&logoColor=white)](#development)
[![Code Style: Ruff](https://img.shields.io/badge/code%20style-ruff-D7FF64?logo=ruff&logoColor=black)](#development)

**Configurable behavioral macromodels for amplifiers** — voltage op-amps, transimpedance (TIA), and transconductance (Gm) blocks — with one shared equation set across Python, ngspice, and Cadence Spectre.

From a single parameter set you can run AC/STB, noise, CMRR/PSRR, slew, and THD benches; compare engines peer-to-peer (no golden simulator); and ship a typed Python API, Verilog-A shells, and SPICE/Spectre testbenches. Macromodel equations and parity rules are documented in [docs/MODEL.md](docs/MODEL.md).

- **Repository:** [SJTU-YONGFU-RESEARCH-GRP/opamp-model](https://github.com/SJTU-YONGFU-RESEARCH-GRP/opamp-model)
- **License:** CC BY 4.0 ([LICENSE](LICENSE))
- **Engines:** **python** — full macromodel; **ngspice** — AC/STB Bode from netlists; **spectre** — AC/STB via PSF; noise is hybrid on SPICE engines; PSRR and transient benches are Python-backed today — [quick reference](docs/README.md#quick-reference)
- **Planned:** Full ngspice/Spectre noise transfer, expanded TIA/Gm parity ([docs/metrics_catalog.md](docs/metrics_catalog.md))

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
- **Signal-chain co-design optimization:** Jointly optimize `A0`, `GBW`, multi-pole phase margin (`FP2`/`FP3`), `CMRR`/`±PSRR` roll-off, input-referred voltage/current white and flicker noise (`en`/`in`), DC precision (`VOS`/`IB`/`IOS`), slew rate, and output swing directly against ADC noise floors, settling budgets, and power (`IQ`).
- **Datasheet-grounded calibration:** Map real commercial parts (e.g., TI `OPA2227`, ADI `ADA4898-2`) straight into verified Verilog-A instances with quantified extraction uncertainty, fit residuals, and Cadence Spectre parity gates.
- **Multi-engine portability:** Run the same equation set peer-to-peer in Python, open-source ngspice, and Cadence Spectre so early design trade-offs translate cleanly into circuit verification.

## Features

| Area | What is included |
| --- | --- |
| **Models** | Voltage op-amp (`configurable_opamp.va`: 3-pole AC, CMRR/PSRR poles, impedance, DC `VOS`/`IB`/`IQ`, voltage & current noise, anti-windup slew limiting, soft rail clamping, weak `A2`/`A3` THD); TIA/Gm closed-loop Python & Verilog-A macromodels (`run_tia_ac.py`, `run_gm_ac.py`) |
| **Engines** | `python` (closed-form / numerical), `ngspice` (`testbench/ngspice/`, AC `wrdata`), `spectre` (`veriloga/` + `testbench/spectre/`) |
| **Benches** | `run_ac.py`, `run_stb.py`, `run_noise.py`, `run_psrr.py`, `run_slew.py`, `run_thd.py` |
| **Artifacts** | Per-bench `*_REPORT.md`, SVG plots, CSV sweeps, `opamp_metrics.json`, engine-level `REPORT.md` |

No engine is treated as golden: each simulator must produce its own curves and metrics (see [docs/bench_spec.md](docs/bench_spec.md)).

## Requirements

- **Python** 3.10+ (NumPy, Matplotlib, `psf-parser`, PyYAML — installed via `pyproject.toml`)
- **Optional:** [ngspice](https://ngspice.sourceforge.io/) on `PATH` for `testbench/ngspice/` netlists
- **Optional:** Cadence Spectre on `PATH` for `testbench/spectre/` and `veriloga/configurable_opamp.va`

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

Open `outputs/<engine>/REPORT.md` for Markdown reports with embedded SVG figures.

### Run a single bench

Default engine is Python; results go to `outputs/python/` unless `--output-dir` is set.

```bash
python scripts/run_ac.py --output-dir outputs/python
python scripts/run_stb.py --output-dir outputs/python
python scripts/run_noise.py --output-dir outputs/python
python scripts/run_psrr.py --output-dir outputs/python
python scripts/run_slew.py --output-dir outputs/python
python scripts/run_thd.py --output-dir outputs/python
```

Example with ngspice (requires `ngspice` on `PATH`):

```bash
python scripts/run_ac.py --simulator ngspice --output-dir outputs/ngspice
```

Common macromodel overrides (defaults match [docs/golden_metrics.yaml](docs/golden_metrics.yaml)):

```bash
python scripts/run_ac.py --a0-db 80 --gbw-hz 10e6 --cmrr-db 90 --ideal
```

### Run all benches

```bash
./scripts/run_all_simulations.sh --skip-missing
```

Options: `--output-root DIR`, `--skip-missing` (skip ngspice/Spectre when binaries are absent), `--ideal` (linear small-signal only). Transient benches (slew, THD) run on the **python** engine only.

### Engine support (summary)

| Bench | python | ngspice | spectre |
| --- | --- | --- | --- |
| AC / STB | Full | Parsed `wrdata` Bode | PSF Bode (`spectre_psf.py`) |
| Noise | Full | Hybrid: SPICE AC × config | Hybrid: PSF AC × config |
| PSRR | Full | Python macromodel | Python macromodel |
| Slew / THD | Full | Batch: — | Batch: — |
| TIA / Gm AC | Full | Python macromodel | Python macromodel |

See [docs/bench_spec.md](docs/bench_spec.md) for artifacts and netlist paths.

## Python API

```python
from opamp_model import (
    OpampConfig,
    OpampNoiseConfig,
    simulate_ac,
    simulate_stb,
    simulate_cmrr,
    simulate_psrr,
    simulate_noise,
)

cfg = OpampConfig(a0_db=80.0, gbw_hz=10e6)
noise = OpampNoiseConfig()
ac = simulate_ac(cfg, noise)
stb = simulate_stb(cfg, noise)
cmrr = simulate_cmrr(cfg)
psrr = simulate_psrr(cfg)
n = simulate_noise(cfg, noise)
```

Exported symbols are listed in [`src/opamp_model/__init__.py`](src/opamp_model/__init__.py). Configuration dataclasses live in [`src/opamp_model/config.py`](src/opamp_model/config.py).

## Scripts and CLI

| Script | Purpose |
| --- | --- |
| `scripts/install_python.sh` | Create `.venv` and editable install |
| `scripts/run_ac.py` | Open-loop Bode, CMRR curve, impedance plots |
| `scripts/run_stb.py` | Loop gain, GBW, phase margin |
| `scripts/run_noise.py` | Spot and integrated noise |
| `scripts/run_psrr.py` | PSRR vs frequency |
| `scripts/run_slew.py` | Step response and slew rate |
| `scripts/run_thd.py` | THD / harmonics (Python engine) |
| `scripts/run_tia_ac.py` | Transimpedance amplifier (TIA) closed-loop AC |
| `scripts/run_gm_ac.py` | Transconductance (Gm) closed-loop AC |
| `scripts/run_all_simulations.sh` | Batch all benches per engine |
| `scripts/write_engine_report.py` | Aggregate `REPORT.md` for an engine |
| `scripts/compare_engines.py` | Cross-engine spread on `opamp_metrics.json` |
| `scripts/check_independence.sh` | Guard against legacy repo imports |

Shared CLI flags: `--simulator {python,ngspice,spectre}`, `--output-dir`, `--ideal`, and macromodel parameters (`--a0-db`, `--gbw-hz`, `--cmrr-db`, `--psrr-db`, `--psrr-pole-hz`, `--rin-ohm`, `--rout-ohm`, `--loop-beta`, noise args, …). See [`src/opamp_model/cli_helpers.py`](src/opamp_model/cli_helpers.py).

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

`docs/golden_metrics.yaml` holds optional transistor-level reference targets; it is **not** an engine truth file. No engine is golden — temporary Python curve substitution for some spectre/ngspice paths is documented in [docs/MODEL.md](docs/MODEL.md#engine-parity-current).

### Compare engines

After running benches for each engine, check peer spread against compare limits (A0 0.1 dB, GBW 2%, phase margin 2°, integrated noise RMS 2%, slew 2%):

```bash
./scripts/run_all_simulations.sh --skip-missing
python scripts/compare_engines.py --output-root outputs
```

Optional reference column from `docs/golden_metrics.yaml` (not used for pass/fail). Writes `outputs/COMPARE_REPORT.md` with spread, limit, and status columns. Metrics tagged `python_macromodel`, `hybrid_noise_merge`, or `tran_scaffold` show status **n/a** (parity not checked). Exit code is non-zero when spread exceeds tolerance on comparable metrics.

## Simulation results

Results generated with `python3.12` (using `PYTHONPATH=src`) across all benches and macromodels (op-amp, TIA, and Gm) for both **`default`** and **`ideal`** modes. Full reports live under `outputs/{default,ideal}/` (`COMPARE_REPORT.md` and `*/REPORT.md`).

> **Note:** In this environment `psf-parser` is not installed in system `python3.12`, so `spectre` columns are marked `—`. Install `psf-parser>=0.2.1` to include Cadence Spectre PSF comparisons.

### `default` mode (`outputs/default/COMPARE_REPORT.md`)

| Metric | Python | ngspice | Spectre | Ref | Spread | Limit | Status |
| --- | ---: | ---: | :---: | ---: | ---: | ---: | :---: |
| A0 (dB) | 80.00 | 80.00 | — | 80 | `4.29e-8 dB` | `0.1 dB` | ok |
| GBW (Hz) | 10.00 M | 10.00 M | — | 10 M | `5.92e-11%` | `2%` | ok |
| Phase margin (°) | 90.01 | 90.01 | — | 90 | `1.84e-7°` | `2°` | ok |
| CMRR (dB) | 90.00 | 90.00 | — | 90 | `0 dB` | — | — |
| PSRR (dB) | 80.00 | 80.00 | — | 80 | `2.17e-9 dB` | — | n/a |
| Integrated noise RMS (V) | `2.388e-3` | `2.388e-3` | — | — | `7.65e-10%` | `2%` | ok |
| Slew (+) (V/s) | `9.993e6` | `1.000e7` | — | `1e7` | `0.073%` | `2%` | ok |
| Slew (−) (V/s) | `-9.595e6` | `-9.546e6` | — | `-1e7` | `0.508%` | `2%` | ok |
| THD (dB) | -46.02 | -45.18 | — | — | `0.834 dB` | `1 dB` | ok |
| TIA `Zt` DC (Ω) | 99,990 | 99,990 | — | — | `5.25e-7%` | `2%` | ok |
| Gm `gm` DC (S) | 0.001 | 0.001 | — | — | `0%` | `2%` | n/a |
| Gm gain DC (dB) | 60.00 | 60.00 | — | — | `4.29e-11 dB` | — | — |

Additional Python macromodel metrics in `default` mode (`outputs/default/python/opamp_metrics.json`):
- **Impedance:** `zin = 157.2 GΩ`, `zout = 100 Ω`
- **Spot noise (1 kHz):** `en_in = 5.24 nV/√Hz`, `en_out = 37.08 µV/√Hz`
- **Harmonics:** `HD2 = -46.04 dB`, `HD3 = -71.01 dB`
- **TIA / Gm bandwidth:** `TIA BW = 5.54 MHz` (`Zt = 100.00 dBΩ`), `Gm BW = 317.6 kHz` (`Rout = 1 MΩ`)

### `ideal` mode (`outputs/ideal/COMPARE_REPORT.md`)

| Metric | Python | ngspice | Spectre | Ref | Spread | Limit | Status |
| --- | ---: | ---: | :---: | ---: | ---: | ---: | :---: |
| A0 (dB) | 80.00 | 80.00 | — | 80 | `4.29e-8 dB` | `0.1 dB` | ok |
| GBW (Hz) | 10.00 M | 10.00 M | — | 10 M | `5.92e-11%` | `2%` | ok |
| Phase margin (°) | 90.01 | 90.01 | — | 90 | `1.84e-7°` | `2°` | ok |
| CMRR (dB) | 90.00 | 90.00 | — | 90 | `0 dB` | — | — |
| PSRR (dB) | 80.00 | 80.00 | — | 80 | `2.17e-9 dB` | — | n/a |
| Integrated noise RMS (V) | 0 | 0 | — | — | — | `2%` | — |
| Slew (+) (V/s) | `4.865e7` | `4.701e7` | — | `1e7` | `3.417%` | `2%` | FAIL |
| Slew (−) (V/s) | `-1.890e7` | `-1.831e7` | — | `-1e7` | `3.191%` | `2%` | FAIL |
| THD (dB) | — | — | — | — | — | `1 dB` | n/a |
| TIA `Zt` DC (Ω) | 99,990 | 99,990 | — | — | `5.25e-7%` | `2%` | ok |
| Gm `gm` DC (S) | 0.001 | 0.001 | — | — | `0%` | `2%` | n/a |
| Gm gain DC (dB) | 60.00 | 60.00 | — | — | `4.29e-11 dB` | — | — |

> In `ideal` mode, slew limiting is disabled, so the measured step edge reflects the finite transient timestep/BW; the ~3.2–3.4% Python vs ngspice spread exceeds the 2% limit set for slew-limited runs.

### Key simulation plots (`default` mode)

#### Open-Loop Gain (`AC`)

![Open-Loop Gain](outputs/default/python/ac_bode.svg)

#### Open-Loop Phase (`AC`)

![Open-Loop Phase](outputs/default/python/ac_bode_phase.svg)

#### Loop-Gain Magnitude (`STB`)

![Loop-Gain Magnitude](outputs/default/python/stb_bode.svg)

#### Loop-Gain Phase (`STB`)

![Loop-Gain Phase](outputs/default/python/stb_bode_phase.svg)

#### Common-Mode Gain (`ACM`)

![ACM](outputs/default/python/cmrr.svg)

#### CMRR Rejection

![CMRR](outputs/default/python/cmrr_rejection.svg)

#### PSRR

![PSRR](outputs/default/python/psrr.svg)

#### Output Noise Spectrum

![Noise Spectrum](outputs/default/python/noise_spectrum.svg)

#### Input-Referred White / Flicker Noise Breakdown

![Input Noise Breakdown](outputs/default/python/noise_breakdown.svg)

#### Output-Referred White / Flicker Noise Breakdown

![Output Noise Breakdown](outputs/default/python/noise_breakdown_out.svg)

#### Step Response / Slew

![Slew Response](outputs/default/python/slew.svg)

#### THD Harmonic Spectrum

![THD Spectrum](outputs/default/python/thd_spectrum.svg)

#### TIA Transimpedance Magnitude (`|Zt|`)

![TIA Zt Magnitude](outputs/default/python/tia_zt.svg)

#### TIA Transimpedance Phase

![TIA Zt Phase](outputs/default/python/tia_zt_phase.svg)

#### Gm Closed-Loop Gain

![Gm Gain](outputs/default/python/gm_ac_bode.svg)

#### Gm Closed-Loop Phase

![Gm Phase](outputs/default/python/gm_ac_bode_phase.svg)

## Metrics and outputs

Each engine directory under `outputs/<engine>/` accumulates metrics across benches:

| File | Content |
| --- | --- |
| `opamp_metrics.json` | Merged scalars: `ac`, `stb`, `impedance`, `cmrr_psrr`, `noise`, `large_signal` |
| `AC_REPORT.md`, `STB_REPORT.md`, `NOISE_REPORT.md`, `PSRR_REPORT.md` | Per-bench Markdown + figures |
| `SLEW_REPORT.md`, `THD_REPORT.md` | Transient benches (**python** only) |
| `REPORT.md` | Index of bench reports and SVG gallery |
| `*.csv`, `*.svg` | e.g. `ac_bode`, `stb_bode`, `cmrr`, `impedance`, `psrr`, `noise_spectrum`, `slew`, `thd_*` |
| `logs/` | Simulation logs, rendered netlists, Verilog-A copies |

Default frequency sweep: 1 Hz–100 MHz, 10 points per decade ([docs/bench_spec.md](docs/bench_spec.md)).

## Project layout

```text
opamp-model/
├── LICENSE
├── pyproject.toml
├── docs/
│   ├── README.md            # Documentation index + engine quick reference
│   ├── MODEL.md             # Equations, impedance/noise, engine parity
│   ├── bench_spec.md        # Benches, outputs, netlists
│   ├── metrics_catalog.md   # Metric names and status
│   └── golden_metrics.yaml  # Optional reference targets
├── veriloga/
│   ├── configurable_opamp.va # Enhanced P0/P1/P2 voltage op-amp macromodel
│   ├── configurable_tia.va   # Transimpedance amplifier macromodel
│   └── configurable_gm.va    # Transconductance amplifier macromodel
├── src/opamp_model/         # Python package
├── testbench/
│   ├── ngspice/             # SPICE netlists
│   └── spectre/             # Spectre decks
├── scripts/                 # Install, benches, batch runner
├── tests/                   # pytest suite
└── outputs/                 # Generated reports, SVGs, and JSON metrics (sim caches ignored)
```

## Documentation

| Document | Purpose |
| --- | --- |
| [docs/README.md](docs/README.md) | Documentation index and [engine quick reference](docs/README.md#quick-reference) |
| [docs/MODEL.md](docs/MODEL.md) | Macromodel equations, impedance/noise/large-signal, [engine parity](docs/MODEL.md#engine-parity-current) |
| [docs/bench_spec.md](docs/bench_spec.md) | Bench definitions, per-engine support, outputs, netlists |
| [docs/metrics_catalog.md](docs/metrics_catalog.md) | Metric names, units, status (`reported` / `scaffold` / `planned`) |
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

Tests live under `tests/` (AC, STB, noise, CM/PS, transient, engines, independence, reporting).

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
