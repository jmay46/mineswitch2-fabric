"""Read observed launcher milestones from an instance without changing it."""
import argparse
from pathlib import Path
import sys
from urllib.parse import unquote

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("instance", type=Path)
args = p.parse_args()
receipt = args.instance / "logs/client-progress.tsv"
if not receipt.exists():
    p.exit(1, "No observer receipt found. Check this instance's logs/latest.log.\n")

started = set()
latest_mods = ""
titles = set()
played = set()
saved = {}
reopened = set()
for count, line in enumerate(receipt.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
    columns = line.split("\t")
    if len(columns) != 4:
        print(f"Skipped incomplete record at line {count}.", file=sys.stderr)
        continue
    time, run, event, detail = columns
    folder = unquote(detail)
    if event == "MOD_STARTED":
        started.add(run)
        latest_mods = folder
    elif run not in started:
        continue
    elif event == "TITLE_FRAME":
        titles.add(run)
    elif event == "LOCAL_WORLD_FRAME":
        played.add((run, folder))
        if folder in saved and saved[folder] != run:
            reopened.add(folder)
    elif event in {"LOCAL_WORLD_SAVED", "LOCAL_WORLD_SAVE_FLUSHED"} and (run, folder) in played:
        saved[folder] = run
print(f"Observed launches: {len(started)}")
print("Resolved mods in the latest launch:", latest_mods or "none recorded")
print(f"Launches with a title frame: {len(titles)}")
print("Rendered single-player saves:", ", ".join(sorted({f for _, f in played})) or "none observed")
print("Game-reported saves:", ", ".join(sorted(saved)) or "none observed")
print("Saved folders rendered in a later launch:", ", ".join(sorted(reopened)) or "none observed")
