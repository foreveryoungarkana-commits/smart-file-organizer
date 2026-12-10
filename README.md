# Smart File Organizer

A fast, zero-dependency Python CLI utility that tidies cluttered folders by file type or modification date, detects exact duplicate files with SHA-256 hashing, and supports full rollback (`undo`).

## Features

- **Sort by Type or Date**: Automatically categorizes files into `Images`, `Documents`, `Audio`, `Video`, `Archives`, `Code`, `Executables`, and `Other` — or into `YYYY/MM` folders.
- **Safe Dry-Run Mode**: Preview every planned move before touching the filesystem.
- **Collision Protection**: Never overwrites existing files — automatically renames collisions (`file (1).txt`).
- **One-Command Undo**: Saves a transaction log (`.organizer_history.json`) so you can revert the last organization cleanly.
- **Duplicate Finder**: Fast two-stage duplicate detection (groups by file size first, then verifies with SHA-256) and reports reclaimable disk space.

## Requirements

- Python 3.10+ (standard library only, no external dependencies)

## Usage

### Organize a folder by file type (with preview first)

```bash
python -m organizer organize ./Downloads --dry-run
python -m organizer organize ./Downloads
```

### Organize by modification date (`YYYY/MM`)

```bash
python -m organizer organize ./Photos --mode date --recursive
```

### Undo the last organization

```bash
python -m organizer undo ./Downloads
```

### Find duplicate files

```bash
python -m organizer duplicates ./Downloads
```

## Running Tests

```bash
python -m unittest discover -s tests -v
```

## Project Structure

```text
smart-file-organizer/
├── organizer/
│   ├── __init__.py
│   ├── __main__.py
│   ├── cli.py
│   └── core.py
├── tests/
│   └── test_organizer.py
├── LICENSE
└── README.md
```

## License

MIT
