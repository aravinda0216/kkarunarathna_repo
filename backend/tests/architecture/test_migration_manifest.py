"""E1-S3 AC3 / F013, F014: migrations/manifest.sha256 guards every migration file."""

import hashlib
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[2]
MANIFEST = BACKEND / "migrations" / "manifest.sha256"
GUARDED_DIRS = ("versions", "policy")


def sha256_of(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def guarded_files(backend: Path) -> set[str]:
    """Paths (relative to backend/, POSIX style) of every file the manifest must list."""
    root = backend / "migrations"
    return {
        path.relative_to(backend).as_posix()
        for directory in GUARDED_DIRS
        for path in (root / directory).rglob("*")
        if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc"
    }


def manifest_problems(backend: Path) -> list[str]:
    """Every discrepancy between the manifest and the files on disk, naming each file."""
    manifest = backend / "migrations" / "manifest.sha256"
    problems: list[str] = []
    listed: dict[str, str] = {}
    for line in manifest.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        digest, separator, name = line.strip().partition("  ")
        if len(digest) != 64 or not separator or not name.strip():
            problems.append(f"malformed manifest line: {line!r}")
            continue
        listed[name.strip()] = digest
    for name, digest in sorted(listed.items()):
        path = backend / name
        if not path.is_file():
            problems.append(f"listed file is missing: {name}")
        elif sha256_of(path) != digest:
            problems.append(f"hash mismatch (file edited): {name}")
    problems.extend(
        f"file not listed in manifest: {name}"
        for name in sorted(guarded_files(backend) - set(listed))
    )
    return problems


def test_manifest_matches_every_migration_file() -> None:
    assert manifest_problems(BACKEND) == []


def test_manifest_lists_the_four_schema_revisions() -> None:
    text = MANIFEST.read_text(encoding="utf-8")
    for stem in (
        "0001_identity_clock_sequences",
        "0002_policy_audit",
        "0003_applications",
        "0004_loans_overrides",
    ):
        assert f"migrations/versions/{stem}.py" in text


def _make_backend(tmp_path: Path) -> Path:
    versions = tmp_path / "migrations" / "versions"
    policy = tmp_path / "migrations" / "policy"
    versions.mkdir(parents=True)
    policy.mkdir(parents=True)
    (versions / "0001_a.py").write_text("one\n", encoding="utf-8")
    (policy / "__init__.py").write_text("doc\n", encoding="utf-8")
    lines = [
        f"{sha256_of(tmp_path / name)}  {name}"
        for name in ("migrations/versions/0001_a.py", "migrations/policy/__init__.py")
    ]
    (tmp_path / "migrations" / "manifest.sha256").write_text("\n".join(lines) + "\n", "utf-8")
    return tmp_path


def test_clean_tree_has_no_problems(tmp_path: Path) -> None:
    assert manifest_problems(_make_backend(tmp_path)) == []


def test_edited_file_is_detected_by_name(tmp_path: Path) -> None:
    backend = _make_backend(tmp_path)
    with (backend / "migrations/versions/0001_a.py").open("a", encoding="utf-8") as handle:
        handle.write("# tampered\n")
    assert manifest_problems(backend) == [
        "hash mismatch (file edited): migrations/versions/0001_a.py"
    ]


def test_deleted_file_is_detected_by_name(tmp_path: Path) -> None:
    backend = _make_backend(tmp_path)
    (backend / "migrations/versions/0001_a.py").unlink()
    assert manifest_problems(backend) == ["listed file is missing: migrations/versions/0001_a.py"]


def test_edited_policy_file_is_detected(tmp_path: Path) -> None:
    backend = _make_backend(tmp_path)
    (backend / "migrations/policy/__init__.py").write_text("changed\n", encoding="utf-8")
    assert manifest_problems(backend) == [
        "hash mismatch (file edited): migrations/policy/__init__.py"
    ]


def test_unlisted_file_is_detected_and_pycache_ignored(tmp_path: Path) -> None:
    backend = _make_backend(tmp_path)
    (backend / "migrations/versions/0002_b.py").write_text("two\n", encoding="utf-8")
    cache = backend / "migrations/versions/__pycache__"
    cache.mkdir()
    (cache / "0001_a.cpython-312.pyc").write_bytes(b"\x00")
    assert manifest_problems(backend) == [
        "file not listed in manifest: migrations/versions/0002_b.py"
    ]


def test_malformed_and_comment_lines(tmp_path: Path) -> None:
    backend = _make_backend(tmp_path)
    manifest = backend / "migrations" / "manifest.sha256"
    manifest.write_text(
        "# comment\n\nnot-a-digest  x.py\n" + manifest.read_text(encoding="utf-8"), "utf-8"
    )
    assert manifest_problems(backend) == ["malformed manifest line: 'not-a-digest  x.py'"]
