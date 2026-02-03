# buildclean

Find and remove stale build directories (`.venv`, `node_modules`, `.next`) from your projects folder.

## Usage

```bash
# Dry-run: show stale directories
python3 buildclean.py ~/dev

# Actually delete them
python3 buildclean.py ~/dev --delete

# Change staleness threshold (default: 30 days)
python3 buildclean.py ~/dev --days 60

# Target specific directories
python3 buildclean.py ~/dev --include .venv,node_modules
```

## How it works

1. Recursively scans the target directory for `.venv`, `node_modules`, and `.next` directories
2. For each found directory, checks when source files in the parent project were last modified
3. If no source file has been touched in 30+ days, marks it as stale
4. Reports stale directories with their sizes
5. With `--delete`, removes them

## Installation

```bash
# Clone and run directly
git clone https://github.com/youruser/buildclean.git
python3 buildclean/buildclean.py ~/dev

# Or copy to your PATH
cp buildclean.py ~/.local/bin/buildclean
chmod +x ~/.local/bin/buildclean
buildclean ~/dev
```

No dependencies - uses Python standard library only.

## Safety

- Dry-run by default - shows what would be deleted without deleting
- Refuses to scan `/`, `~`, or shallow paths
- Skips symlinks to avoid unexpected deletions
