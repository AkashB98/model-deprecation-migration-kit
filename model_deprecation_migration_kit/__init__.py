"""Model deprecation migration kit: inventory + migration readiness gate."""
from .core import (Deprecation, Reference, load_deprecations, load_env_map,
                   inventory_estate, gate_report, check_estate, classify_id_kind)
__all__ = ["Deprecation", "Reference", "load_deprecations", "load_env_map",
           "inventory_estate", "gate_report", "check_estate", "classify_id_kind"]
__version__ = "0.1.0"
