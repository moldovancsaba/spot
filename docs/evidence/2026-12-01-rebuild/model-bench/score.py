"""Score bench results. Quality is measured against the AI-labelled reference set (not human truth).

Usage: python score.py --split held results/a.jsonl results/b.jsonl ... [--stored]
--stored adds the answers SPOT already saved for the same posts (current prompt), as a baseline.
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
import statistics
import unicodedata
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CLEAN = "Not Antisemitic"
CATEGORIES = [CLEAN, "Anti-Israel", "Anti-Judaism", "Holocaust Denial", "Classical Antisemitism",
              "Latent Antisemitism", "Conspiracy Theories"]


def norm(text: str) -> str:
    text = unicodedata.normalize("NFC", text or "")
    return " ".join(text.split()).strip().strip("\"'„“”«» ").strip()


def same_family(category: str) -> str:
    return "Latent Antisemitism" if category == "Structural Antisemitism" else category


def quality(pairs: list[tuple[str, str]]) -> str:
    n = len(pairs)
    if not n:
        return "no rows"
    exact = sum(g == p for g, p in pairs)
    pos = [(g, p) for g, p in pairs if g != CLEAN]
    neg = [(g, p) for g, p in pairs if g == CLEAN]
    caught = sum(p != CLEAN for _, p in pos)
    alarms = sum(p != CLEAN for _, p in neg)
    f1 = []
    for c in CATEGORIES:
        support = sum(g == c for g, _ in pairs)
        if support >= 5:
            said = sum(p == c for _, p in pairs)
            hit = sum(g == c and p == c for g, p in pairs)
            f1.append(2 * hit / (support + said))
    return (f"n={n:3d}  yes/no right {100 * (caught + len(neg) - alarms) / n:5.1f}%"
            f" | catches antisemitic {100 * caught / max(len(pos), 1):5.1f}%"
            f" | false alarm on clean {100 * alarms / max(len(neg), 1):5.1f}%"
            f" | exact category {100 * exact / n:5.1f}% | macroF1 {sum(f1) / max(len(f1), 1):.2f}"
            f" | says Latent {100 * sum(p == 'Latent Antisemitism' for _, p in pairs) / n:4.1f}%")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--split", required=True, choices=["dev", "held", "random_flagged"])
    ap.add_argument("--stored", action="store_true")
    ap.add_argument("files", nargs="*")
    args = ap.parse_args()
    rows = {r["id"]: r for r in map(json.loads, (ROOT / "evalset.jsonl").open(encoding="utf-8"))
            if r["split"] == args.split}
    answered_by_all = set(rows)
    results = {}
    for name in args.files:
        recs = {r["id"]: r for r in map(json.loads, Path(name).open(encoding="utf-8")) if r["id"] in rows}
        results[Path(name).stem] = recs
        answered_by_all &= {i for i, r in recs.items() if "answer" in r}

    stored = {}
    if args.stored:
        db = sqlite3.connect(f"file:{ROOT.parent / 'spot_ops.sqlite3'}?immutable=1", uri=True)
        for item, final, trace in db.execute(
                "select item_number, assigned_category, analysis_trace_json from run_rows "
                "where run_id='full-62024-tev-20261117'"):
            votes = (json.loads(trace or "{}").get("trinity") or {}).get("initial_proposals") or []
            qwen = next((v["category"] for v in votes if "qwen" in v["model"]), None)
            stored[str(item)] = {"SPOT final (stored)": final, "qwen first vote, SPOT prompt (stored)": qwen,
                                 "complete": len(votes) == 3}
        have = {i for i, r in rows.items() if stored.get(r["item"], {}).get("complete")}
        answered_by_all &= have

    if args.split != "random_flagged":
        print(f"== against the AI reference, same {len(answered_by_all)} posts for every line ({args.split})")
        for name, recs in results.items():
            print(f"{name:34s}", quality([(rows[i]["reference"], recs[i]["answer"]["category"]) for i in answered_by_all]))
        if args.stored:
            for label in ("SPOT final (stored)", "qwen first vote, SPOT prompt (stored)"):
                print(f"{label[:34]:34s}", quality([(rows[i]["reference"], stored[rows[i]['item']][label]) for i in answered_by_all]))
        print(f"{'always say Not Antisemitic':34s}", quality([(rows[i]["reference"], CLEAN) for i in answered_by_all]))

    print(f"\n== behaviour, speed and agreement with THEIR flag (agreement is not accuracy)")
    for name, recs in results.items():
        vals = list(recs.values())
        good = [r for r in vals if "answer" in r]
        if not good:
            print(name, "no usable answers")
            continue
        grounded = long_quote = 0
        for r in good:
            quote, post = norm(r["answer"]["quote"]), norm(rows[r["id"]]["text"])
            ok = len(quote) >= 3 and quote.lower() in post.lower()
            grounded += ok
            long_quote += ok and len(post) > 200 and len(quote) > 0.8 * len(post)
        reasons = Counter(norm(r["answer"]["reason"]) for r in good)
        flagged = [r for r in good if rows[r["id"]]["their"]]
        yn = sum((rows[r["id"]]["their"] != CLEAN) == (r["answer"]["category"] != CLEAN) for r in flagged)
        cat = sum(same_family(rows[r["id"]]["their"]) == r["answer"]["category"] for r in flagged)
        unsure = sum(bool(r["answer"]["unsure"]) for r in good)
        to_round2 = sum(bool(r["answer"]["unsure"]) or same_family(rows[r["id"]]["their"]) != r["answer"]["category"] for r in flagged)
        secs = sorted(r["seconds"] for r in good if r.get("load_s", 0) < 5)
        print(f"{name}: rows {len(vals)}, unusable {len(vals) - len(good)}")
        print(f"   quote found in post {100 * grounded / len(good):.1f}% (near-whole long post quoted: {long_quote})"
              f" | distinct reasons {100 * len(reasons) / len(good):.1f}% (most repeated {reasons.most_common(1)[0][1]}x)"
              f" | unsure {100 * unsure / len(good):.1f}%")
        print(f"   their flag: same yes/no {100 * yn / max(len(flagged), 1):.1f}% | same category {100 * cat / max(len(flagged), 1):.1f}%"
              f" | would go to round 2 (different or unsure) {100 * to_round2 / max(len(flagged), 1):.1f}%")
        if secs:
            print(f"   seconds per row: mean {statistics.mean(secs):.1f} | median {secs[len(secs) // 2]:.1f}"
                  f" | p90 {secs[int(len(secs) * 0.9)]:.1f} | max {secs[-1]:.1f}"
                  f" | output tokens median {sorted(r['out_tokens'] for r in good)[len(good) // 2]}")


if __name__ == "__main__":
    main()
