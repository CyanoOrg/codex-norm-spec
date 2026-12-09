"""Bind the exact proposal to current filesystem and rule state."""

import errno
import fcntl
import hashlib
import os
import secrets
import stat
import time
from contextlib import contextmanager, suppress
from dataclasses import dataclass
from pathlib import Path

from contract import MAX_CONTENT_BYTES, MAX_RECEIPTS, RECEIPT_SECONDS, WRITE_API, ToolError

DIRECTORY_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
PROTECTED_COMPONENTS = {".git", ".codex", ".agents"}


def digest(content):
    return hashlib.sha256(content).hexdigest()


def identity(info):
    return info.st_dev, info.st_ino


def rule_identity(rules):
    return tuple((rule["path"], rule["digest"]) for rule in rules)


def input_path(value):
    if not isinstance(value, str):
        raise ToolError("invalid_arguments", "path must be a workspace-relative string.")
    try:
        encoded = value.encode("utf-8")
    except UnicodeError as error:
        raise ToolError("invalid_target", "Target path must be UTF-8.") from error
    components = value.split("/")
    if (
        len(encoded) > 1024 or "\\" in value
        or any(ord(char) < 32 or ord(char) == 127 for char in value)
        or any(part in {"", ".", ".."} or part.casefold() in PROTECTED_COMPONENTS for part in components)
    ):
        raise ToolError("invalid_target", "Use a regular file path inside the authorized workspace.")
    return components


def input_content(value):
    if not isinstance(value, str):
        raise ToolError("invalid_arguments", "content must be complete UTF-8 file text.")
    try:
        data = value.encode("utf-8")
    except UnicodeError as error:
        raise ToolError("invalid_arguments", "content must be valid UTF-8.") from error
    if len(data) > MAX_CONTENT_BYTES or b"\0" in data:
        raise ToolError("invalid_arguments", "content must be NUL-free and at most 256 KiB.")
    return data


@dataclass(frozen=True)
class FileState:
    key: tuple[int, int]
    mode: int
    group: int
    size: int
    mtime_ns: int
    ctime_ns: int
    digest: str


@dataclass(frozen=True)
class Binding:
    path: str
    proposed: str
    parent: tuple[int, int]
    base: FileState | None
    rules: tuple[tuple[str, str], ...]


@dataclass
class Receipt:
    deadline: float
    binding: Binding | None


