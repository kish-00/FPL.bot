"""ML package for FPL.bot — player performance and price prediction."""

from fplbot.ml.inference import ModelManager, get_model_manager
from fplbot.ml.models import MinutesModel, PriceChangeModel, XPModel
from fplbot.ml.training import train_all_models

__all__ = [
    "XPModel",
    "MinutesModel",
    "PriceChangeModel",
    "ModelManager",
    "get_model_manager",
    "train_all_models",
]
