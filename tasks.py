"""Run every task of this repository with nothing but Python: `python tasks.py up`.

What it does: creates a private environment on first use, then runs the task you name.
Who calls it: a person, the Makefile and the CI; all three run the same commands.
What it returns: the exit code of the command, so a failure stops the CI.

    python tasks.py test -> environment() -> .venv + requirements.lock -> pytest
"""

# Lets annotations use modern syntax on every supported version.
from __future__ import annotations

# hashlib tells whether the list of packages changed since the last install.
import hashlib

# os says which system this is, because Windows uses other folder names.
import os

# shutil removes folders in the clean task.
import shutil

# subprocess runs the tools as separate programs.
import subprocess

# sys gives the arguments and the exit code.
import sys

# venv creates the private environment with no extra tool.
import venv

# Paths work the same on all systems.
from pathlib import Path

# Every path starts at the repository, wherever the command is typed.
ROOT = Path(__file__).resolve().parent
# Packages are installed here, never in the Python of the system.
VENV = ROOT / ".venv"
# The exact versions, with hashes, that were tested.
LOCK = ROOT / "requirements.lock"
# Python inside the environment; Windows keeps it in another folder.
PYTHON = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")

# Each task is a list of commands; each command is a list of words for that Python.
TASKS: dict[str, list[list[str]]] = {
    # Create keys and sample decisions on first use, then serve the page.
    "up": [["-m", "adr_hub", "serve"]],
    # Give one person a new key: python tasks.py key bia approver.
    "key": [["-m", "adr_hub", "key"]],
    # Recalculate the chain of hashes over the history.
    "verify": [["-m", "adr_hub", "verify"]],
    # All tests, without the network.
    "test": [["-m", "pytest", "-q"]],
    # Run the study from start to end and write the results file.
    "demo": [["-m", "adr_hub.demo"]],
    # Redraw the figures and the page from the results file.
    "docs": [["tools/build_docs.py"]],
    # Style, format, types and explanations, in that order from fast to slow.
    "lint": [
        # Ruff finds common mistakes.
        ["-m", "ruff", "check", "."],
        # One format for everybody.
        ["-m", "ruff", "format", "--check", "."],
        # Wrong types are found before the code runs.
        ["-m", "mypy"],
        # Every line needs an explanation.
        ["tools/explain.py"],
    ],
}
# Folders that can be created again; var/ is not here, because it holds the decisions.
REBUILT = [".venv", ".pytest_cache", ".ruff_cache", ".mypy_cache"]


# The environment is created once and updated only when the lock file changes.
def environment() -> None:
    """Create the private environment, or do nothing when it is up to date."""
    # A supported version is checked first, with a clear message.
    if sys.version_info < (3, 12):
        # Exit with words, because a syntax error would confuse a newcomer.
        sys.exit("Python 3.12 or newer is needed: https://www.python.org/downloads/")
    # The fingerprint changes when any version or hash changes.
    wanted = hashlib.sha256(LOCK.read_bytes()).hexdigest()
    # The fingerprint of the last install is kept inside the environment.
    stamp = VENV / "installed.txt"
    # Same fingerprint: nothing to do, and the task starts at once.
    if stamp.is_file() and stamp.read_text(encoding="utf-8") == wanted:
        # Leave early to save time.
        return
    # The first run needs the network and takes the longest.
    print("Preparing the environment. This happens only once.", flush=True)
    # clear=True repairs an environment that was half created.
    venv.create(VENV, with_pip=True, clear=True)
    # Hashes make sure that the packages are the ones that were tested.
    install = [str(PYTHON), "-m", "pip", "install", "--quiet", "--disable-pip-version-check"]
    # The locked packages come first.
    subprocess.run([*install, "--require-hashes", "-r", str(LOCK)], cwd=ROOT, check=True)
    # The project itself is linked, so edits work without a new install.
    subprocess.run([*install, "--no-deps", "--no-build-isolation", "-e", "."], cwd=ROOT, check=True)
    # Written last: a failed install leaves no stamp and is tried again.
    stamp.write_text(wanted, encoding="utf-8")


# Only folders from the list are deleted, and only inside the repository.
def clean() -> None:
    """Delete everything that the other tasks can create again."""
    # Go through the fixed list.
    for name in REBUILT:
        # A missing folder is not an error.
        shutil.rmtree(ROOT / name, ignore_errors=True)


# The entry point for people, Makefile and CI.
def main(arguments: list[str]) -> int:
    """Run one task and return its exit code."""
    # The first word is the task; the rest goes to the last command.
    name, extra = (arguments[0], arguments[1:]) if arguments else ("", [])
    # Clean must work even when the environment is broken.
    if name == "clean":
        # Delete the folders.
        clean()
        # Zero tells the shell that it worked.
        return 0
    # An unknown name gets help, not a stack trace.
    if name not in TASKS:
        # The list is built from the table, so it is always right.
        print(f"Usage: python tasks.py [{' | '.join([*TASKS, 'clean'])}]")
        # Two is the usual code for a wrong command.
        return 2
    # Make sure that the packages are there.
    environment()
    # Copy the commands, because the last one may get more words.
    commands = [list(command) for command in TASKS[name]]
    # For example: python tasks.py test -k retry.
    commands[-1].extend(extra)
    # Run in order.
    for command in commands:
        # The private Python runs the tool.
        code = subprocess.run([str(PYTHON), *command], cwd=ROOT, check=False).returncode
        # Stop at the first failure, so the message is the last thing on the screen.
        if code:
            # The code goes back to the shell or to the CI.
            return code
    # Every command worked, so report success.
    return 0


# Runs only as a script, never on import.
if __name__ == "__main__":
    # Ctrl+C is the normal way to stop a server, so it is not an error.
    try:
        # Pass the words after the file name.
        sys.exit(main(sys.argv[1:]))
    # The server was stopped by the person.
    except KeyboardInterrupt:
        # Leave without a stack trace.
        sys.exit(0)
