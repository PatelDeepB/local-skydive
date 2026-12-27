"""Command-line interface for Local Skydive."""

from __future__ import annotations

from rich.console import Console
from rich.table import Table
import typer

from local_skydive.config import load_settings
from local_skydive.models import LocalSkydiveError, PlannedAction
from local_skydive.ollama_client import OllamaClient
from local_skydive.router import DesktopRouter
from local_skydive.uia_bridge import capture_foreground_ui, format_controls_for_prompt
from local_skydive.windows_actions import discover_start_menu_apps

app = typer.Typer(name="local-skydive", help="Fast, free, text-first Windows desktop agent.")
console = Console()


def _prompt_confirm(action: PlannedAction) -> bool:
    return typer.confirm(f"Confirm action ({action.kind.value}: {action.reason})?")


@app.command("run")
def run_command(
    command: str = typer.Argument(..., help="Natural-language desktop command."),
    dry_run: bool = typer.Option(False, "--dry-run", help="Plan the action without executing it."),
) -> None:
    """Route and run a single command across Tier 1 -> Tier 2 -> Tier 3."""
    settings = load_settings()
    router = DesktopRouter(settings)
    try:
        result = router.handle(command, dry_run=dry_run, confirm=_prompt_confirm)
    except LocalSkydiveError as exc:
        console.print(f"[red]Blocked/Error:[/red] {exc}")
        raise typer.Exit(code=1) from exc

    console.print(
        f"[green]{result.tier.value}[/green] | {result.action.kind.value} | "
        f"{result.latency_ms} ms | llm_calls={result.llm_calls} ({result.model_used}) | {result.message}"
    )


@app.command("uia")
def inspect_uia(max_controls: int = typer.Option(40, help="Max controls to inspect.")) -> None:
    """Print accessible controls from the active foreground window."""
    snapshot = capture_foreground_ui(max_controls=max_controls)
    console.print(f"[cyan]Captured {len(snapshot.controls)} controls in {snapshot.capture_ms} ms[/cyan]")
    console.print(format_controls_for_prompt(snapshot))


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


@app.command("hud")
def launch_hud(
    host: str = typer.Option("127.0.0.1", help="Loopback bind host."),
    port: int = typer.Option(8765, help="Local port for the HUD web UI."),
    open_browser: bool = typer.Option(True, "--open/--no-open", help="Open the HUD in your default browser."),
) -> None:
    """Start the local loopback HUD server with voice and dry-run controls."""
    import threading
    import webbrowser
    import uvicorn
    from local_skydive.server import create_app

    url = f"http://{host}:{port}"
    console.print(f"[green]Starting Local Skydive HUD at {url}[/green]")
    if open_browser:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    uvicorn.run(create_app(load_settings()), host=host, port=port, log_level="warning")


@app.command("doctor")
def doctor() -> None:
    """Print active settings, Ollama status, and installed models."""
    settings = load_settings()
    ollama = OllamaClient(settings.ollama_base_url)
    reachable = ollama.is_reachable()
    models = ollama.list_models() if reachable else []

    table = Table(title="Local Skydive Configuration")
    table.add_column("Setting", style="cyan")
    table.add_column("Value")
    table.add_row("Text model (Tier 2)", settings.text_model)
    table.add_row("Vision model (Tier 3)", settings.vision_model)
    table.add_row("Vision crop max edge", f"{settings.vision_max_edge_px} px (JPEG q{settings.vision_jpeg_quality})")
    table.add_row("Ollama reachable", f"{reachable} ({settings.ollama_base_url})")
    table.add_row("Model pulled", str(settings.text_model in models))
    table.add_row("Free-only guardrail", str(settings.free_only_guardrail))
    table.add_row("Gemini free fallback", "Configured" if settings.gemini_api_key else "Not set (100% offline)")
    table.add_row("Opensky llama-server", settings.llama_server_path or "Not found")
    console.print(table)


if __name__ == "__main__":
    app()
