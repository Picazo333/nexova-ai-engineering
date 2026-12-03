"""Let Prefect 3.8 import on the FastAPI pinned by services/api.

FastAPI 0.162 removed ``min_items`` and ``max_items`` from ``Body``. Prefect 3.8
still passes them. ``fastapi.params.Body`` stays the original class so
``isinstance(..., params.Body)`` keeps working for file uploads. Only
``fastapi.Body``, which Prefect imports, accepts the old keywords.
"""

from __future__ import annotations


def allow_legacy_body_constraints() -> None:
    import fastapi
    from fastapi import params as fastapi_params

    if getattr(fastapi, "_nexova_legacy_body", False):
        return
    original = fastapi_params.Body

    class Body(original):
        def __init__(self, *args, **kwargs):
            kwargs.pop("min_items", None)
            kwargs.pop("max_items", None)
            super().__init__(*args, **kwargs)

    fastapi.Body = Body
    fastapi._nexova_legacy_body = True
