# AutoRenamer.py
import os, re, json, logging
from pathlib import Path
from fuzzywuzzy import fuzz
import requests

# -------------------- CONFIG --------------------
TMDB_API_KEY = "your_tmdb_api_key_here"       # Get one free at https://www.themoviedb.org/settings/api
PLEX_TOKEN = "your_plex_token_here"            # Found in Plex Web > Account > Authorized Devices
PLEX_URL = "http://localhost:32400"
LIBRARY_SECTION_ID = 1  # Your Anime library section ID

library_root = Path(r"D:\Plex Entertainment\Anime")  # Update to your library path

dry_run = True   # True = preview only, False = actually rename files
verbose = True

DECISIONS_PATH = "decisions.json"   # Manual TMDB overrides per show
RENAME_LOG_PATH = "rename_log.json" # Undo log

VIDEO_EXTS = {".mkv", ".mp4", ".avi", ".m4v", ".mov"}

# Numbers that should never be mistaken for episode numbers
RESOLUTION_BLACKLIST = {240, 360, 480, 576, 720, 1080, 2160, 4320}
YEAR_RANGE = range(1900, 2100)

# -------------------- LOGGING --------------------
logging.basicConfig(level=logging.INFO, format="%(message)s")
logger = logging.getLogger(__name__)

def safe_print(*args, **kwargs):
    logger.info(" ".join(str(a) for a in args))

# -------------------- HELPERS --------------------
def load_json(path, default):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default

def save_json(path, obj):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, ensure_ascii=False)

decisions = load_json(DECISIONS_PATH, {})
rename_log = load_json(RENAME_LOG_PATH, [])

# -------------------- SEASON FOLDER RESOLUTION --------------------
def get_or_create_season_folder(show_folder: Path, season_num: int, dry_run: bool) -> Path:
    target_name = f"Season {season_num:02d}"
    target_path = show_folder / target_name

    if target_path.exists():
        return target_path

    patterns = [
        f"Season {season_num:02d}", f"Season {season_num}",
        f"Season{season_num:02d}", f"Season{season_num}",
        f"S{season_num:02d}", f"S{season_num}",
    ]

    for child in show_folder.iterdir():
        if not child.is_dir():
            continue
        if child.name in patterns:
            if child.name != target_name:
                if not dry_run:
                    child.rename(target_path)
                    safe_print(f"  📁 Renamed existing folder: '{child.name}' → '{target_name}'")
                else:
                    safe_print(f"  📁 PREVIEW: Would rename existing folder: '{child.name}' → '{target_name}'")
            return target_path

    if not dry_run:
        target_path.mkdir(exist_ok=True)
    return target_path

# -------------------- TMDB CLIENT --------------------
class TMDBClient:
    def __init__(self, api_key):
        self.api_key = api_key
        self.base = "https://api.themoviedb.org/3"
        self._season_cache = {}
        self._show_details_cache = {}

    def search_show(self, query):
        if not self.api_key:
            return []
        params = {"api_key": self.api_key, "query": query}
        r = requests.get(f"{self.base}/search/tv", params=params)
        r.raise_for_status()
        return r.json().get("results", [])

    def get_show_details(self, show_id):
        if show_id in self._show_details_cache:
            return self._show_details_cache[show_id]
        params = {"api_key": self.api_key}
        r = requests.get(f"{self.base}/tv/{show_id}", params=params)
        r.raise_for_status()
        data = r.json()
        self._show_details_cache[show_id] = data
        return data

    def get_season(self, show_id, season_number):
        cache_key = (show_id, season_number)
        if cache_key in self._season_cache:
            return self._season_cache[cache_key]
        params = {"api_key": self.api_key}
        r = requests.get(f"{self.base}/tv/{show_id}/season/{season_number}", params=params)
        r.raise_for_status()
        data = r.json()
        self._season_cache[cache_key] = data
        return data

tmdb_client = TMDBClient(TMDB_API_KEY) if TMDB_API_KEY else None

