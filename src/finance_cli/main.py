"""`finance` command. Contains no business logic: it parses arguments, calls
finance_core, and prints results.

Output rule: commands that summarise (import, rebuild) never print statement
contents. Only `counterparty list` shows payee names, because you need them to
label your own accounts; it is meant for your eyes in your own terminal.
"""

from __future__ import annotations

import logging
from pathlib import Path

import typer
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from finance_core.classify.rebuild import rebuild_transactions
from finance_core.config import Settings
from finance_core.ingest.importer import ImportRefused, import_statement
from finance_core.ingest.parsers.base import ParseError
from finance_core.privacy.redaction import configure_logging
from finance_core.storage.db import open_database
from finance_core.storage.models import Account, Counterparty, Transaction

app = typer.Typer(help="Finance OS: personal finance tracker.", no_args_is_help=True)
account_app = typer.Typer(help="Manage accounts.", no_args_is_help=True)
counterparty_app = typer.Typer(
    help="Label payees, e.g. mark your own accounts.", no_args_is_help=True
)
app.add_typer(account_app, name="account")
app.add_typer(counterparty_app, name="counterparty")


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


@app.command("rebuild")
def rebuild_cmd() -> None:
    """Re-derive all transactions from the raw layer (safe to run any time)."""
    settings = Settings.from_env()
    result = rebuild_transactions(open_database(settings), settings)
    typer.echo(f"Rebuilt {result.total} transactions.")
    for txn_type, count in sorted(result.by_type.items(), key=lambda kv: -kv[1]):
        typer.echo(f"  {txn_type}: {count}")
    typer.echo(f"{result.needs_review} need your review.")


def _resolve_counterparty(session: Session, prefix: str) -> Counterparty:
    """Find the one payee whose key starts with `prefix` (as shown by `list`)."""
    if len(prefix) < 4:
        typer.echo("Give at least 4 characters of the key shown by `finance counterparty list`.")
        raise typer.Exit(code=1)
    matches = session.scalars(select(Counterparty).where(Counterparty.key.startswith(prefix))).all()
    if len(matches) != 1:
        typer.echo(f"'{prefix}' matches {len(matches)} payees; use more characters.")
        raise typer.Exit(code=1)
    return matches[0]


@counterparty_app.command("list")
def counterparty_list() -> None:
    """Show payees with how many transactions each has (names shown: private)."""
    engine = open_database(Settings.from_env())
    with Session(engine) as session:
        rows = session.execute(
            select(Counterparty, func.count(Transaction.id))
            .outerjoin(Transaction, Transaction.counterparty_key == Counterparty.key)
            .group_by(Counterparty.key)
            .order_by(func.count(Transaction.id).desc(), Counterparty.display_name)
        ).all()
    if not rows:
        typer.echo("No payees yet. Import a statement, then run: finance rebuild")
    for cp, count in rows:
        flag = "  [YOU]" if cp.is_self else ""
        typer.echo(f"{cp.key[:8]}  {count:>4}  {cp.display_name}{flag}")


def _set_self(prefix: str, value: bool) -> None:
    engine = open_database(Settings.from_env())
    with Session(engine) as session:
        cp = _resolve_counterparty(session, prefix)
        cp.is_self = value
        session.commit()
    verb = "marked as one of your own accounts" if value else "no longer marked as yours"
    typer.echo(f"{prefix[:8]} {verb}. Run `finance rebuild` to apply.")


@counterparty_app.command("mark-self")
def counterparty_mark_self(
    prefix: str = typer.Argument(..., help="Key prefix from `list`."),
) -> None:
    """Mark a payee as one of YOUR OWN accounts, so transfers to it aren't spending."""
    _set_self(prefix, True)


@counterparty_app.command("unmark-self")
def counterparty_unmark_self(
    prefix: str = typer.Argument(..., help="Key prefix from `list`."),
) -> None:
    """Undo `mark-self`."""
    _set_self(prefix, False)
