"""Everything the hub knows about Git. It reads committed content and never pushes or merges."""

from __future__ import annotations

import contextlib
import re
import subprocess
import tempfile
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path


# Git on Windows changes line ends by default; what we write must arrive byte for byte.
EXACT = ("-c", "core.autocrlf=false")


class GitError(RuntimeError):
    """Git refused; the message says what to do."""


@dataclass(frozen=True)
class Version:
    """One committed state of one file."""

    commit: str
    at: str
    path: str


class GitRepo:
    def __init__(self, path: Path | str) -> None:
        self.path = Path(path).expanduser().resolve()
        self._root = ""
        self._known: dict[str, list[Version]] = {}
        if not self.path.is_dir():
            raise GitError(f"{self.path} is not a folder")
        self.path = Path(self._git("rev-parse", "--show-toplevel").strip())

    def _git(self, *words: str, data: str | None = None, at: Path | None = None) -> str:
        # core.hooksPath and fsmonitor are cleared: a repository must not run code because it was read.
        command = ["git", "-c", "core.fsmonitor=", "-c", "core.quotePath=false", "-C", str(at or self.path), *words]
        # Never our own input: it may carry MCP, and on Windows a program that shares it can wait for ever.
        done = subprocess.run(command, input=(data or "").encode(), capture_output=True, check=False)
        if done.returncode:
            raise GitError(done.stderr.decode(errors="replace").strip() or f"git {' '.join(words[:3])} failed")
        return done.stdout.decode(errors="replace")

    def root_commit(self) -> str:
        """The first commit of the main line; the same in every full clone."""
        if self._root:
            return self._root
        if self._git("rev-parse", "--is-shallow-repository").strip() == "true":
            raise GitError(
                "this clone is shallow, so its first commit is not the real one: run `git fetch --unshallow`"
            )
        self._root = self._git("rev-list", "--first-parent", "--max-parents=0", "HEAD").split()[-1]
        return self._root

    def origin(self) -> str:
        """The address of the shared copy, in one form for https and ssh; empty when there is none."""
        done = self._git("config", "--default", "", "--get", "remote.origin.url").strip()
        if re.match(r"[A-Za-z]:[\\/]", done):
            # A folder on Windows, in the form that Path gives it.
            done = str(Path(done))
        elif not done.startswith("/"):
            done = re.sub(r"^(?:\w+://)?(?:[^@/]+@)?", "", done).replace(":", "/")
        return done.removesuffix("/").removesuffix(".git")

    def is_copy_of(self, other: GitRepo) -> bool:
        """Two folders of one repository, and not a repository that grew out of another one."""
        if (
            self.path == other.path
            or self.origin() in (str(other.path), other.origin() or "-")
            or other.origin() == str(self.path)
        ):
            return True
        if self.origin() and other.origin():
            return False
        return self._holds(other.head()) or other._holds(self.head())

    def _holds(self, commit: str) -> bool:
        with contextlib.suppress(GitError):
            self._git("merge-base", "--is-ancestor", commit, "HEAD")
            return True
        return False

    def head(self) -> str:
        return self._git("rev-parse", "HEAD").strip()

    def branch(self) -> str:
        return self._git("rev-parse", "--abbrev-ref", "HEAD").strip()

    def is_clean(self) -> bool:
        return not self._git("status", "--porcelain").strip()

    def files(self, commit: str = "HEAD") -> list[str]:
        """Regular tracked files; links and submodules point elsewhere and are left out."""
        rows = self._git("ls-tree", "-r", "-z", commit).split("\0")
        return [row.split("\t", 1)[1] for row in rows if row.startswith("100")]

    def read(self, paths: Iterable[str], commit: str = "HEAD") -> dict[str, str]:
        """Many files with one process. A file that is not UTF-8 is left out."""
        return self._read_objects({path: f"{commit}:{path}" for path in paths})

    def _read_objects(self, wanted: dict[str, str]) -> dict[str, str]:
        if not wanted:
            return {}
        if any("\n" in name for name in wanted.values()):
            raise GitError("a file name with a line break is not supported")
        command = ["git", "-C", str(self.path), "cat-file", "--batch"]
        done = subprocess.run(
            command, input="\n".join(wanted.values()).encode() + b"\n", capture_output=True, check=True
        )
        out, at, texts = done.stdout, 0, {}
        for key in wanted:
            end = out.index(b"\n", at)
            head = out[at:end].split(b" ")
            at = end + 1
            if head[-1] == b"missing":
                continue
            size = int(head[-1])
            with contextlib.suppress(UnicodeDecodeError):
                texts[key] = out[at : at + size].decode("utf-8")
            at += size + 1
        return texts

    def _versions(self, path: str) -> list[Version]:
        if path not in self._known:
            self._known[path] = self._read_versions(path)
        return self._known[path]

    def _read_versions(self, path: str) -> list[Version]:
        """Newest first. A move without a change is followed; a copy is where a new file begins."""
        words = (
            "log",
            "--first-parent",
            "--diff-merges=first-parent",
            "--follow",
            "-M100%",
            "--format=%x01%H%x09%cI",
            "--name-status",
        )
        versions = []
        for block in self._git(*words, "--", path).split("\x01")[1:]:
            top, *rows = [row for row in block.split("\n") if row]
            commit, at = top.split("\t")
            for row in rows:
                kind, *names = row.split("\t")
                if kind != "D":
                    versions.append(Version(commit, at, names[-1]))
                if kind.startswith("C"):
                    return versions
        return versions

    def history(self, path: str) -> list[Version]:
        """Oldest first, along the main line."""
        return self._versions(path)[::-1]

    def first_path(self, path: str) -> str:
        """Where the file was born, before any move."""
        versions = self._versions(path)
        return versions[-1].path if versions else path

    def contents(self, versions: list[Version]) -> list[str]:
        wanted = {str(n): f"{v.commit}:{v.path}" for n, v in enumerate(versions)}
        texts = self._read_objects(wanted)
        return [texts[key] for key in wanted if key in texts]

    def changed_since(self, commit: str) -> list[str]:
        """Files that differ between a known commit and the last one."""
        rows = self._git("diff", "--name-only", "-z", "--no-renames", commit, "HEAD")
        return [name for name in rows.split("\0") if name]

    def _write(self, folder: Path, files: dict[str, str]) -> None:
        for name, text in files.items():
            target = (folder / name).resolve()
            if not target.is_relative_to(folder.resolve()) or ".git" in Path(name).parts:
                raise GitError(f"{name} is outside the repository")
            target.parent.mkdir(parents=True, exist_ok=True)
            # newline="" keeps the line ends of the text as they are.
            target.write_text(text, encoding="utf-8", newline="")

    def _commit(self, folder: Path, files: dict[str, str], message: str) -> str:
        self._write(folder, files)
        self._git(*EXACT, "add", "--", *files, at=folder)
        self._git(*EXACT, "commit", "-q", "-m", message, "--", *files, at=folder)
        return self._git("rev-parse", "HEAD", at=folder).strip()

    @staticmethod
    def _branch(topic: str) -> str:
        return "adr-hub/" + re.sub(r"[^a-z0-9-]+", "-", topic.lower()).strip("-")

    def pending(self, topic: str) -> str | None:
        """Our branch, while it holds work that the current branch does not have yet."""
        branch = self._branch(topic)
        if not self._git("branch", "--list", branch).strip():
            return None
        return branch if int(self._git("rev-list", "--count", f"HEAD..{branch}")) else None

    def commit_on_branch(self, topic: str, files: dict[str, str], message: str) -> tuple[str, str]:
        """Commit on `adr-hub/<topic>` through a separate worktree. The person's folder is not touched."""
        branch = self._branch(topic)
        # A branch that was merged starts again from here; one with open work continues.
        start = [branch] if self.pending(topic) else ["-B", branch]
        with tempfile.TemporaryDirectory(prefix="adr-hub-") as holder:
            folder = str(Path(holder) / "tree")
            words = [folder, *start] if len(start) == 1 else [*start, folder, "HEAD"]
            self._git(*EXACT, "worktree", "add", "-q", *words)
            try:
                return branch, self._commit(Path(folder), files, message)
            finally:
                self._git("worktree", "remove", "--force", folder)

    def commit_direct(self, files: dict[str, str], message: str) -> tuple[str, str]:
        if not self.is_clean():
            raise GitError("the working folder has changes; commit or stash them, or use the `branch` mode")
        return self.branch(), self._commit(self.path, files, message)
