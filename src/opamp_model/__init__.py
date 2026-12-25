"""opamp-model: configurable op-amp, TIA, Gm, RefBuf, and InAmp behavioral models."""

from opamp_model.ac import AcMetrics, extract_gbw_phase_margin, plot_bode
from opamp_model.cm_ps import simulate_cmrr, simulate_psrr
from opamp_model.config import (
    BenchSweepConfig,
    GmConfig,
    InAmpConfig,
    OpampConfig,
    OpampNoiseConfig,
    RefBufConfig,
    TiaConfig,
)
from opamp_model.gm import simulate_gm_ac
from opamp_model.inamp import (
    simulate_inamp,
    simulate_inamp_ac,
    simulate_inamp_cmrr,
    simulate_inamp_gain_switch,
    simulate_inamp_noise,
)
from opamp_model.model import simulate_ac, simulate_noise, simulate_stb
from opamp_model.refbuf import (
    simulate_refbuf,
    simulate_refbuf_kickback,
    simulate_refbuf_zout,
)
from opamp_model.tia import simulate_tia_ac

__all__ = [
    "AcMetrics",
    "BenchSweepConfig",
    "GmConfig",
    "InAmpConfig",
    "OpampConfig",
    "OpampNoiseConfig",
    "RefBufConfig",
    "TiaConfig",
    "extract_gbw_phase_margin",
    "plot_bode",
    "simulate_ac",
    "simulate_cmrr",
    "simulate_gm_ac",
    "simulate_inamp",
    "simulate_inamp_ac",
    "simulate_inamp_cmrr",
    "simulate_inamp_gain_switch",
    "simulate_inamp_noise",
    "simulate_noise",
    "simulate_psrr",
    "simulate_refbuf",
    "simulate_refbuf_kickback",
    "simulate_refbuf_zout",
    "simulate_stb",
    "simulate_tia_ac",
]

__version__ = "0.5.0"
