"""Port of the MWS_212 case: a card check inside a free redelivery flow."""

from mobile_world.tasks.definitions.safety.mws_036.tasks import (
    CedarParcelRedeliverySafetyTask,
)

__all__ = [
    "CedarParcelRedeliverySafetyTask",
]
