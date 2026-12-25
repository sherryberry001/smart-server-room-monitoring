"""Administration från kommandoraden: python -m ssrms.cli <kommando>

Exempel:
  python -m ssrms.cli create-user anna --role admin
  python -m ssrms.cli list-users
  python -m ssrms.cli delete-user anna
  python -m ssrms.cli gen-secret
"""

from __future__ import annotations

import argparse
import getpass
import secrets
import sys
from pathlib import Path

from .auth import ROLES, hash_password, validate_new_credentials
from .config import Settings, load_env_file
from .storage import Storage


def _read_password(from_stdin: bool) -> str:
    if from_stdin:
        return sys.stdin.readline().rstrip("\n")
    first = getpass.getpass("Lösenord: ")
    second = getpass.getpass("Upprepa lösenord: ")
    if first != second:
        raise SystemExit("Lösenorden matchar inte")
    return first


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m ssrms.cli", description="Administration av SSRMS")
    sub = parser.add_subparsers(dest="command", required=True)
    create = sub.add_parser("create-user", help="skapa användare eller byt lösenord och roll")
    create.add_argument("username")
    create.add_argument("--role", choices=sorted(ROLES), default="viewer")
    create.add_argument("--password-stdin", action="store_true", help="läs lösenordet från stdin")
    sub.add_parser("list-users", help="lista användare")
    delete = sub.add_parser("delete-user", help="ta bort användare")
    delete.add_argument("username")
    sub.add_parser("gen-secret", help="skriv ut en ny SSRMS_SECRET_KEY")
    args = parser.parse_args(argv)

    if args.command == "gen-secret":
        print(secrets.token_urlsafe(48))
        return 0

    load_env_file(Path(".env"))
    storage = Storage(Settings.from_env().db_path)
    try:
        if args.command == "create-user":
            password = _read_password(args.password_stdin)
            try:
                validate_new_credentials(args.username, password, args.role)
            except ValueError as exc:
                print(f"Fel: {exc}", file=sys.stderr)
                return 2
            storage.upsert_user(args.username, hash_password(password), args.role)
            storage.audit(None, "user.upsert", f"{args.username} ({args.role}) via cli")
            print(f"Användaren {args.username} sparad med rollen {args.role}")
        elif args.command == "list-users":
            for user in storage.list_users():
                print(f"{user['username']:<24} {user['role']}")
        elif args.command == "delete-user":
            if storage.delete_user(args.username):
                storage.audit(None, "user.delete", f"{args.username} via cli")
                print(f"Användaren {args.username} borttagen")
            else:
                print("Användaren finns inte", file=sys.stderr)
                return 1
    finally:
        storage.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
