"""Core file organization, duplicate detection, and rollback logic."""

from __future__ import annotations

import hashlib
import json
import shutil
from collections import defaultdict
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Dict, Iterable, List, Optional

HISTORY_FILENAME = ".organizer_history.json"

DEFAULT_CATEGORIES: Dict[str, tuple[str, ...]] = {
    "Images": (".jpg", ".jpeg", ".png", ".gif", ".bmp", ".svg", ".webp", ".ico", ".tiff"),
    "Documents": (".pdf", ".doc", ".docx", ".txt", ".md", ".rtf", ".odt", ".xls", ".xlsx", ".csv", ".ppt", ".pptx"),
    "Audio": (".mp3", ".wav", ".flac", ".aac", ".ogg", ".m4a", ".wma"),
    "Video": (".mp4", ".mkv", ".avi", ".mov", ".wmv", ".webm", ".flv"),
    "Archives": (".zip", ".tar", ".gz", ".bz2", ".xz", ".7z", ".rar"),
    "Code": (".py", ".js", ".ts", ".jsx", ".tsx", ".html", ".css", ".json", ".yaml", ".yml", ".toml", ".sql", ".sh", ".ps1", ".c", ".cpp", ".h", ".java", ".go", ".rs"),
    "Executables": (".exe", ".msi", ".bat", ".cmd", ".appimage", ".deb", ".rpm"),
}


@dataclass
class MoveRecord:
    """Represents a single file move operation."""

    source: str
    destination: str
    category: str
    size_bytes: int


@dataclass
class OrganizeReport:
    """Summary of an organize run."""

    target_dir: str
    mode: str
    dry_run: bool
    moved_count: int
    skipped_count: int
    total_bytes: int
    category_counts: Dict[str, int]
    moves: List[MoveRecord]


def classify_by_extension(path: Path, categories: Optional[Dict[str, tuple[str, ...]]] = None) -> str:
    """Return the category folder name for a file based on its extension."""
    mapping = categories or DEFAULT_CATEGORIES
    ext = path.suffix.lower()
    for category, extensions in mapping.items():
        if ext in extensions:
            return category
    return "Other"


def classify_by_date(path: Path) -> str:
    """Return a YYYY/MM folder path based on the file's modification time."""
    mtime = datetime.fromtimestamp(path.stat().st_mtime)
    return f"{mtime.year:04d}/{mtime.month:02d}"


def resolve_collision(destination: Path) -> Path:
    """Ensure destination path does not overwrite an existing file by adding a numeric suffix."""
    if not destination.exists():
        return destination
    stem = destination.stem
    suffix = destination.suffix
    parent = destination.parent
    counter = 1
    while True:
        candidate = parent / f"{stem} ({counter}){suffix}"
        if not candidate.exists():
            return candidate
        counter += 1


def iter_target_files(directory: Path, recursive: bool = False) -> Iterable[Path]:
    """Yield regular files in directory, ignoring hidden organizer metadata files."""
    iterator = directory.rglob("*") if recursive else directory.iterdir()
    for item in sorted(iterator):
        if item.is_file() and item.name != HISTORY_FILENAME:
            yield item


