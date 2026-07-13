# PlexRenamer

A Python tool that automatically renames video files into clean, Plex-compatible filenames using TMDB metadata — then triggers a Plex library refresh so your changes show up instantly.

Built to solve a real problem: files from fansub groups and other sources come in inconsistent formats like `[Erai-raws] My Hero Academia Vigilantes - 01 [1080p][...].mkv` and Plex can't match them to the right show or episode. PlexRenamer handles the mess automatically.

---

## Demo
[Watch Demo](https://youtu.be/2xIvkJCg47M)

> The demo uses *My Hero Academia Vigilantes* — a multi-cour anime — to showcase season detection and episode resolution across cours. First run uses `dry_run = True` (preview only), second run uses `dry_run = False` to apply the actual renames.

---

## Features

- **TMDB integration** — looks up show metadata, episode titles, and season structure automatically
- **Fuzzy matching** — matches folder names to TMDB results even with minor spelling differences
- **Smart episode extraction** — handles fansub formats, SxxExx, explicit episode tags, and fallback number detection
- **Resolution/year blacklist** — never mistakes 1080, 720, or 2024 for an episode number
- **Multi-cour season detection** — detects "2nd Season", "Part II", "Cour 2", "S2" and more from filenames
- **Absolute to per-season episode resolution** — walks TMDB seasons in order to place episodes correctly
- **Dry run mode** — preview all renames before touching any files
- **Undo system** — full rollback of the last run via `rename_log.json`
- **Automatic season folder creation** — creates `Season XX` folders if they don't exist
- **Season folder normalization** — detects and renames inconsistently formatted folders (e.g. "Season1" → "Season 01")
- **Duplicate folder protection** — reuses existing season folders instead of creating duplicates
- **Manual TMDB overrides** — `decisions.json` lets you pin specific shows to the correct TMDB ID
- **Duplicate output protection** — skips files that would produce the same output name
- **Plex library refresh** — triggers automatically after renaming so Plex picks up changes instantly

---

## Sample Output

```
Starting renamer...

1. My Hero Academia Vigilantes
2. All folders

Enter number(s) separated by comma: 1

🎬 Processing: My Hero Academia Vigilantes
  ✅ TMDB match: My Hero Academia: Vigilantes (score 91)

  🟡 PREVIEW: [Erai-raws] Vigilantes - 01 [1080p][...].mkv
     --> Season 01/My Hero Academia Vigilantes.S01E01.Koichi.1080p.WEB-DL.mkv

  🟡 PREVIEW: [Erai-raws] Vigilantes - 2nd Season - 01 [1080p][...].mkv
     --> Season 02/My Hero Academia Vigilantes.S02E01.Not.a.Protagonist.1080p.WEB-DL.mkv

Done.
Dry-run mode ON: no files were changed. Set dry_run = False to rename for real.

📊 Summary for My Hero Academia Vigilantes:
    Total video files:             24
    Renamed:                       24
    Skipped (already named):       0
    Skipped (no episode detected): 0

🔁 Plex library refreshed successfully!

🎉 All done!
```

---

## How It Works

```
Raw filename
     │
     ▼
Extract episode number
(SxxExx → dash pattern → ep tag → fallback)
     │
     ▼
Detect season hint from filename
("2nd Season", "Cour 2", "S2", etc.)
     │
     ▼
Calculate absolute episode number
(offset by previously processed cours)
     │
     ▼
Resolve via TMDB
(walk seasons → find correct season + episode title)
     │
     ▼
Build clean filename
(ShowName.S01E01.EpisodeTitle.1080p.WEB-DL.mkv)
     │
     ▼
Create or reuse Season XX folder
(normalizes existing folders, never duplicates)
     │
     ▼
Rename file into correct Season XX folder
     │
     ▼
Trigger Plex library refresh
```

---

## Output Format

```
Show Name.S01E01.Episode.Title.1080p.WEB-DL.mkv
```

Files are organized into season folders automatically:
```
My Hero Academia Vigilantes/
├── Season 01/
│   ├── My Hero Academia Vigilantes.S01E01.Koichi.1080p.WEB-DL.mkv
│   └── My Hero Academia Vigilantes.S01E02.Honoring.Ones.Roots.1080p.WEB-DL.mkv
└── Season 02/
    ├── My Hero Academia Vigilantes.S02E01.Not.a.Protagonist.1080p.WEB-DL.mkv
    └── ...
```

---

## Setup

### 1. Install dependencies
```bash
pip install requests fuzzywuzzy python-Levenshtein
```

### 2. Get a TMDB API key
Sign up free at [themoviedb.org](https://www.themoviedb.org/settings/api) and copy your API key.

### 3. Get your Plex token
In Plex Web go to Account → Authorized Devices, or follow [this guide](https://support.plex.tv/articles/204059436-finding-an-authentication-token-x-plex-token/).

### 4. Configure the script
Edit the config section at the top of `AutoRenamer.py`:

```python
TMDB_API_KEY = "your_tmdb_api_key_here"
PLEX_TOKEN = "your_plex_token_here"
PLEX_URL = "http://localhost:32400"
LIBRARY_SECTION_ID = 1        # Your library section ID
library_root = Path(r"D:\Plex Entertainment\Anime")  # Path to your library folder
dry_run = True                # Start with True to preview before renaming
```

### 5. Run it
```bash
python AutoRenamer.py
```

---

## Configuration

| Variable | Description |
|---|---|
| `TMDB_API_KEY` | Your TMDB API key |
| `PLEX_TOKEN` | Your Plex authentication token |
| `PLEX_URL` | Plex server URL (default: localhost) |
| `LIBRARY_SECTION_ID` | Plex library section ID |
| `library_root` | Path to your local media folder |
| `dry_run` | `True` = preview only, `False` = apply renames |
| `verbose` | `True` = show detailed output per file |

---

## Manual TMDB Overrides

If PlexRenamer matches the wrong show, create a `decisions.json` file:

```json
{
  "Folder Name": {
    "tmdb_id": 12345,
    "show_name": "Correct Show Name"
  }
}
```

---

## Undo

If you need to roll back the last run:

```bash
python AutoRenamer.py
# When prompted: "A rename log exists. Undo last run? (y/n):" → type y
```

All files are restored to their original locations.

---

## Dependencies

| Package | Purpose |
|---|---|
| `requests` | TMDB and Plex API calls |
| `fuzzywuzzy` | Fuzzy show name matching |
| `python-Levenshtein` | Speeds up fuzzywuzzy |

---

## Future Work
- GUI for selecting shows and previewing renames visually
- Support for movie libraries in addition to TV shows
- Confidence threshold tuning for TMDB fuzzy matching
- Multi-language episode title support
- Scheduled auto-run when new files are detected
