from fastapi import FastAPI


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

    return application


app = create_app()