def organize_directory(
    directory: Path,
    mode: str = "type",
    dry_run: bool = False,
    recursive: bool = False,
    categories: Optional[Dict[str, tuple[str, ...]]] = None,
) -> OrganizeReport:
    """Organize files in `directory` by 'type' or 'date'.

    Saves a rollback history file unless `dry_run` is True.
    """
    target_dir = directory.resolve()
    if not target_dir.is_dir():
        raise FileNotFoundError(f"Directory does not exist: {target_dir}")
    if mode not in {"type", "date"}:
        raise ValueError(f"Unsupported mode: {mode}. Expected 'type' or 'date'.")

    moves: List[MoveRecord] = []
    category_counts: Dict[str, int] = defaultdict(int)
    skipped_count = 0
    total_bytes = 0
    planned_destinations: set[Path] = set()

    for file_path in iter_target_files(target_dir, recursive=recursive):
        category = classify_by_extension(file_path, categories) if mode == "type" else classify_by_date(file_path)
        dest_folder = target_dir / category
        raw_dest = dest_folder / file_path.name

        if file_path.resolve() == raw_dest.resolve():
            skipped_count += 1
            continue

        dest_path = raw_dest
        if dest_path.exists() or dest_path in planned_destinations:
            counter = 1
            while True:
                candidate = dest_folder / f"{file_path.stem} ({counter}){file_path.suffix}"
                if not candidate.exists() and candidate not in planned_destinations:
                    dest_path = candidate
                    break
                counter += 1

        size_bytes = file_path.stat().st_size
        planned_destinations.add(dest_path)

        if not dry_run:
            dest_folder.mkdir(parents=True, exist_ok=True)
            shutil.move(str(file_path), str(dest_path))

        moves.append(
            MoveRecord(
                source=str(file_path),
                destination=str(dest_path),
                category=category,
                size_bytes=size_bytes,
            )
        )
        category_counts[category] += 1
        total_bytes += size_bytes

    if not dry_run and moves:
        history_path = target_dir / HISTORY_FILENAME
        payload = {
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "mode": mode,
            "moves": [asdict(m) for m in moves],
        }
        history_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    return OrganizeReport(
        target_dir=str(target_dir),
        mode=mode,
        dry_run=dry_run,
        moved_count=len(moves),
        skipped_count=skipped_count,
        total_bytes=total_bytes,
        category_counts=dict(sorted(category_counts.items())),
        moves=moves,
    )


def undo_last_organize(directory: Path) -> int:
    """Revert the most recent organize operation in `directory`.

    Returns the number of restored files.
    """
    target_dir = directory.resolve()
    history_path = target_dir / HISTORY_FILENAME
    if not history_path.exists():
        raise FileNotFoundError(f"No history file found in {target_dir}")

    data = json.loads(history_path.read_text(encoding="utf-8"))
    moves = data.get("moves", [])
    restored = 0

    for record in reversed(moves):
        src = Path(record["source"])
        dst = Path(record["destination"])
        if dst.exists():
            src.parent.mkdir(parents=True, exist_ok=True)
            restore_target = resolve_collision(src)
            shutil.move(str(dst), str(restore_target))
            restored += 1

    # Remove empty folders created during organization
    for child in sorted(target_dir.rglob("*"), reverse=True):
        if child.is_dir():
            try:
                child.rmdir()
            except OSError:
                pass

    history_path.unlink(missing_ok=True)
    return restored


def compute_sha256(path: Path, chunk_size: int = 65536) -> str:
    """Compute the SHA-256 hex digest of a file."""
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        while chunk := fh.read(chunk_size):
            digest.update(chunk)
    return digest.hexdigest()


def find_duplicates(directory: Path, recursive: bool = True) -> Dict[str, List[Path]]:
    """Find exact duplicate files by first grouping by size, then SHA-256 hash."""
    target_dir = directory.resolve()
    if not target_dir.is_dir():
        raise FileNotFoundError(f"Directory does not exist: {target_dir}")

    size_groups: Dict[int, List[Path]] = defaultdict(list)
    for file_path in iter_target_files(target_dir, recursive=recursive):
        size_groups[file_path.stat().st_size].append(file_path)

    duplicates: Dict[str, List[Path]] = {}
    for paths in size_groups.values():
        if len(paths) < 2:
            continue
        hash_groups: Dict[str, List[Path]] = defaultdict(list)
        for path in paths:
            hash_groups[compute_sha256(path)].append(path)
        for file_hash, group in hash_groups.items():
            if len(group) > 1:
                duplicates[file_hash] = sorted(group)

    return duplicates


def format_bytes(num_bytes: int) -> str:
    """Format byte count into a human-readable string."""
    size = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024 or unit == "TB":
            return f"{size:.1f} {unit}" if unit != "B" else f"{int(size)} B"
        size /= 1024
    return f"{num_bytes} B"