# -------------------- EPISODE NUMBER EXTRACTION --------------------
def is_blacklisted_number(n):
    return n in RESOLUTION_BLACKLIST or n in YEAR_RANGE

SEASON_WORDS = {
    "1st": 1, "first": 1, "2nd": 2, "second": 2,
    "3rd": 3, "third": 3, "4th": 4, "fourth": 4,
    "5th": 5, "fifth": 5, "6th": 6, "sixth": 6,
    "7th": 7, "seventh": 7, "8th": 8, "eighth": 8,
    "9th": 9, "ninth": 9, "10th": 10, "tenth": 10,
}

def extract_season_hint(fname):
    name = fname.lower()
    for word, num in SEASON_WORDS.items():
        if re.search(rf'\b{word}\s+season\b', name):
            return num
    m = re.search(r'\bseason\s*(\d+)\b', name)
    if m:
        return int(m.group(1))
    m = re.search(r'\bs(\d{1,2})\b(?!e\d)', name)
    if m:
        return int(m.group(1))
    roman = {"ii": 2, "iii": 3, "iv": 4, "v": 5, "vi": 6}
    m = re.search(r'\b(?:part|cour)\s+(\d+|ii|iii|iv|v|vi)\b', name)
    if m:
        val = m.group(1)
        return roman.get(val, int(val) if val.isdigit() else 1)
    return 1

def extract_episode_number(fname):
    stem = Path(fname).stem
    sxxexx = re.search(r'[Ss](\d{1,2})[Ee](\d{1,2})', stem)
    if sxxexx:
        return int(sxxexx.group(2))
    ep_tag = re.search(r'\bep(?:isode)?\s*(\d{1,3})\b', stem, re.IGNORECASE)
    if ep_tag:
        n = int(ep_tag.group(1))
        if not is_blacklisted_number(n):
            return n
    dash_pattern = re.search(r'\s-\s(\d{1,3})(?:v\d)?\s*(?:\[|$)', stem)
    if dash_pattern:
        n = int(dash_pattern.group(1))
        if not is_blacklisted_number(n):
            return n
    stripped = re.sub(r'\[.*?\]', '', stem)
    stripped = re.sub(r'\(.*?\)', '', stripped)
    candidates = [(int(m.group()), m.start()) for m in re.finditer(r'\b(\d{1,3})\b', stripped)
                  if not is_blacklisted_number(int(m.group()))]
    if candidates:
        return candidates[-1][0]
    return None

# -------------------- TMDB SEASON RESOLVER --------------------
def resolve_season_and_episode(show_id, absolute_ep):
    if not tmdb_client or not show_id:
        return 1, absolute_ep, f"Episode {absolute_ep:02d}"
    try:
        show_details = tmdb_client.get_show_details(show_id)
        num_seasons = show_details.get("number_of_seasons", 1)
        remaining = absolute_ep
        for season_num in range(1, num_seasons + 1):
            season_data = tmdb_client.get_season(show_id, season_num)
            episodes = season_data.get("episodes", [])
            ep_count = len(episodes)
            if remaining <= ep_count:
                title = f"Episode {remaining:02d}"
                for ep in episodes:
                    if ep.get("episode_number") == remaining:
                        title = ep.get("name", title)
                        break
                return season_num, remaining, title
            else:
                remaining -= ep_count
        title = f"Episode {remaining:02d}"
        return num_seasons, remaining, title
    except Exception as e:
        safe_print(f"  ⚠️ Season resolve failed for absolute ep {absolute_ep}: {e}")
        return 1, absolute_ep, f"Episode {absolute_ep:02d}"

# -------------------- FILE NAMING --------------------
def build_filename(show_name, season_num, ep_num, ep_title, ext):
    show_clean = " ".join(show_name.split())
    show_clean = re.sub(r'[\\/:*?"<>|]', '', show_clean)
    clean_title = re.sub(r'[^a-zA-Z0-9\s]', '', ep_title).strip()
    clean_title = re.sub(r'\s+', '.', clean_title)
    return f"{show_clean}.S{season_num:02d}E{ep_num:02d}.{clean_title}.1080p.WEB-DL{ext}"

