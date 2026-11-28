"""`finance` command. Contains no business logic: it parses arguments, calls
finance_core, and prints results. Output never includes statement contents.
"""

from __future__ import annotations

import logging
from pathlib import Path

import typer
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from finance_core.config import Settings
from finance_core.ingest.importer import ImportRefused, import_statement
from finance_core.ingest.parsers.base import ParseError
from finance_core.privacy.redaction import configure_logging
from finance_core.storage.db import open_database
from finance_core.storage.models import Account

app = typer.Typer(help="Finance OS: personal finance tracker.", no_args_is_help=True)
account_app = typer.Typer(help="Manage accounts.", no_args_is_help=True)
app.add_typer(account_app, name="account")


@app.callback()
def _main() -> None:
    configure_logging()  # every log line from here on is redacted
    logging.getLogger("alembic").setLevel(logging.WARNING)  # hide routine migration chatter


@account_app.command("add")
def account_add(
    label: str = typer.Argument(..., help="Your own name for the account, e.g. 'main'."),
    bank: str = typer.Option(..., "--bank", help="Bank name, e.g. 'AU'."),
    account_type: str = typer.Option("savings", "--type", help="savings, wallet, cash..."),
) -> None:
    engine = open_database(Settings.from_env())
    try:
        with Session(engine) as session:
            session.add(Account(label=label, bank=bank, account_type=account_type))
            session.commit()
    except IntegrityError:
        typer.echo(f"An account labelled '{label}' already exists.")
        raise typer.Exit(code=1) from None
    typer.echo(f"Added account '{label}'.")


@account_app.command("list")
def account_list() -> None:
    engine = open_database(Settings.from_env())
    with Session(engine) as session:
        accounts = session.scalars(select(Account).order_by(Account.id)).all()
    if not accounts:
        typer.echo("No accounts yet. Add one with: finance account add <label> --bank <bank>")
    for acc in accounts:
        typer.echo(f"{acc.label}  ({acc.bank}, {acc.account_type})")


@app.command("import")
def import_cmd(
    file: Path = typer.Argument(..., exists=True, dir_okay=False, readable=True),
    account: str = typer.Option(..., "--account", help="Account label to import into."),
    dry_run: bool = typer.Option(False, "--dry-run", help="Show what would happen; write nothing."),
) -> None:
    settings = Settings.from_env()
    engine = open_database(settings)
    try:
        result = import_statement(engine, settings, file, account, dry_run=dry_run)
    except ParseError as exc:
        typer.echo(f"Could not read the statement: {exc}")
        raise typer.Exit(code=1) from None
    except ImportRefused as exc:
        typer.echo("Import refused. Nothing was written.")
        for problem in exc.problems[:20]:
            typer.echo(f"  {problem}")
        raise typer.Exit(code=1) from None

    if result.status == "already_imported":
        typer.echo(f"This exact file was already imported (batch #{result.batch_id}). No changes.")
    elif result.status == "dry_run":
        typer.echo(
            f"Dry run: would add {result.inserted} new rows and skip {result.duplicates} "
            "duplicates. Nothing was written."
        )
    else:
        typer.echo(
            f"Imported {result.inserted} new rows, skipped {result.duplicates} duplicates "
            f"(batch #{result.batch_id})."
        )
