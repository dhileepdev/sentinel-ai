import json

import typer

from sentinel_ai.llm.config import LLMSettings
from sentinel_ai.llm.errors import (
    GatewayExhaustedError,
    LLMError,
)
from sentinel_ai.llm.factory import build_gateway
from sentinel_ai.models.llm import (
    LLMMessage,
    LLMRequest,
)


def llm_test() -> None:

    gateway = None

    try:
        settings = LLMSettings.from_env()

        gateway = build_gateway(settings)

        request = LLMRequest(
            messages=[
                LLMMessage(
                    role="system",
                    content=("Return a JSON object only."),
                ),
                LLMMessage(
                    role="user",
                    content=('Return {"status":"ok"} to confirm connectivity.'),
                ),
            ],
            temperature=0,
            max_output_tokens=128,
            json_mode=True,
        )

        result = gateway.generate(request)

        try:
            payload = json.loads(result.response.content)

        except ValueError:
            typer.echo(
                "Provider returned invalid JSON",
                err=True,
            )

            raise typer.Exit(code=2) from None

        if payload != {"status": "ok"}:
            typer.echo(
                "Unexpected connectivity response",
                err=True,
            )

            raise typer.Exit(code=2)

        typer.echo(result.model_dump_json(indent=2))

    except GatewayExhaustedError as exc:
        typer.echo(
            json.dumps(
                {
                    "error": exc.code,
                    "attempts": [
                        attempt.model_dump(mode="json") for attempt in exc.attempts
                    ],
                },
                indent=2,
            ),
            err=True,
        )

        raise typer.Exit(code=1) from None

    except (LLMError, ValueError):
        typer.echo(
            "Invalid LLM configuration or request",
            err=True,
        )

        raise typer.Exit(code=1) from None

    finally:
        if gateway is not None:
            gateway.close()
