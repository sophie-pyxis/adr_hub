"""The command line: serve, key, verify and backup.

What it does: prepares the folder var/ on first use and runs one command.
Who calls it: `python tasks.py up`, or `python -m adr_hub <command>`.
What it returns: 0 when the command worked, 1 with a sentence when it did not.

    serve -> first run? -> keys on the screen + sample decisions -> http://127.0.0.1:8000
    verify -> recalculate every seal -> "intact", or the first broken event
"""

# Reads the words of the command line and writes the help text.
import argparse

# The exit code tells the shell what happened.
import sys

# Paths work the same on all systems.
from pathlib import Path

# The web server.
import uvicorn

# Keys and people.
from .access import AccessBook

# The web application.
from .api import create_app

# The three roles.
from .domain import Role

# Example data for the first run.
from .sample import seed

# The use cases.
from .service import AdrHub

# The file and its checks.
from .store import Store, StoreError, broken_event, head

# One example person per role, enough to try the rule of the second person.
FIRST_PEOPLE = {"ana": Role.AUTHOR, "bia": Role.APPROVER, "caio": Role.READER}


# Every option has a default, so a newcomer types nothing.
def parser() -> argparse.ArgumentParser:
    """Describe the commands and their options."""
    # The first line of this file is also the help text.
    root = argparse.ArgumentParser(prog="adr_hub", description=(__doc__ or "").splitlines()[0])
    # Git ignores var/, so keys and data stay on this computer.
    root.add_argument("--folder", type=Path, default=Path("var"), help="where the data and the key hashes live")
    # One command per run.
    commands = root.add_subparsers(dest="command", required=True)
    # The page and the API.
    serve = commands.add_parser("serve", help="start the page and the API")
    # Another port helps when 8000 is taken.
    serve.add_argument("--port", type=int, default=8000)
    # For real use, without example data.
    serve.add_argument("--empty", action="store_true", help="do not add the sample decisions on the first run")
    # Keys can be replaced at any time, even while the server runs.
    key = commands.add_parser("key", help="give a person a new key; the old one stops working")
    # The name goes into the history.
    key.add_argument("name")
    # argparse lists the valid roles in its error message.
    key.add_argument("role", type=Role, choices=list(Role))
    # The audit takes no options, so it is easy to schedule.
    commands.add_parser("verify", help="recalculate the seals of the whole history")
    # A complete copy while the server runs.
    commands.add_parser("backup", help="write a safe copy of the data").add_argument("target", type=Path)
    # main() uses it, and so do the tests.
    return root


# The order matters: data first, keys last, so a crash never leaves keys without data.
def prepare(folder: Path, empty: bool) -> tuple[Store, AccessBook]:
    """Open the data, and on the first run create the sample and the keys."""
    # 0o700 means that only the owner opens the folder; Windows uses the rights of the parent folder.
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    # The list of people.
    book = AccessBook(folder / "access.json")
    # A new file is one that is not there yet.
    first = not (folder / "adr_hub.db").exists()
    # Create or open the data.
    store = Store(folder / "adr_hub.db")
    # Example decisions only in a new file, never among real ones.
    if first and not empty:
        # The same data as on the static page.
        seed(store)
    # Somebody already has a key.
    if book.exists():
        # Only hashes are stored, so the old keys cannot be shown.
        print("Use the key that you received on the first run, or make a new one: python tasks.py key bia approver")
    # The first run.
    else:
        # The person must know that this is the only time.
        print("Your access keys. They are shown only now; the disk keeps only their hashes.\n")
        # One key per example person.
        for name, role in FIRST_PEOPLE.items():
            # Aligned, so they are easy to copy.
            print(f"  {name:<5} {role:<9} {book.create(name, role)}")
        # An empty line before the messages of the server.
        print()
    # Both are needed by the server.
    return store, book


# One place decides what each command does.
def run(options: argparse.Namespace) -> int:
    """Run one command and return its exit code."""
    # A new key needs the list of people only.
    if options.command == "key":
        # The folder may not exist yet.
        options.folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        # Shown once, as on the first run.
        print(AccessBook(options.folder / "access.json").create(options.name, options.role))
        # The running server accepts it at once.
        return 0
    # The server runs until Ctrl+C.
    if options.command == "serve":
        # Prepare the data and the keys.
        store, book = prepare(options.folder, options.empty)
        # flush shows the address before the server takes the screen.
        print(f"Open http://127.0.0.1:{options.port} and paste a key.", flush=True)
        # 127.0.0.1 means that other computers cannot connect.
        uvicorn.run(create_app(AdrHub(store), book.find), host="127.0.0.1", port=options.port, log_level="warning")
        # A normal end.
        return 0
    # The other commands need existing data, or they would check an empty file and say "intact".
    if not (options.folder / "adr_hub.db").is_file():
        # The caller below prints the sentence.
        raise StoreError(f"there is no data in {options.folder}; run 'python tasks.py up' first")
    # Open the file.
    store = Store(options.folder / "adr_hub.db")
    # Copy the data.
    if options.command == "backup":
        # Safe while the server runs.
        store.backup(options.target)
        # Say where the copy is.
        print(f"Copied to {options.target}")
        # The copy is complete.
        return 0
    # Verify inside one snapshot.
    with store.transaction(write=False) as db:
        # The first fault, or nothing, and the last seal.
        broken, last = broken_event(db), head(db)
    # Somebody changed the file.
    if broken is not None:
        # The number tells where to compare with a backup.
        print(f"The history was changed: event {broken} does not match its seal.")
        # One stops a script or a scheduled check.
        return 1
    # The seal is worth something only when it is kept in another place.
    print(f"The history is intact. Keep this seal somewhere else and compare it next time:\n{last}")
    # Zero means success for the shell.
    return 0


# The border between Python errors and people.
def main(arguments: list[str] | None = None) -> int:
    """Read the command line and run it."""
    # Without arguments argparse reads the real command line.
    options = parser().parse_args(arguments)
    # Known problems become one sentence.
    try:
        # Everything happens here.
        return run(options)
    # A wrong name, a wrong file, or a Python without FTS5.
    except (StoreError, ValueError) as error:
        # Errors go to their own channel, so a script can separate them.
        print(error, file=sys.stderr)
        # One means failure for the shell.
        return 1


# Runs only as a command, never on import.
if __name__ == "__main__":
    # The exit code reaches the shell.
    sys.exit(main())
