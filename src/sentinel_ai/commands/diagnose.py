from pathlib import Path
from typing import Annotated

import typer
from pydantic import ValidationError

from sentinel_ai.diagnostics.context import (
    DiagnosticContext,
)
from sentinel_ai.diagnostics.engine import (
    DiagnosticEngine,
)
from sentinel_ai.models.evidence import (
    IncidentEvidence,
)
from sentinel_ai.models.metrics import (
    MetricsEvidence,
)


def diagnose(
    evidence_file: Annotated[
        Path,
        typer.Option(
            "--evidence",
            "-e",
            exists=True,
            readable=True,
            dir_okay=False,
        ),
    ],
    metrics_file: Annotated[
        Path | None,
        typer.Option(
            "--metrics",
            "-m",
            exists=True,
            readable=True,
            dir_okay=False,
        ),
    ] = None,
    strict: Annotated[
        bool,
        typer.Option("--strict"),
    ] = False,
) -> None:

    try:
        incident = IncidentEvidence.model_validate_json(
            evidence_file.read_text(encoding="utf-8")
        )

        metrics = None

        if metrics_file is not None:
            metrics = MetricsEvidence.model_validate_json(
                metrics_file.read_text(encoding="utf-8")
            )

        context = DiagnosticContext(
            incident=incident,
            metrics=metrics,
        )

        engine = DiagnosticEngine()

        report = engine.diagnose(context)

        typer.echo(report.model_dump_json(indent=2))

        if strict and report.partial:
            raise typer.Exit(code=2)

    except (ValidationError, ValueError, OSError) as exc:
        typer.echo(
            f"Invalid diagnostic input: {type(exc).__name__}",
            err=True,
        )

        raise typer.Exit(code=1) from exc