def pick_best_tmdb_result(results, folder_name):
    best = None
    best_score = -1
    for r in results:
        title = r.get("name") or r.get("original_name") or r.get("title")
        score = fuzz.partial_ratio(folder_name.lower(), title.lower())
        if score > best_score:
            best_score = score
            best = r
    return best, best_score

# -------------------- UNDO --------------------
def undo_last_run():
    log = load_json(RENAME_LOG_PATH, [])
    if not log:
        safe_print("⚠️ No rename log found. Nothing to undo.")
        return
    safe_print(f"🔄 Undoing {len(log)} rename(s)...")
    errors = 0
    for entry in reversed(log):
        src = Path(entry["new_path"])
        dst = Path(entry["old_path"])
        try:
            if src.exists():
                dst.parent.mkdir(parents=True, exist_ok=True)
                src.rename(dst)
                safe_print(f"  ↩️  Restored: {src.name}  -->  {dst}")
            else:
                safe_print(f"  ⚠️ File not found (already moved?): {src}")
                errors += 1
        except Exception as e:
            safe_print(f"  ⚠️ Error restoring {src}: {e}")
            errors += 1
    save_json(RENAME_LOG_PATH, [])
    safe_print(f"\n✅ Undo complete. Errors: {errors}")

# -------------------- MAIN FUNCTION --------------------
def process_show_folder(folder_path: Path):
    folder_name = folder_path.name
    safe_print(f"\n🎬 Processing: {folder_name}")
    files = [p for p in folder_path.rglob("*") if p.suffix.lower() in VIDEO_EXTS]
    if not files:
        safe_print("  ⚠️ No video files found.")
        return None
    total_files = len(files)
    renamed_count = 0
    skipped_already_named = 0
    skipped_no_episode = 0
    tmdb_info = None
    decision = decisions.get(folder_name)
    if tmdb_client:
        try:
            if decision and "tmdb_id" in decision:
                results = tmdb_client.search_show(decision.get("show_name", folder_name))
                override_id = decision["tmdb_id"]
                results = [r for r in results if r.get("id") == override_id]
                if results:
                    tmdb_info = results[0]
                    safe_print(f"  📌 Using manual TMDB override: {tmdb_info.get('name')}")
            else:
                results = tmdb_client.search_show(folder_name)
                if results:
                    match, score = pick_best_tmdb_result(results, folder_name)
                    if score >= 50:
                        tmdb_info = match
                        if verbose:
                            safe_print(f"  ✅ TMDB match: {match.get('name')} (score {score})")
        except Exception as e:
            safe_print(f"  ⚠️ TMDB search failed: {e}")
    show_name_display = (decision.get("show_name") if decision else None) or folder_name
    show_id = tmdb_info["id"] if tmdb_info else None
    seen_output_names = set()
    eps_processed_per_hint = {}
    hint_order = []
    for f in sorted(files):
        fname = f.name
        if re.search(r'S\d{2}E\d{2}', fname):
            skipped_already_named += 1
            if verbose:
                safe_print(f"  ⏭ Skipping already named: {fname}")
            continue
        raw_ep = extract_episode_number(fname)
        if raw_ep is None:
            skipped_no_episode += 1
            safe_print(f"  ⚠️ Skipped (no episode detected): {fname}")
            continue
        season_hint = extract_season_hint(fname)
        if season_hint not in eps_processed_per_hint:
            eps_processed_per_hint[season_hint] = 0
            hint_order.append(season_hint)
        offset = sum(eps_processed_per_hint[h] for h in hint_order if h < season_hint)
        absolute_ep = raw_ep + offset
        if verbose and offset > 0:
            safe_print(f"  ℹ️  Season hint: {season_hint} → offset {offset} eps → absolute ep {absolute_ep}")
        season, ep_in_season, ep_title = resolve_season_and_episode(show_id, absolute_ep)
        new_name = build_filename(show_name_display, season, ep_in_season, ep_title, f.suffix)
        if new_name in seen_output_names:
            safe_print(f"  ⚠️ DUPLICATE OUTPUT NAME detected for: {fname}")
            continue
        seen_output_names.add(new_name)
        season_folder = get_or_create_season_folder(folder_path, season, dry_run)
        if dry_run:
            safe_print(f"  🟡 PREVIEW: {fname}  -->  {season_folder.name}/{new_name}")
        else:
            new_path = season_folder / new_name
            try:
                f.rename(new_path)
                safe_print(f"  ✅ RENAMED: {fname}  -->  {season_folder.name}/{new_name}")
                rename_log.append({"old_path": str(f), "new_path": str(new_path)})
            except Exception as e:
                safe_print(f"  ⚠️ ERROR renaming {fname}: {e}")
                continue
        eps_processed_per_hint[season_hint] += 1
        renamed_count += 1
    if not dry_run:
        save_json(RENAME_LOG_PATH, rename_log)
    safe_print("\nDone.")
    if dry_run:
        safe_print("Dry-run mode ON: no files were changed. Set dry_run = False to rename for real.\n")
    safe_print(f"📊 Summary for {folder_name}:")
    safe_print(f"    Total video files:             {total_files}")
    safe_print(f"    Renamed:                       {renamed_count}")
    safe_print(f"    Skipped (already named):       {skipped_already_named}")
    safe_print(f"    Skipped (no episode detected): {skipped_no_episode}")
    return {
        "show": folder_name, "total_files": total_files, "renamed": renamed_count,
        "skipped_already_named": skipped_already_named, "skipped_no_episode": skipped_no_episode,
    }

