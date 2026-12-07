from pathlib import Path
from typing import Annotated

import typer
from pydantic import ValidationError

from sentinel_ai.grounding.errors import (
    GroundingError,
)
from sentinel_ai.grounding.service import (
    GroundedDiagnosisService,
)
from sentinel_ai.llm.config import LLMSettings
from sentinel_ai.llm.factory import build_gateway
from sentinel_ai.models.grounded import (
    InvestigationContext,
)

MAX_CONTEXT_BYTES = 256_000


def grounded_diagnose(
    evidence_file: Annotated[
        Path,
        typer.Option(
            "--file",
            "-f",
            exists=True,
            dir_okay=False,
            readable=True,
        ),
    ],
    strict: Annotated[
        bool,
        typer.Option("--strict"),
    ] = False,
) -> None:

    gateway = None

    try:
        with evidence_file.open("rb") as handle:
            raw = handle.read(MAX_CONTEXT_BYTES + 1)

        if len(raw) > MAX_CONTEXT_BYTES:
            raise ValueError("Evidence file exceeds size limit")

        context = InvestigationContext.model_validate_json(raw)

        settings = LLMSettings.from_env()

        gateway = build_gateway(settings)

        service = GroundedDiagnosisService(gateway)

        result = service.diagnose(context)

        typer.echo(result.model_dump_json(indent=2))

        if strict and result.mode == "deterministic_only":
            raise typer.Exit(code=2)

    except (
        OSError,
        ValueError,
        ValidationError,
        GroundingError,
    ):
        typer.echo(
            "Invalid investigation input or configuration",
            err=True,
        )

        raise typer.Exit(code=1) from None

    finally:
        if gateway is not None:
            gateway.close()
