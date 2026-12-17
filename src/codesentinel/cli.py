"""Command-line interface: ``codesentinel doctor | config | serve | index | review | eval``."""

import sys
from pathlib import Path
from typing import Annotated

import typer
import uvicorn
from rich.console import Console
from rich.table import Table

from codesentinel import __version__
from codesentinel.config import get_settings
from codesentinel.health import run_all_checks

app = typer.Typer(
    help="CodeSentinel: a local-first, multi-agent AI code reviewer.",
    no_args_is_help=True,
    add_completion=False,
)
console = Console()


def _version_callback(value: bool) -> None:
    if value:
        typer.echo(f"codesentinel {__version__}")
        raise typer.Exit()


@app.callback()
def main(
    version: Annotated[
        bool,
        typer.Option("--version", callback=_version_callback, is_eager=True, help="Show version."),
    ] = False,
) -> None:
    """CodeSentinel command-line interface."""


@app.command()
def doctor() -> None:
    """Check that Ollama, the required models and Qdrant are ready."""
    report = run_all_checks(get_settings())

    table = Table(title="CodeSentinel environment check")
    table.add_column("Component", style="bold")
    table.add_column("Status")
    table.add_column("Details")
    for component in report.components:
        status = "[green]OK[/green]" if component.ok else "[red]FAIL[/red]"
        table.add_row(component.name, status, component.detail)
    console.print(table)

    if not report.ok:
        console.print("\n[red]Some checks failed.[/red] See the README troubleshooting section.")
        raise typer.Exit(code=1)
    console.print("\n[green]All good. The environment is ready.[/green]")


@app.command("config")
def show_config() -> None:
    """Print the effective settings (after .env and environment variables are applied)."""
    table = Table(title="Effective settings")
    table.add_column("Setting", style="bold")
    table.add_column("Value")
    for name, value in get_settings().model_dump().items():
        table.add_row(name, str(value))
    console.print(table)


@app.command()
def index(
    path: Annotated[Path, typer.Argument(help="Root of the repository to index.")],
) -> None:
    """Chunk, embed and store a local repository into Qdrant."""
    from codesentinel.indexing import index_repository

    settings = get_settings()
    console.print(f"[bold]Indexing[/bold] {path} …")
    try:
        count = index_repository(path, settings)
    except Exception as exc:  # noqa: BLE001
        console.print(f"[red]Indexing failed:[/red] {exc}")
        raise typer.Exit(code=1) from exc
    console.print(
        f"[green]Done.[/green] {count} chunks stored in "
        f"collection {settings.qdrant_collection!r}."
    )


@app.command()
def review(
    diff_file: Annotated[
        Path | None,
        typer.Argument(help="Path to a diff file. Reads stdin if omitted."),
    ] = None,
    output: Annotated[
        Path | None,
        typer.Option("--output", "-o", help="Write JSON findings to this file."),
    ] = None,
) -> None:
    """Review a git diff and print structured findings."""
    import json

    from codesentinel.agents import review_diff
    from codesentinel.diff import parse_diff

    if diff_file:
        raw = diff_file.read_text(encoding="utf-8", errors="replace")
    else:
        console.print("[dim]Reading diff from stdin…[/dim]")
        raw = sys.stdin.read()

    settings = get_settings()
    file_diffs = parse_diff(raw)
    if not file_diffs:
        console.print("[yellow]No changed files found in diff.[/yellow]")
        raise typer.Exit()

    console.print(f"[bold]Reviewing[/bold] {len(file_diffs)} file(s)…")
    try:
        findings = review_diff(file_diffs, settings)
    except Exception as exc:  # noqa: BLE001
        console.print(f"[red]Review failed:[/red] {exc}")
        raise typer.Exit(code=1) from exc

    json_out = json.dumps(findings, indent=2)
    if output:
        output.write_text(json_out, encoding="utf-8")
        console.print(f"[green]Findings written to {output}[/green]")
    else:
        console.print_json(json_out)
    console.print(f"\n[bold]{len(findings)}[/bold] finding(s) total.")


@app.command()
def eval(
    catalogue: Annotated[
        Path | None,
        typer.Option("--catalogue", "-c", help="Path to a custom bug catalogue JSON."),
    ] = None,
    models: Annotated[
        str,
        typer.Option(
            "--models", "-m",
            help="Comma-separated model names to compare (uses LLM_MODEL if omitted).",
        ),
    ] = "",
    output: Annotated[
        Path | None,
        typer.Option("--output", "-o", help="Write JSON report to this file."),
    ] = None,
) -> None:
    """Run the evaluation harness: inject bugs, measure precision/recall/F1."""
    import json

    from codesentinel.config import Settings
    from codesentinel.evaluation import compare_models, run_evaluation

    settings = get_settings()
    model_list = [m.strip() for m in models.split(",") if m.strip()] or [settings.llm_model]

    reports = []
    for model in model_list:
        console.print(f"[bold]Evaluating model:[/bold] {model} ({len(model_list)} total)")
        # Override llm_model without mutating the cached singleton
        s = Settings(**{**settings.model_dump(), "llm_model": model})
        try:
            report = run_evaluation(s, catalogue_path=catalogue)
        except Exception as exc:  # noqa: BLE001
            console.print(f"[red]Evaluation failed for {model}:[/red] {exc}")
            raise typer.Exit(code=1) from exc
        reports.append(report)

    comparison = compare_models(reports)
    json_out = json.dumps(comparison, indent=2)

    if output:
        output.write_text(json_out, encoding="utf-8")
        console.print(f"[green]Report written to {output}[/green]")
    else:
        console.print_json(json_out)

    # Print a quick summary table
    table = Table(title="Evaluation Results")
    table.add_column("Model", style="bold")
    table.add_column("Precision")
    table.add_column("Recall")
    table.add_column("F1")
    table.add_column("TP")
    table.add_column("FP")
    table.add_column("FN")
    for row in comparison:
        o = row["overall"]
        table.add_row(
            row["model"],
            str(o["precision"]),
            str(o["recall"]),
            str(o["f1"]),
            str(o["tp"]),
            str(o["fp"]),
            str(o["fn"]),
        )
    console.print(table)


@app.command()
def serve(
    host: Annotated[str | None, typer.Option(help="Bind address (default: API_HOST).")] = None,
    port: Annotated[int | None, typer.Option(help="Port (default: API_PORT).")] = None,
    reload: Annotated[bool, typer.Option(help="Auto-reload on code changes (dev only).")] = False,
) -> None:
    """Start the CodeSentinel API server."""
    settings = get_settings()
    uvicorn.run(
        "codesentinel.api.main:create_app",
        factory=True,
        host=host or settings.api_host,
        port=port or settings.api_port,
        reload=reload,
    )