# -------------------- MAIN --------------------
def main():
    safe_print("Starting renamer...\n")
    if Path(RENAME_LOG_PATH).exists() and load_json(RENAME_LOG_PATH, []):
        choice = input("📋 A rename log exists. Undo last run? (y/n): ").strip().lower()
        if choice == "y":
            undo_last_run()
            return
    folder_list = [f for f in library_root.iterdir() if f.is_dir()]
    for i, f in enumerate(folder_list, start=1):
        safe_print(f"{i}. {f.name}")
    safe_print(f"{len(folder_list)+1}. All folders")
    choices = input("Enter number(s) separated by comma: ").split(",")
    choices = [int(c.strip()) for c in choices if c.strip().isdigit()]
    selected_folders = []
    if len(folder_list) + 1 in choices:
        selected_folders = folder_list
    else:
        for c in choices:
            if 1 <= c <= len(folder_list):
                selected_folders.append(folder_list[c - 1])
    all_summaries = []
    for folder in selected_folders:
        summary = process_show_folder(folder)
        if summary:
            all_summaries.append(summary)
    if all_summaries:
        safe_print("\n📦 Overall summary:")
        safe_print(f"    Shows processed:               {len(all_summaries)}")
        safe_print(f"    Total video files:             {sum(s['total_files'] for s in all_summaries)}")
        safe_print(f"    Total renamed:                 {sum(s['renamed'] for s in all_summaries)}")
        safe_print(f"    Total skipped (already named): {sum(s['skipped_already_named'] for s in all_summaries)}")
        safe_print(f"    Total skipped (no ep detected):{sum(s['skipped_no_episode'] for s in all_summaries)}")
    try:
        refresh_url = f"{PLEX_URL}/library/sections/{LIBRARY_SECTION_ID}/refresh"
        r = requests.get(refresh_url, headers={"X-Plex-Token": PLEX_TOKEN})
        if r.status_code == 200:
            safe_print("\n🔁 Plex library refreshed successfully!")
        else:
            safe_print(f"⚠️ Plex refresh failed: status {r.status_code}")
    except Exception as e:
        safe_print(f"⚠️ Plex refresh error: {e}")
    safe_print("\n🎉 All done!")

if __name__ == "__main__":
    main()
