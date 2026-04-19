from .registration import router as registration_router
from .profile import router as profile_router
from .menu_callbacks import router as menu_router

__all__ = ["registration_router", "profile_router", "menu_router"]
