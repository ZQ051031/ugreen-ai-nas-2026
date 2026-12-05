"""Compare two explicitly selected Linux media trees without writing to either."""

from __future__ import annotations

import argparse
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass, field
import errno
import hashlib
import json
import os
from pathlib import PurePosixPath
import stat


TITLE = "# Media Handoff Preflight"
METADATA = ("Source", "Delivery", "Outcome")
SECTIONS = ("## Summary", "## Files", "## Issues")
FILE_COLUMNS = ("Path", "Status", "Source bytes", "Delivery bytes",
                "Source SHA-256", "Delivery SHA-256")
ISSUE_COLUMNS = ("Side", "Path", "Code")
STATUSES = ("missing", "extra", "size-mismatch", "hash-mismatch", "verified", "unverified")
EXIT_CODES = {"pass": 0, "differences": 1, "incomplete": 2, "refused": 2}
CHUNK_BYTES = 1024 * 1024
DIR_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
FILE_FLAGS = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK


def fingerprint(info: os.stat_result) -> tuple:
    return (info.st_dev, info.st_ino, info.st_mode, info.st_size,
            info.st_mtime_ns, info.st_ctime_ns)


def error_code(error: OSError, fallback: str) -> str:
    if error.errno in (errno.EACCES, errno.EPERM):
        return "permission-denied"
    return fallback


@contextmanager
def open_directory(parent: int, parts: tuple[str, ...]):
    fd = os.dup(parent)
    try:
        for part in parts:
            child = os.open(part, DIR_FLAGS, dir_fd=fd)
            os.close(fd)
            fd = child
        yield fd
    finally:
        os.close(fd)


@contextmanager
def open_root(parts: tuple[str, ...]):
    fd = os.open("/", DIR_FLAGS)
    try:
        with open_directory(fd, parts) as root:
            yield root
    finally:
        os.close(fd)


@dataclass
class Tree:
    fd: int
    files: dict[tuple[str, ...], os.stat_result] = field(default_factory=dict)
    blocked: dict[tuple[str, ...], str] = field(default_factory=dict)

    def blocks(self, parts: tuple[str, ...]) -> bool:
        return any(parts[:length] in self.blocked for length in range(len(parts) + 1))

    def scan(self) -> None:
        pending = [((), os.fstat(self.fd))]
        while pending:
            parts, expected = pending.pop()
            try:
                with open_directory(self.fd, parts) as fd:
                    if fingerprint(os.fstat(fd)) != fingerprint(expected):
                        self.blocked[parts] = "changed-during-check"
                        continue
                    with os.scandir(fd) as directory:
                        names = sorted(entry.name for entry in directory)
                    for name in names:
                        self.inspect(fd, parts + (name,), pending)
                    if fingerprint(os.fstat(fd)) != fingerprint(expected):
                        self.blocked[parts] = "changed-during-check"
            except OSError as error:
                self.blocked[parts] = error_code(error, "scan-incomplete")

    def inspect(self, fd: int, parts: tuple[str, ...], pending: list) -> None:
        try:
            info = os.stat(parts[-1], dir_fd=fd, follow_symlinks=False)
        except OSError as error:
            self.blocked[parts] = error_code(error, "scan-incomplete")
            return
        if stat.S_ISREG(info.st_mode):
            self.files[parts] = info
        elif stat.S_ISDIR(info.st_mode):
            pending.append((parts, info))
        else:
            self.blocked[parts] = "symlink" if stat.S_ISLNK(info.st_mode) else "special-file"

    def hash_file(self, parts: tuple[str, ...]) -> tuple[str | None, str | None]:
        expected = self.files[parts]
        name = parts[-1]
        try:
            with open_directory(self.fd, parts[:-1]) as parent:
                fd = os.open(name, FILE_FLAGS, dir_fd=parent)
                try:
                    if fingerprint(os.fstat(fd)) != fingerprint(expected):
                        return None, "changed-during-check"
                    digest = hashlib.sha256()
                    length = 0
                    while True:
                        chunk = os.read(fd, CHUNK_BYTES)
                        if not chunk:
                            break
                        digest.update(chunk)
                        length += len(chunk)
                    current = os.stat(name, dir_fd=parent, follow_symlinks=False)
                    if (length != expected.st_size
                            or fingerprint(os.fstat(fd)) != fingerprint(expected)
                            or fingerprint(current) != fingerprint(expected)):
                        return None, "changed-during-check"
                    return digest.hexdigest(), None
                finally:
                    os.close(fd)
        except OSError as error:
            fallback = ("changed-during-check"
                        if error.errno in (errno.ENOENT, errno.ELOOP, errno.ENOTDIR)
                        else "read-failed")
            return None, error_code(error, fallback)


def issue(side: str, parts: tuple[str, ...], code: str) -> dict:
    return {"side": side, "path": "/".join(parts) or ".", "code": code}


def evidence(info: os.stat_result | None) -> dict | None:
    return None if info is None else {"bytes": info.st_size, "sha256": None}


