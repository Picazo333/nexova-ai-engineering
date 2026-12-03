"""Process start hook for this repository.

Prefect 3.8 passes ``min_items`` to ``fastapi.params.Body``. The API pins
FastAPI 0.162, which removed that argument. A Prefect flow starts a local API
in a subprocess, so the adjustment has to run at interpreter startup, before
that subprocess imports Prefect. The pipeline does not call the Prefect server
routes that send those keywords.
"""

try:
    from data.pipelines.fastapi_compat import allow_legacy_body_constraints

    allow_legacy_body_constraints()
except Exception:
    pass
