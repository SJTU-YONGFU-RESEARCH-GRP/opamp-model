"""Cross-engine comparison of ``opamp_metrics.json`` bundles."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

import yaml

from opamp_model.io import package_root
from opamp_model.metrics import PARITY_SKIP_SOURCES, OpampMetricsReport

DEFAULT_ENGINES = ("python", "ngspice", "spectre")
METRICS_JSON_NAME = "opamp_metrics.json"

# Peer-engine spread limits (cross-module / cross-engine check in COMPARE_REPORT.md).
TOLERANCE_A0_DB = 0.1
TOLERANCE_GBW_REL = 0.02
TOLERANCE_PM_DEG = 2.0
TOLERANCE_PEAK_DB = 0.5
TOLERANCE_PSRR_DB = 1.0
TOLERANCE_NOISE_REL = 0.02
TOLERANCE_THD_DB = 1.0
TOLERANCE_MODULE_REL = 0.02  # default 2% between python / ngspice / spectre

SpreadKind = Literal["absolute", "relative", "none"]


@dataclass(frozen=True)
class MetricSpec:
    """One scalar compared across engines."""

    key: str
    label: str
    section: str
    field: str
    unit: str
    spread_kind: SpreadKind
    tolerance: float | None = None  # absolute or relative per spread_kind


COMPARE_METRICS: tuple[MetricSpec, ...] = (
    MetricSpec("a0_db", "A0", "ac", "a0_db", "dB", "absolute", TOLERANCE_A0_DB),
    MetricSpec("gbw_hz", "GBW", "ac", "gbw_hz", "Hz", "relative", TOLERANCE_GBW_REL),
    MetricSpec(
        "peak_db",
        "AC peaking",
        "ac",
        "peak_db",
        "dB",
        "absolute",
        TOLERANCE_PEAK_DB,
    ),
    MetricSpec(
        "phase_margin_deg",
        "Phase margin",
        "stb",
        "phase_margin_deg",
        "deg",
        "absolute",
        TOLERANCE_PM_DEG,
    ),
    MetricSpec("cmrr_db", "CMRR", "cmrr_psrr", "cmrr_db", "dB", "absolute", None),
    MetricSpec("psrr_db", "PSRR", "cmrr_psrr", "psrr_db", "dB", "absolute", TOLERANCE_PSRR_DB),
    MetricSpec(
        "psrr_hf_db",
        "PSRR (HF)",
        "cmrr_psrr",
        "psrr_hf_db",
        "dB",
        "absolute",
        TOLERANCE_PSRR_DB,
    ),
    MetricSpec(
        "integrated_noise_rms_v",
        "Integrated noise RMS",
        "noise",
        "integrated_noise_rms_v",
        "V",
        "relative",
        TOLERANCE_NOISE_REL,
    ),
    MetricSpec(
        "slew_pos_vps",
        "Slew (+)",
        "large_signal",
        "slew_pos_vps",
        "V/s",
        "relative",
        TOLERANCE_MODULE_REL,
    ),
    MetricSpec(
        "slew_neg_vps",
        "Slew (−)",
        "large_signal",
        "slew_neg_vps",
        "V/s",
        "relative",
        TOLERANCE_MODULE_REL,
    ),
    MetricSpec(
        "thd_db",
        "THD",
        "large_signal",
        "thd_db",
        "dB",
        "absolute",
        TOLERANCE_THD_DB,
    ),
    MetricSpec(
        "zt_dc_ohm",
        "TIA Zt (DC)",
        "tia",
        "zt_dc_ohm",
        "ohm",
        "relative",
        TOLERANCE_MODULE_REL,
    ),
    MetricSpec(
        "tia_bandwidth_hz",
        "TIA BW (−3 dB)",
        "tia",
        "bandwidth_hz",
        "Hz",
        "relative",
        TOLERANCE_MODULE_REL,
    ),
    MetricSpec(
        "gm_s",
        "gm (DC)",
        "gm",
        "gm_s",
        "S",
        "relative",
        TOLERANCE_MODULE_REL,
    ),
    MetricSpec(
        "gm_gain_db",
        "Gm gain (DC)",
        "gm",
        "gain_db",
        "dB",
        "absolute",
        None,
    ),
    MetricSpec(
        "gm_bandwidth_hz",
        "Gm BW (−3 dB)",
        "gm",
        "bandwidth_hz",
        "Hz",
        "relative",
        TOLERANCE_MODULE_REL,
    ),
    # Reference Buffer (v0.5.0)
    MetricSpec(
        "refbuf_zout_dc_ohm",
        "RefBuf Zout (DC)",
        "refbuf",
        "zout_dc_ohm",
        "ohm",
        "relative",
        TOLERANCE_MODULE_REL,
    ),
    MetricSpec(
        "refbuf_zout_peak_ohm",
        "RefBuf Zout (peak)",
        "refbuf",
        "zout_peak_ohm",
        "ohm",
        "relative",
        TOLERANCE_MODULE_REL,
    ),
    MetricSpec(
        "refbuf_zout_peak_freq_hz",
        "RefBuf Zout peak f",
        "refbuf",
        "zout_peak_freq_hz",
        "Hz",
        "relative",
        TOLERANCE_MODULE_REL,
    ),
    MetricSpec(
        "refbuf_droop_peak_v",
        "RefBuf kickback droop",
        "refbuf",
        "droop_peak_v",
        "V",
        "relative",
        TOLERANCE_MODULE_REL,
    ),
    MetricSpec(
        "refbuf_settling_time_s",
        "RefBuf settle (16b)",
        "refbuf",
        "settling_time_s",
        "s",
        "relative",
        TOLERANCE_MODULE_REL,
    ),
    # Instrumentation Amplifier / PGA (v0.5.0)
    MetricSpec(
        "inamp_gain_dc_db",
        "InAmp Gain (DC)",
        "inamp",
        "gain_dc_db",
        "dB",
        "absolute",
        TOLERANCE_A0_DB,
    ),
    MetricSpec(
        "inamp_bandwidth_hz",
        "InAmp BW (−3 dB)",
        "inamp",
        "bandwidth_hz",
        "Hz",
        "relative",
        TOLERANCE_MODULE_REL,
    ),
    MetricSpec(
        "inamp_cmrr_dc_db",
        "InAmp CMRR (DC)",
        "inamp",
        "cmrr_dc_db",
        "dB",
        "absolute",
        TOLERANCE_PSRR_DB,
    ),
    MetricSpec(
        "inamp_cmrr_hf_db",
        "InAmp CMRR (HF)",
        "inamp",
        "cmrr_hf_db",
        "dB",
        "absolute",
        TOLERANCE_PSRR_DB,
    ),
    MetricSpec(
        "inamp_noise_rms_v",
        "InAmp Noise RMS",
        "inamp",
        "integrated_noise_rms_v",
        "V",
        "relative",
        TOLERANCE_NOISE_REL,
    ),
    MetricSpec(
        "inamp_switch_settle_s",
        "InAmp gain-switch t",
        "inamp",
        "switch_settling_time_s",
        "s",
        "relative",
        TOLERANCE_MODULE_REL,
    ),
)

# Skip peer tolerance when any engine uses a non-SPICE source for these metrics.
METRIC_SKIP_IF_ANY_SOURCE: dict[str, frozenset[str]] = {
    "slew_pos_vps": frozenset({"tran_scaffold"}),
    "slew_neg_vps": frozenset({"tran_scaffold"}),
    "thd_db": frozenset({"tran_scaffold"}),
    "psrr_db": frozenset({"hybrid_psrr", "OpampConfig"}),
    "psrr_hf_db": frozenset({"hybrid_psrr", "OpampConfig"}),
    "zt_dc_ohm": frozenset({"hybrid_tia_merge"}),
    "tia_bandwidth_hz": frozenset({"hybrid_tia_merge"}),
}

GOLDEN_KEY_MAP: dict[str, str] = {
    "a0_db": "a0_db",
    "gbw_hz": "gbw_hz",
    "phase_margin_deg": "phase_margin_deg",
    "cmrr_db": "cmrr_db",
    "psrr_db": "psrr_db",
}


@dataclass
class MetricRow:
    """Per-metric values and spread across engines."""

    spec: MetricSpec
    engine_values: dict[str, float | None]
    golden_value: float | None
    spread: float | None
    spread_display: str
    within_tolerance: bool | None  # None when not checked or insufficient data
    parity_skipped: bool  # True when all engines share a non-comparable source


@dataclass
class CompareResult:
    """Outcome of a cross-engine comparison."""

    rows: list[MetricRow]
    engines: tuple[str, ...]
    golden_path: Path | None
    passed: bool
    failures: list[str]


def _metric_entry(
    report: OpampMetricsReport | None,
    section: str,
    field: str,
) -> dict[str, Any] | None:
    """Return one metric entry dict from a report section."""
    if report is None:
        return None
    block = report.get(section)  # type: ignore[call-overload]
    if not isinstance(block, dict):
        return None
    entry = block.get(field)
    return entry if isinstance(entry, dict) else None


def _metric_value(report: OpampMetricsReport | None, section: str, field: str) -> float | None:
    """Extract a finite scalar from a metrics report section."""
    entry = _metric_entry(report, section, field)
    if entry is None:
        return None
    raw = entry.get("value")
    if raw is None:
        return None
    try:
        val = float(raw)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(val):
        return None
    return val


def load_engine_metrics(output_root: Path, engine: str) -> OpampMetricsReport | None:
    """Load ``outputs/<engine>/opamp_metrics.json`` if it exists."""
    path = output_root / engine / METRICS_JSON_NAME
    if not path.is_file():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    return OpampMetricsReport(**data)


def load_golden_metrics(path: Path | None) -> dict[str, Any] | None:
    """Load optional reference targets from YAML."""
    if path is None or not path.is_file():
        return None
    with path.open(encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    return data if isinstance(data, dict) else None


def _golden_scalar(golden: dict[str, Any] | None, spec: MetricSpec) -> float | None:
    """Map golden YAML keys to compare-metric units."""
    if golden is None:
        return None
    if spec.key == "slew_pos_vps":
        raw = golden.get("slew_v_per_us")
        return float(raw) * 1.0e6 if raw is not None else None
    if spec.key == "slew_neg_vps":
        raw = golden.get("slew_v_per_us")
        return -float(raw) * 1.0e6 if raw is not None else None
    yaml_key = GOLDEN_KEY_MAP.get(spec.key)
    if yaml_key is None:
        return None
    raw = golden.get(yaml_key)
    if raw is None:
        return None
    return float(raw)


def compute_spread(values: list[float], *, kind: SpreadKind) -> float | None:
    """Return spread across finite engine values (needs at least two)."""
    if len(values) < 2:
        return None
    lo = min(values)
    hi = max(values)
    if kind == "absolute":
        return hi - lo
    if kind == "relative":
        mid = 0.5 * (hi + lo)
        if mid == 0.0:
            return None
        return (hi - lo) / abs(mid)
    return None


def _format_spread(spread: float | None, spec: MetricSpec) -> str:
    if spread is None:
        return "—"
    if spec.spread_kind == "relative":
        return f"{spread * 100:.4g}%"
    if spec.unit == "dB":
        return f"{spread:.4g} dB"
    if spec.unit == "deg":
        return f"{spread:.4g}°"
    return f"{spread:.6g} {spec.unit}"


def _format_value(val: float | None, spec: MetricSpec) -> str:
    if val is None:
        return "—"
    if spec.unit == "Hz" and abs(val) >= 1.0e6:
        return f"{val / 1.0e6:.6g} M"
    if spec.unit == "Hz" and abs(val) >= 1.0e3:
        return f"{val / 1.0e3:.6g} k"
    return f"{val:.6g}"


def _format_tolerance_limit(spec: MetricSpec) -> str:
    """Human-readable peer spread limit for one metric."""
    if spec.tolerance is None:
        return "—"
    if spec.spread_kind == "relative":
        return f"{spec.tolerance * 100:.0g}%"
    if spec.unit == "dB":
        return f"{spec.tolerance:g} dB"
    if spec.unit == "deg":
        return f"{spec.tolerance:g}°"
    return f"{spec.tolerance:g} {spec.unit}"


def _check_tolerance(spread: float | None, spec: MetricSpec) -> bool | None:
    if spec.tolerance is None or spread is None:
        return None
    return spread <= spec.tolerance


def _metric_sources(
    reports: dict[str, OpampMetricsReport],
    engines: tuple[str, ...],
    spec: MetricSpec,
) -> dict[str, str]:
    """Map engine name to metric ``source`` when a finite value is present."""
    sources: dict[str, str] = {}
    for engine in engines:
        report = reports.get(engine)
        entry = _metric_entry(report, spec.section, spec.field)
        if entry is None:
            continue
        raw = entry.get("value")
        if raw is None:
            continue
        try:
            val = float(raw)
        except (TypeError, ValueError):
            continue
        if not math.isfinite(val):
            continue
        source = entry.get("source")
        if isinstance(source, str) and source:
            sources[engine] = source
    return sources


def _should_skip_parity(spec: MetricSpec, sources: dict[str, str]) -> bool:
    """Return True when peer spread should not be pass/fail checked."""
    if not sources:
        return True
    unique = set(sources.values())
    if len(unique) == 1 and unique.pop() in PARITY_SKIP_SOURCES:
        return True
    skip_any = METRIC_SKIP_IF_ANY_SOURCE.get(spec.key)
    if skip_any is not None:
        comparable = [src for src in sources.values() if src not in skip_any]
        if len(comparable) < 2:
            return True
    return False


def _entry_is_nonfinite_reported(entry: dict[str, Any] | None) -> bool:
    """Return True when an entry claims reported/missing status or has a non-finite raw value."""
    if entry is None:
        return False
    status = entry.get("status")
    if status in ("reported", "missing"):
        return True
    raw = entry.get("value")
    if raw is None:
        return False
    try:
        return not math.isfinite(float(raw))
    except (TypeError, ValueError):
        return True


def compare_engines(
    output_root: Path,
    *,
    engines: tuple[str, ...] = DEFAULT_ENGINES,
    golden_path: Path | None = None,
) -> CompareResult:
    """Compare metrics across peer engines under ``output_root``.

    Requires every requested engine's ``opamp_metrics.json`` to exist and every
    checked metric present on any engine to have finite values across all
    requested engines.
    """
    if golden_path is None:
        golden_path = package_root() / "docs" / "golden_metrics.yaml"
    golden = load_golden_metrics(golden_path if golden_path.is_file() else None)

    reports: dict[str, OpampMetricsReport] = {}
    for engine in engines:
        report = load_engine_metrics(output_root, engine)
        if report is not None:
            reports[engine] = report

    rows: list[MetricRow] = []
    failures: list[str] = []

    if not engines:
        failures.append("No engines requested for comparison.")
    missing_engines = [engine for engine in engines if engine not in reports]
    if missing_engines:
        failures.append(
            f"Missing metrics report for requested engine(s): {', '.join(missing_engines)}"
        )

    for spec in COMPARE_METRICS:
        entries: dict[str, dict[str, Any] | None] = {}
        engine_values: dict[str, float | None] = {}
        for engine in engines:
            report = reports.get(engine)
            entries[engine] = _metric_entry(report, spec.section, spec.field)
            engine_values[engine] = _metric_value(report, spec.section, spec.field)

        present_engines = [e for e in engines if engine_values[e] is not None]
        missing_for_spec = [e for e in engines if engine_values[e] is None]
        finite = [float(engine_values[e]) for e in present_engines]
        spread = compute_spread(finite, kind=spec.spread_kind)
        sources = _metric_sources(reports, engines, spec)

        if len(present_engines) == len(engines) and len(engines) > 0:
            parity_skipped = _should_skip_parity(spec, sources)
            within = None if parity_skipped else _check_tolerance(spread, spec)
            if within is False and spec.tolerance is not None:
                limit = (
                    f"{spec.tolerance * 100:.0g}%"
                    if spec.spread_kind == "relative"
                    else f"{spec.tolerance:g} {spec.unit}"
                )
                failures.append(
                    f"{spec.label}: spread {_format_spread(spread, spec)} exceeds limit {limit}"
                )
        elif len(present_engines) > 0:
            if spec.tolerance is not None:
                parity_skipped = False
                within = False
                failures.append(
                    f"{spec.label}: missing or non-finite value for engine(s): "
                    f"{', '.join(missing_for_spec)}"
                )
            else:
                parity_skipped = False
                within = None
        else:
            if spec.tolerance is not None and any(
                _entry_is_nonfinite_reported(entries[e]) for e in engines
            ):
                parity_skipped = False
                within = False
                failures.append(
                    f"{spec.label}: missing or non-finite value across all requested engines"
                )
            else:
                parity_skipped = True
                within = None

        rows.append(
            MetricRow(
                spec=spec,
                engine_values=engine_values,
                golden_value=_golden_scalar(golden, spec),
                spread=spread,
                spread_display=_format_spread(spread, spec),
                within_tolerance=within,
                parity_skipped=parity_skipped,
            )
        )

    if not failures and not any(row.within_tolerance is not None for row in rows):
        failures.append("No comparable tolerance-checked metrics found across requested engines.")

    return CompareResult(
        rows=rows,
        engines=engines,
        golden_path=golden_path if golden is not None else None,
        passed=len(failures) == 0,
        failures=failures,
    )


def _status_label(within_tolerance: bool | None, *, parity_skipped: bool = False) -> str:
    if parity_skipped:
        return "n/a"
    if within_tolerance is None:
        return "—"
    if within_tolerance:
        return "ok"
    return "FAIL"


def format_compare_table(result: CompareResult) -> str:
    """Render a plain-text comparison table."""
    engines = result.engines
    has_golden = any(row.golden_value is not None for row in result.rows)
    header = ["Metric", *engines]
    if has_golden:
        header.append("ref")
    header.extend(["Spread", "Limit", "Status"])
    col_w = [max(len(h), 12) for h in header]

    def pad(cols: list[str]) -> str:
        return "  ".join(s.ljust(col_w[i]) for i, s in enumerate(cols))

    lines = [pad(header), pad(["-" * w for w in col_w])]

    for row in result.rows:
        cols = [row.spec.label]
        for engine in engines:
            cols.append(_format_value(row.engine_values.get(engine), row.spec))
        if has_golden:
            cols.append(_format_value(row.golden_value, row.spec))
        cols.append(row.spread_display)
        cols.append(_format_tolerance_limit(row.spec))
        cols.append(_status_label(row.within_tolerance, parity_skipped=row.parity_skipped))
        lines.append(pad(cols))

    lines.append("")
    skipped = [row.spec.label for row in result.rows if row.parity_skipped]
    if skipped:
        lines.append(
            "Parity skipped (python-only / hybrid / TRAN scaffold): "
            + ", ".join(skipped)
        )
        lines.append("")
    if result.failures:
        lines.append("Tolerance failures:")
        for msg in result.failures:
            lines.append(f"  - {msg}")
    else:
        lines.append(
            "All checked spreads within peer-engine limits "
            f"(default {TOLERANCE_MODULE_REL * 100:.0g}% between modules where applicable)."
        )
    return "\n".join(lines)


def format_compare_markdown(result: CompareResult) -> str:
    """Render a Markdown cross-engine comparison report."""
    engines = result.engines
    has_golden = any(row.golden_value is not None for row in result.rows)
    header = ["Metric", *engines]
    if has_golden:
        header.append("ref")
    header.extend(["Spread", "Limit", "Status"])

    lines = [
        "# Cross-engine comparison",
        "",
        "Peer spread across simulation modules "
        f"(`{'`, `'.join(engines)}`). Relative metrics use a **{TOLERANCE_MODULE_REL * 100:.0g}%** "
        "tolerance between modules unless noted otherwise.",
        "",
        "| " + " | ".join(header) + " |",
        "| " + " | ".join(["---"] * len(header)) + " |",
    ]

    for row in result.rows:
        cols = [row.spec.label]
        for engine in engines:
            cols.append(_format_value(row.engine_values.get(engine), row.spec))
        if has_golden:
            cols.append(_format_value(row.golden_value, row.spec))
        cols.extend(
            [
                row.spread_display,
                _format_tolerance_limit(row.spec),
                _status_label(row.within_tolerance, parity_skipped=row.parity_skipped),
            ]
        )
        lines.append("| " + " | ".join(cols) + " |")

    skipped = [row.spec.label for row in result.rows if row.parity_skipped]
    if skipped:
        lines.extend(
            [
                "",
                "## Parity skipped",
                "",
                "Peer tolerance is not applied when all engines share a "
                "python-only / hybrid / TRAN-scaffold source, or when a metric "
                "is known to use Python substitution on some engines:",
                "",
            ]
        )
        for label in skipped:
            lines.append(f"- {label}")
    lines.extend(["", "## Tolerance limits", ""])
    for spec in COMPARE_METRICS:
        limit = _format_tolerance_limit(spec)
        if limit == "—":
            continue
        lines.append(f"- **{spec.label}:** {limit}")

    lines.append("")
    if result.failures:
        lines.extend(["## Failures", ""])
        for msg in result.failures:
            lines.append(f"- {msg}")
    else:
        lines.append(
            "All checked spreads are within peer-engine limits "
            f"(default {TOLERANCE_MODULE_REL * 100:.0g}% between modules where applicable)."
        )
    lines.append("")
    return "\n".join(lines)


def write_compare_report(output_root: Path, result: CompareResult) -> Path:
    """Write ``COMPARE_REPORT.md`` under ``output_root``."""
    path = output_root / "COMPARE_REPORT.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(format_compare_markdown(result), encoding="utf-8")
    return path
