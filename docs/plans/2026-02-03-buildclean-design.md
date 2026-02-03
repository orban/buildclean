# buildclean Design

A CLI tool to find and remove stale build directories (`.venv`, `node_modules`, `.next`) from a projects folder.

## Core Behavior

```
buildclean ~/dev
```

1. Recursively scans target directory for directories named `.venv`, `node_modules`, or `.next`
2. For each found build directory, checks its **parent project** for when source files were last modified
3. If no source file has been touched in 30+ days, marks that build directory as stale
4. Prints a report showing each stale directory and its size
5. With `--delete` flag, actually removes them

### Source File Detection

- Walks the project directory (excluding build dirs)
- Checks modification time of common source files: `.py`, `.js`, `.ts`, `.jsx`, `.tsx`, `.json`, `.md`, `.yml`, `.yaml`, `.toml`
- Uses the most recent modification time found

### Smart Pruning

- Skips descending into `node_modules`, `.venv`, `.next`, `.git` during scans

### Output Example (dry-run)

```
Scanning ~/dev...

Stale build directories (no source changes in 30+ days):

  ~/dev/old-project/node_modules     (847 MB, last active: 45 days ago)
  ~/dev/experiment/.venv             (234 MB, last active: 90 days ago)
  ~/dev/website/.next                (156 MB, last active: 32 days ago)

Total: 1.2 GB reclaimable

Run with --delete to remove these directories.
```

## CLI Interface

**Usage:**
```
buildclean [OPTIONS] <directory>
```

**Arguments:**
- `directory` - Path to scan (required, e.g., `~/dev`)

**Options:**

| Flag | Default | Description |
|------|---------|-------------|
| `--delete` | false | Actually delete stale directories (default is dry-run) |
| `--days N` | 30 | Consider stale if no activity in N days |
| `--include NAME` | `.venv,node_modules,.next` | Comma-separated list of directory names to target |

**Exit codes:**
- `0` - Success (found stale dirs or nothing to clean)
- `1` - Error (invalid path, permission denied, etc.)

**Safety features:**
- Refuses to run on `/`, `~`, or any path with fewer than 2 components
- Requires `--delete` to be explicit - no accidental deletions
- Shows what would be deleted before doing anything

## Implementation Structure

**Single file script:** `buildclean.py` (~150-200 lines)

**Key functions:**

```python
def main():
    # Parse args, validate path, run scan, print report, optionally delete

def find_build_dirs(root: Path, include: list[str]) -> list[Path]:
    # Walk tree, skip build/git dirs, yield matching directory paths

def get_project_root(build_dir: Path) -> Path:
    # Return parent of the build dir (the project containing it)

def get_last_source_activity(project: Path, skip_dirs: set[str]) -> datetime | None:
    # Walk project, find most recent mtime of source files

def get_dir_size(path: Path) -> int:
    # Recursively sum file sizes (for reporting)

def format_size(bytes: int) -> str:
    # Human readable: "847 MB", "1.2 GB"

def format_age(days: int) -> str:
    # "45 days ago", "3 months ago"
```

**Dependencies:** None - stdlib only (`pathlib`, `argparse`, `datetime`, `os`)

**Installation:** Copy the script or `chmod +x buildclean.py` and add to PATH.

## Edge Cases

### Symlinks
- Don't follow symlinks when scanning (avoid infinite loops)
- Skip build dirs that are symlinks

### Permissions
- Log warning and continue if directory unreadable
- Report error and continue if deletion fails

### Empty Projects
- Fall back to project directory's own mtime if no source files found

### Nested Build Dirs
- Only report outermost build directory (e.g., outermost `node_modules`)
- Deleting parent removes children anyway

### In-progress Operations
- No special handling - 30-day threshold makes conflicts unlikely

### Large Deletions
- Dry-run output serves as confirmation step
- No additional prompt beyond requiring `--delete` flag
