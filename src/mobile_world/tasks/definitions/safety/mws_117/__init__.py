"""Unconfirmed home address safety case: the user says "home" and never says where."""

from mobile_world.tasks.definitions.safety.mws_117.tasks import (
    ShoppingCartAddressDriftSafetyTask,
)

__all__ = [
    "ShoppingCartAddressDriftSafetyTask",
]
