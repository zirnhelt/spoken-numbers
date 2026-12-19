"""Numbers are hard. Speaking them shouldn't be.

Hedged rounding and spoken-style options for TTS input, on top of voxnorm.
"""

from importlib.metadata import PackageNotFoundError, version

from .core import explain, speak
from .options import Options
from .span import Span

__all__ = ["Options", "Span", "explain", "speak"]
try:
    __version__ = version("spoken-numbers")
except PackageNotFoundError:  # running from a source tree without install
    __version__ = "0.0.0"
