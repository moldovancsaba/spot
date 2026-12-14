"""Write already delivered results again in the established report layout. No post is judged again.

For each batch it takes the newest delivered report and writes it, under the same file name, into
BOX/out/<language>/, with its details and checks in BOX/details/<language>/. It never overwrites a file.

This is the copy kept as evidence. It was run from runs/dev/report-layout-20261201/ (a copy of the code
equal to the installed one): python -B reissue.py --data-dir DATA --box BOX [--record]
--record also notes the new files in the database, so the app lists them. Leave it off for a trial.
"""

import argparse
import json
import os
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from checker import export  # noqa: E402
from checker.config import Settings  # noqa: E402
from checker.store import Store  # noqa: E402

parser = argparse.ArgumentParser()
parser.add_argument("--data-dir", required=True, type=Path)
parser.add_argument("--box", required=True, type=Path)
parser.add_argument("--record", action="store_true")
args = parser.parse_args()
os.umask(0o077)

settings = Settings(data_dir=args.data_dir.resolve(), box_dir=args.box.resolve())
store = Store(settings.db_path)

newest = {}
for item in store.db.execute("SELECT r.id, r.report_json, r.output_path, r.round_id, o.batch_id "
                             "FROM reports r JOIN rounds o USING(round_id) ORDER BY r.id"):
    data = json.loads(item["report_json"])
    if data.get("delivered", False):
        newest[item["batch_id"]] = (item, data)

failures = 0
for batch_id, (item, report) in sorted(newest.items(), key=lambda pair: pair[1][0]["id"]):
    language, round_no = report["language"], report["round_no"]
    name = Path(item["output_path"]).name
    target = settings.box_dir / "out" / language / name
    details = export.details_path(settings, language, target)
    checks_file = export.checks_path(settings, language, target)
    if target.exists() or details.exists():
        print(f"SKIP  {name}: already there, nothing overwritten")
        continue
    for folder in (target.parent, details.parent, settings.data_dir / "work"):
        folder.mkdir(parents=True, exist_ok=True)
    draft = settings.data_dir / "work" / f"reissue-{name}"
    export.write_report(store, settings, batch_id, round_no, draft)
    same, detail = export.verify_original_columns(store, batch_id, draft)
    if not same:
        failures += 1
        draft.unlink()
        print(f"FAIL  {name}: {detail}")
        continue
    for check in report["checks"]:
        if check["name"] == "original_columns_unchanged":
            check["detail"] = detail
    report["layout"] = "established report layout, rewritten from saved answers; no post judged again"
    export.write_details(store, batch_id, round_no, report, details)
    checks_file.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    export._move_into_place(draft, target)
    for path in (target, details, checks_file):
        os.chmod(path, 0o600)
    if args.record:
        store.add_report(item["round_id"], report["passed"], str(target), report)
    print(f"OK    {name}: {detail}")

print(f"{len(newest)} delivered batches, {failures} failed")
sys.exit(1 if failures else 0)
