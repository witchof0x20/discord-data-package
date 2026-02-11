import importlib
import pkgutil

from .base import Insight

_insights: dict[str, Insight] = {}


def _discover():
    """Auto-discover Insight subclasses in this package."""
    if _insights:
        return
    for info in pkgutil.iter_modules(__path__):
        importlib.import_module(f".{info.name}", __package__)
    for cls in Insight.__subclasses__():
        instance = cls()
        _insights[instance.name] = instance


def list_insights() -> dict[str, Insight]:
    _discover()
    return dict(_insights)


def run_insight(name: str, zip_file):
    _discover()
    _insights[name].run(zip_file)