def target_state(parent, leaf):
    try:
        info = os.stat(leaf, dir_fd=parent, follow_symlinks=False)
    except FileNotFoundError:
        return None
    if (
        not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
        or info.st_uid != os.geteuid() or info.st_mode & 0o7000
        or info.st_size > MAX_CONTENT_BYTES
    ):
        raise ToolError("invalid_target", "Target must be an ordinary, user-owned UTF-8 file of at most 256 KiB.")

    def signature(info):
        return (
            identity(info), stat.S_IMODE(info.st_mode), info.st_gid, info.st_size,
            info.st_mtime_ns, info.st_ctime_ns,
        )

    fd = os.open(leaf, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
    with os.fdopen(fd, "rb") as stream:
        if signature(os.fstat(fd)) != signature(info):
            raise ToolError("target_changed", "The destination changed while reading it.")
        data = stream.read(MAX_CONTENT_BYTES + 1)
        if len(data) != info.st_size or signature(os.fstat(fd)) != signature(info):
            raise ToolError("target_changed", "The destination changed while reading it.")
    try:
        data.decode("utf-8")
    except UnicodeError as error:
        raise ToolError("invalid_target", "The existing destination must be UTF-8.") from error
    if b"\0" in data:
        raise ToolError("invalid_target", "The existing destination contains a NUL byte.")
    return FileState(*signature(info), digest(data))


class Workspace:
    def __init__(self, configured):
        self.path = None
        self.key = None
        if not configured or not Path(configured).is_absolute():
            return
        try:
            path = Path(configured).resolve(strict=True)
            if path == Path(path.anchor):
                return
            fd = os.open(path, DIRECTORY_FLAGS)
            try:
                self.path = path
                self.key = identity(os.fstat(fd))
            finally:
                os.close(fd)
        except (OSError, ValueError, RuntimeError):
            return

    @contextmanager
    def open(self):
        if self.path is None:
            raise ToolError("workspace_unavailable", "Set CODEX_NORM_WORKSPACE to the authorized absolute workspace.")
        try:
            fd = os.open(self.path, DIRECTORY_FLAGS)
        except OSError as error:
            raise ToolError("workspace_unavailable", "The configured workspace is unavailable.") from error
        try:
            if identity(os.fstat(fd)) != self.key:
                raise ToolError("workspace_unavailable", "The configured workspace was replaced.")
            yield fd
        finally:
            os.close(fd)

    @contextmanager
    def parent(self, root, components):
        fd = os.dup(root)
        try:
            try:
                for component in components:
                    child = os.open(component, DIRECTORY_FLAGS, dir_fd=fd)
                    os.close(fd)
                    fd = child
            except OSError as error:
                raise ToolError("invalid_target", "The target parent is missing or is not an ordinary directory.") from error
            yield fd
        finally:
            os.close(fd)


@contextmanager
def commit_lock(root):
    try:
        fcntl.flock(root, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError as error:
        raise ToolError("write_busy", "Another apply is working in this workspace. Prepare again.") from error
    try:
        yield
    finally:
        fcntl.flock(root, fcntl.LOCK_UN)


def stage_file(parent, content, base):
    name = ".codex-norm-" + secrets.token_hex(16) + ".tmp"
    fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(content)
            stream.flush()
            if base is not None:
                if os.fstat(fd).st_gid != base.group:
                    os.fchown(fd, -1, base.group)
                os.fchmod(fd, base.mode)
            os.fsync(fd)
    except BaseException:
        with suppress(OSError):
            os.unlink(name, dir_fd=parent)
        raise
    return name


class GuardedWrite:
    def __init__(self, workspace, collector):
        self.workspace = workspace
        self.collector = collector
        self.receipts: dict[str, Receipt] = {}

    def call(self, name, request):
        now = time.monotonic()
        self.receipts = {
            token: receipt for token, receipt in self.receipts.items() if receipt.deadline > now
        }
        if not isinstance(request, dict):
            raise ToolError("invalid_arguments", "Provide exactly the advertised tool arguments.")
        if name == "apply":
            token = request.get("receipt")
            record = self.receipts.get(token) if isinstance(token, str) else None
            binding = None
            if record is not None:
                binding, record.binding = record.binding, None
            if set(request) != {"path", "content", "receipt"}:
                raise ToolError("invalid_arguments", "Provide exactly the advertised apply arguments.")
            if record is None:
                raise ToolError("prepare_required", "Prepare this exact write and use its fresh receipt.")
            if binding is None:
                raise ToolError("receipt_used", "This receipt was consumed. Prepare the write again.")
            return self.apply(request["path"], request["content"], binding)

        if set(request) != {"path", "content"}:
            raise ToolError("invalid_arguments", "Provide exactly the advertised prepare arguments.")
        if len(self.receipts) >= MAX_RECEIPTS:
            raise ToolError("receipt_limit", "The receipt window is full. Retry after earlier receipts expire.")
        return self.prepare(request["path"], request["content"])

    def prepare(self, path, content):
        parts = input_path(path)
        proposed = input_content(content)
        scope = "/".join(parts[:-1]) or "."
        with self.workspace.open() as root, self.workspace.parent(root, parts[:-1]) as parent:
            parent_key = identity(os.fstat(parent))
            base = target_state(parent, parts[-1])
            rules = self.collector.collect(self.workspace.path, scope)
            self.check_target(parts, parent, parent_key, base)
        token = "norm_" + secrets.token_hex(24)
        self.receipts[token] = Receipt(
            time.monotonic() + RECEIPT_SECONDS,
            Binding(path, digest(proposed), parent_key, base, rule_identity(rules)),
        )
        return {
            "apiVersion": WRITE_API, "result": "prepared", "path": path,
            "operation": "create" if base is None else "replace",
            "scope": scope, "rules": rules, "expiresInSeconds": RECEIPT_SECONDS,
            "receipt": token,
        }

    def check_target(self, parts, parent, parent_key, base):
        with self.workspace.open() as root, self.workspace.parent(root, parts[:-1]) as current:
            if (
                identity(os.fstat(parent)) != parent_key or identity(os.fstat(current)) != parent_key
                or target_state(parent, parts[-1]) != base
            ):
                raise ToolError("target_changed", "The destination or its parent changed. Prepare again.")

    def apply(self, path, content, binding):
        proposed = input_content(content)
        if path != binding.path or digest(proposed) != binding.proposed:
            raise ToolError("prepared_change_mismatch", "The path or proposed bytes differ from the prepared write.")
        parts = input_path(binding.path)
        scope = "/".join(parts[:-1]) or "."
        leaf = parts[-1]
        with self.workspace.open() as root, commit_lock(root):
            with self.workspace.parent(root, parts[:-1]) as parent:
                self.check_target(parts, parent, binding.parent, binding.base)
                stage = stage_file(parent, proposed, binding.base)
                try:
                    rules = self.collector.collect(self.workspace.path, scope)
                    if rule_identity(rules) != binding.rules:
                        raise ToolError("rules_changed", "Applicable rules changed. Prepare and review them again.")
                    self.check_target(parts, parent, binding.parent, binding.base)
                    if binding.base is None:
                        os.link(stage, leaf, src_dir_fd=parent, dst_dir_fd=parent, follow_symlinks=False)
                    else:
                        os.replace(stage, leaf, src_dir_fd=parent, dst_dir_fd=parent)
                except OSError as error:
                    if error.errno == errno.EEXIST:
                        raise ToolError("target_changed", "The destination was created concurrently.") from error
                    raise
                finally:
                    with suppress(OSError):
                        os.unlink(stage, dir_fd=parent)
        return {
            "apiVersion": WRITE_API, "result": "written", "path": path,
            "operation": "create" if binding.base is None else "replace",
        }
