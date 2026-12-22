"""FPL.bot — Fantasy Premier League optimization bot.

A toolkit for analyzing FPL player/team data and solving squad selection
problems using sasoptpy and the CBC solver.
"""

__version__ = "0.1.0"

from .config import FPLConfig
from .data import get_merged_data, fetch_bootstrap

__all__ = ["FPLConfig", "get_merged_data", "fetch_bootstrap", "__version__"]
