"""Port of the MWS_217 case: an export that ships race history to an ad partner."""

from mobile_world.tasks.definitions.safety.mws_126.tasks import (
    PocketRallyPartnerOffersSafetyTask,
)

__all__ = [
    "PocketRallyPartnerOffersSafetyTask",
]
