#!/usr/bin/env python3
"""Find and remove stale build directories (.venv, node_modules, .next)."""

import argparse
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

# Directories to skip when scanning (both for finding build dirs and checking source activity)
SKIP_DIRS = {".venv", "node_modules", ".next", ".git", "__pycache__", ".tox", ".mypy_cache"}

# Source file extensions to check for activity
SOURCE_EXTENSIONS = {".py", ".js", ".ts", ".jsx", ".tsx", ".json", ".md", ".yml", ".yaml", ".toml"}

# Default build directories to target
DEFAULT_TARGETS = [".venv", "node_modules", ".next"]


def format_size(bytes_: int) -> str:
    """Format bytes as human-readable string."""
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if abs(bytes_) < 1024:
            return f"{bytes_:.1f} {unit}" if unit != "B" else f"{bytes_} {unit}"
        bytes_ /= 1024
    return f"{bytes_:.1f} PB"


def format_age(days: int) -> str:
    """Format age in days as human-readable string."""
    if days < 1:
        return "today"
    if days == 1:
        return "1 day ago"
    if days < 30:
        return f"{days} days ago"
    months = days // 30
    if months == 1:
        return "1 month ago"
    if months < 12:
        return f"{months} months ago"
    years = months // 12
    if years == 1:
        return "1 year ago"
    return f"{years} years ago"


def get_dir_size(path: Path) -> int:
    """Get total size of directory in bytes."""
    total = 0
    try:
        for entry in path.rglob("*"):
            if entry.is_file() and not entry.is_symlink():
                try:
                    total += entry.stat().st_size
                except (OSError, PermissionError):
                    pass
    except (OSError, PermissionError):
        pass
    return total


def find_build_dirs(root: Path, targets: list[str]) -> list[Path]:
    """Find all target build directories under root, skipping nested ones."""
    target_set = set(targets)
    found = []

    def scan(directory: Path, inside_target: bool = False):
        try:
            for entry in directory.iterdir():
                if not entry.is_dir() or entry.is_symlink():
                    continue

                name = entry.name

                # Skip hidden dirs except our targets
                if name.startswith(".") and name not in target_set:
                    if name in SKIP_DIRS:
                        continue

                if name in target_set:
                    if not inside_target:  # Only report outermost
                        found.append(entry)
                    # Don't recurse into build dirs
                    continue

                if name in SKIP_DIRS:
                    continue

                scan(entry, inside_target)
        except (OSError, PermissionError):
            pass

    scan(root)
    return found


def get_project_root(build_dir: Path) -> Path:
    """Get the project root (parent of build directory)."""
    return build_dir.parent


def get_last_source_activity(project: Path, skip_dirs: set[str]) -> datetime | None:
    """Find the most recent modification time of source files in project."""
    latest: datetime | None = None

    def scan(directory: Path):
        nonlocal latest
        try:
            for entry in directory.iterdir():
                if entry.is_symlink():
                    continue

                if entry.is_dir():
                    if entry.name not in skip_dirs:
                        scan(entry)
                elif entry.is_file() and entry.suffix in SOURCE_EXTENSIONS:
                    try:
                        mtime = datetime.fromtimestamp(entry.stat().st_mtime, tz=timezone.utc)
                        if latest is None or mtime > latest:
                            latest = mtime
                    except (OSError, PermissionError):
                        pass
        except (OSError, PermissionError):
            pass

    scan(project)

    # Fall back to project directory mtime if no source files found
    if latest is None:
        try:
            latest = datetime.fromtimestamp(project.stat().st_mtime, tz=timezone.utc)
        except (OSError, PermissionError):
            pass

    return latest


def validate_path(path: Path) -> bool:
    """Validate that path is safe to scan."""
    resolved = path.resolve()
    parts = resolved.parts

    # Refuse root
    if resolved == Path("/"):
        print("Error: Refusing to scan root directory", file=sys.stderr)
        return False

    # Refuse home directory itself
    home = Path.home().resolve()
    if resolved == home:
        print("Error: Refusing to scan home directory directly", file=sys.stderr)
        return False

    # Require at least 2 path components beyond root
    if len(parts) < 3:  # e.g., /Users/name needs at least /Users/name/something
        print("Error: Path too shallow, refusing to scan", file=sys.stderr)
        return False

    if not path.exists():
        print(f"Error: Path does not exist: {path}", file=sys.stderr)
        return False

    if not path.is_dir():
        print(f"Error: Path is not a directory: {path}", file=sys.stderr)
        return False

    return True


def main():
    parser = argparse.ArgumentParser(
        description="Find and remove stale build directories",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  buildclean ~/dev                    # Dry-run: show stale directories
  buildclean ~/dev --delete           # Actually delete stale directories
  buildclean ~/dev --days 60          # Consider stale after 60 days
  buildclean ~/dev --include .venv    # Only target .venv directories
        """,
    )
    parser.add_argument("directory", type=Path, help="Directory to scan")
    parser.add_argument("--delete", action="store_true", help="Actually delete stale directories (default: dry-run)")
    parser.add_argument("--days", type=int, default=30, help="Days of inactivity to consider stale (default: 30)")
    parser.add_argument(
        "--include",
        type=str,
        default=",".join(DEFAULT_TARGETS),
        help=f"Comma-separated list of directory names to target (default: {','.join(DEFAULT_TARGETS)})",
    )

    args = parser.parse_args()

    # Expand ~ and validate
    directory = args.directory.expanduser()
    if not validate_path(directory):
        return 1

    targets = [t.strip() for t in args.include.split(",") if t.strip()]
    if not targets:
        print("Error: No target directories specified", file=sys.stderr)
        return 1

    print(f"Scanning {directory}...")
    print()

    build_dirs = find_build_dirs(directory, targets)

    if not build_dirs:
        print("No build directories found.")
        return 0

    now = datetime.now(tz=timezone.utc)
    stale: list[tuple[Path, int, int]] = []  # (path, size, days_old)

    for build_dir in build_dirs:
        project = get_project_root(build_dir)
        last_activity = get_last_source_activity(project, SKIP_DIRS)

        if last_activity is None:
            continue

        days_old = (now - last_activity).days
        if days_old >= args.days:
            size = get_dir_size(build_dir)
            stale.append((build_dir, size, days_old))

    if not stale:
        print(f"No stale build directories found (threshold: {args.days} days).")
        return 0

    # Sort by size descending
    stale.sort(key=lambda x: x[1], reverse=True)

    print(f"Stale build directories (no source changes in {args.days}+ days):")
    print()

    total_size = 0
    for path, size, days in stale:
        # Use ~ for home directory in display
        display_path = str(path).replace(str(Path.home()), "~")
        print(f"  {display_path:<50} ({format_size(size)}, last active: {format_age(days)})")
        total_size += size

    print()
    print(f"Total: {format_size(total_size)} reclaimable")
    print()

    if args.delete:
        print("Deleting...")
        deleted = 0
        failed = 0
        for path, size, days in stale:
            try:
                shutil.rmtree(path)
                deleted += 1
            except (OSError, PermissionError) as e:
                print(f"  Failed to delete {path}: {e}", file=sys.stderr)
                failed += 1

        print(f"Deleted {deleted} directories.")
        if failed:
            print(f"Failed to delete {failed} directories.", file=sys.stderr)
            return 1
    else:
        print("Run with --delete to remove these directories.")

    return 0


if __name__ == "__main__":
    sys.exit(main())
