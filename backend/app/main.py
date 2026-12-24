from typing import Annotated

from fastapi import Depends, FastAPI

from app.security.authentication import AuthenticatedUser, get_current_user


def create_app() -> FastAPI:
    """Create the BankReady API application."""
    application = FastAPI(
        title="BankReady API",
        description=(
            "API for organising small-business financial records and "
            "preparing evidence-backed readiness information."
        ),
        version="0.1.0",
    )

    @application.get("/healthz", tags=["operations"])
    def health_check() -> dict[str, str]:
        """Report process health; this endpoint does not assert database readiness."""
        return {"status": "ok"}

    @application.get("/auth/me", tags=["authentication"])
    def read_current_user(
        current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    ) -> dict[str, str | None]:
        """Return minimal identity information from a verified Clerk session."""
        return {"subject": current_user.subject, "session_id": current_user.session_id}

    return application


app = create_app()
