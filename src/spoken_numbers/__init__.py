"""Numbers are hard. Speaking them shouldn't be.

Hedged rounding and spoken-style options for TTS input, on top of voxnorm.
"""

from .core import explain, speak
from .options import Options
from .span import Span

__all__ = ["Options", "Span", "explain", "speak"]
__version__ = "0.0.1"