def compare_entry(parts: tuple[str, ...], source: Tree, delivery: Tree,
                  issues: list[dict]) -> dict:
    src = evidence(source.files.get(parts))
    dst = evidence(delivery.files.get(parts))
    if source.blocks(parts) or delivery.blocks(parts):
        status = "unverified"
    elif src is None:
        status = "extra"
    elif dst is None:
        status = "missing"
    elif src["bytes"] != dst["bytes"]:
        status = "size-mismatch"
    else:
        for side, tree, actual in (("source", source, src), ("delivery", delivery, dst)):
            actual["sha256"], failure = tree.hash_file(parts)
            if failure:
                issues.append(issue(side, parts, failure))
        if src["sha256"] is None or dst["sha256"] is None:
            status = "unverified"
        else:
            status = "verified" if src["sha256"] == dst["sha256"] else "hash-mismatch"
    return {"path": "/".join(parts), "status": status, "source": src, "delivery": dst}


def report(source: str, delivery: str, entries: list[dict], issues: list[dict],
           refused: bool = False) -> dict:
    counts = dict.fromkeys(STATUSES, 0)
    for entry in entries:
        counts[entry["status"]] += 1
    if refused:
        outcome = "refused"
    elif issues or counts["unverified"]:
        outcome = "incomplete"
    elif len(entries) != counts["verified"]:
        outcome = "differences"
    else:
        outcome = "pass"
    issues.sort(key=lambda item: (item["path"], item["side"], item["code"]))
    return {"source": source, "delivery": delivery, "outcome": outcome,
            "counts": counts, "entries": entries, "issues": issues}


def compare(source: str, delivery: str) -> dict:
    roots = {}
    issues = []
    for side, raw in (("source", source), ("delivery", delivery)):
        path = PurePosixPath(raw)
        if (not path.is_absolute() or len(path.parts) < 2 or ".." in path.parts
                or "\0" in raw):
            issues.append(issue(side, (), "invalid-root"))
        else:
            roots[side] = path.parts[1:]
    if issues:
        return report(source, delivery, [], issues, refused=True)

    left, right = roots["source"], roots["delivery"]
    shortest = min(len(left), len(right))
    if left[:shortest] == right[:shortest]:
        return report(source, delivery, [], [issue("both", (), "overlapping-roots")], refused=True)

    with ExitStack() as stack:
        trees = {}
        for side, parts in roots.items():
            try:
                trees[side] = Tree(stack.enter_context(open_root(parts)))
            except OSError as error:
                issues.append(issue(side, (), error_code(error, "invalid-root")))
        if issues:
            return report(source, delivery, [], issues, refused=True)

        src, dst = trees["source"], trees["delivery"]
        src_identity = os.fstat(src.fd)
        dst_identity = os.fstat(dst.fd)
        if (src_identity.st_dev, src_identity.st_ino) == (dst_identity.st_dev, dst_identity.st_ino):
            return report(source, delivery, [], [issue("both", (), "overlapping-roots")], refused=True)

        for side, tree in trees.items():
            tree.scan()
            issues.extend(issue(side, parts, code) for parts, code in tree.blocked.items())
        paths = set(src.files) | set(dst.files)
        paths.update(parts for tree in trees.values() for parts, code in tree.blocked.items()
                     if code in ("symlink", "special-file"))
        entries = [compare_entry(parts, src, dst, issues) for parts in sorted(paths, key="/".join)]
    return report("/" + "/".join(left), "/" + "/".join(right), entries, issues)


def markdown_cell(value: object) -> str:
    if value is None:
        return "—"
    text = json.dumps(str(value), ensure_ascii=False)[1:-1]
    unsafe = r"\|`*_[]<>&!~"
    return "".join(f"&#{ord(char)};" if char in unsafe else
                   f"\\u{ord(char):04x}" if 0xD800 <= ord(char) <= 0xDFFF else char
                   for char in text)


def markdown_table(columns: tuple, rows):
    yield "| " + " | ".join(columns) + " |"
    yield "| " + " | ".join("---" for _ in columns) + " |"
    for row in rows:
        yield "| " + " | ".join(markdown_cell(cell) for cell in row) + " |"


def markdown(result: dict) -> str:
    lines = [TITLE, ""]
    lines.extend(f"- {label}: {markdown_cell(result[label.lower()])}" for label in METADATA)
    lines.extend(["", SECTIONS[0], ""])
    lines.extend(f"- {status}: {result['counts'][status]}" for status in STATUSES)
    lines.extend(["", SECTIONS[1], ""])
    file_rows = ((entry["path"], entry["status"],
                  (entry["source"] or {}).get("bytes"), (entry["delivery"] or {}).get("bytes"),
                  (entry["source"] or {}).get("sha256"), (entry["delivery"] or {}).get("sha256"))
                 for entry in result["entries"])
    lines.extend(markdown_table(FILE_COLUMNS, file_rows))
    lines.extend(["", SECTIONS[2], ""])
    lines.extend(markdown_table(ISSUE_COLUMNS, ((item["side"], item["path"], item["code"])
                                               for item in result["issues"])))
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", help="absolute source directory")
    parser.add_argument("delivery", help="absolute delivery directory")
    parser.add_argument("--format", choices=("markdown", "json", "both"), default="markdown")
    args = parser.parse_args()
    result = compare(args.source, args.delivery)
    if args.format in ("markdown", "both"):
        print(markdown(result), end="")
    if args.format in ("json", "both"):
        payload = json.dumps(result, indent=2)
        print(payload if args.format == "json" else f"\n```json\n{payload}\n```")
    return EXIT_CODES[result["outcome"]]


if __name__ == "__main__":
    raise SystemExit(main())
