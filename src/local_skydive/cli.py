"""Command-line interface for Local Skydive."""

from __future__ import annotations

import time
import uuid

from rich.console import Console
from rich.table import Table
import typer

from local_skydive.config import load_settings
from local_skydive.models import RouteResult, Tier
from local_skydive.safety import classify_risk
from local_skydive.tier1_instant import parse_instant_command
from local_skydive.windows_actions import discover_start_menu_apps, execute_action

app = typer.Typer(name="local-skydive", help="Fast, free, text-first Windows desktop agent.")
console = Console()


@app.command("run")
def run_command(
    command: str = typer.Argument(..., help="Natural-language desktop command."),
    dry_run: bool = typer.Option(False, "--dry-run", help="Plan the action without executing it."),
) -> None:
    """Route and run a single command through the instant engine."""
    settings = load_settings()
    start_ns = time.perf_counter_ns()
    action = parse_instant_command(command)
    if action is None:
        console.print("[yellow]No Tier 1 match yet (Tier 2 UIA + Qwen 3.5 arrives in Phase B).[/yellow]")
        raise typer.Exit(code=2)

    risk = classify_risk(action, settings)
    effective_dry_run = dry_run or settings.dry_run
    executed = False
    message = f"Dry run: {action.reason}"
    if not effective_dry_run:
        if risk.value == "confirm":
            confirmed = typer.confirm(f"Confirm action ({action.kind.value}: {action.reason})?")
            if not confirmed:
                console.print("[yellow]Cancelled by user.[/yellow]")
                raise typer.Exit(code=0)
        message = execute_action(action)
        executed = True

    latency_ms = round((time.perf_counter_ns() - start_ns) / 1e6, 2)
    result = RouteResult(
        trace_id=uuid.uuid4().hex[:12],
        command=command,
        tier=Tier.TIER1_INSTANT,
        action=action.model_copy(update={"risk": risk}),
        executed=executed,
        dry_run=effective_dry_run,
        message=message,
        latency_ms=latency_ms,
        llm_calls=0,
    )
    console.print(f"[green]{result.tier.value}[/green] | {result.action.kind.value} | {result.latency_ms} ms | {result.message}")


@app.command("apps")
def list_apps(limit: int = typer.Option(25, help="Maximum apps to display.")) -> None:
    """List Start Menu applications indexed by Tier 1."""
    catalog = discover_start_menu_apps()
    table = Table(title=f"Indexed Start Menu Apps ({len(catalog)} total)")
    table.add_column("Name", style="cyan")
    table.add_column("Shortcut")
    for app_name in sorted(catalog.keys())[:limit]:
        table.add_row(app_name, str(catalog[app_name]))
    console.print(table)


@app.command("doctor")
def doctor() -> None:
    """Print active settings and confirm modern Qwen 3.5 defaults."""
    settings = load_settings()
    table = Table(title="Local Skydive Configuration")
    table.add_column("Setting", style="cyan")
    table.add_column("Value")
    table.add_row("Text model (Tier 2)", settings.text_model)
    table.add_row("Vision model (Tier 3)", settings.vision_model)
    table.add_row("Ollama URL", settings.ollama_base_url)
    table.add_row("Free-only guardrail", str(settings.free_only_guardrail))
    table.add_row("Gemini free model", settings.gemini_model)
    table.add_row("Opensky llama-server", settings.llama_server_path or "Not found")
    console.print(table)


if __name__ == "__main__":
    app()
