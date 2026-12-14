"""Second round on disputed posts only: does a second look that sees both proposals help?

A post is disputed when the round-1 category differs from the incoming flag, or round 1 was unsure.
The two proposed categories are shown without saying which came from whom and without reasons, in an
order fixed by a hash of the row id, so neither source is favoured. This prompt was written once and was
not tuned on any results.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import time

import bench

ROOT = bench.ROOT
SECOND = """
Two earlier checks proposed different or uncertain categories for this post. Either, both or neither may be right. Do not prefer a proposal because of its position. Test each proposal against the rules above using only what the post shows, then give your own decision.
Proposal one: {first}
Proposal two: {second}
"""


def family(category: str) -> str:
    return "Latent Antisemitism" if category == "Structural Antisemitism" else category


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--model", default="qwen3.8:27b")
    ap.add_argument("--split", default="held")
    ap.add_argument("--budget", type=int, default=540)
    args = ap.parse_args()
    rows = {r["id"]: r for r in map(json.loads, (ROOT / "evalset.jsonl").open(encoding="utf-8"))
            if r["split"] == args.split}
    name = args.model.replace(":", "-")
    first = {r["id"]: r for r in map(json.loads, (ROOT / "results" / f"{name}__P1.jsonl").open(encoding="utf-8"))
             if r["id"] in rows and "answer" in r}
    disputed = [i for i, r in sorted(first.items())
                if rows[i]["their"] and (r["answer"]["unsure"] or family(rows[i]["their"]) != r["answer"]["category"])]
    out = ROOT / "results" / f"round2__{name}__{args.split}.jsonl"
    done = {json.loads(line)["id"] for line in out.open(encoding="utf-8")} if out.exists() else set()
    # hash order, so a run cut short by its time budget is still a random sample of the disputed posts
    todo = sorted((i for i in disputed if i not in done), key=lambda i: hashlib.sha256(("order" + i).encode()).hexdigest())
    started, finished = time.time(), 0
    with out.open("a", encoding="utf-8") as fh:
        for i in todo:
            if time.time() - started > args.budget:
                break
            pair = [family(rows[i]["their"]), first[i]["answer"]["category"]]
            if int(hashlib.sha256(i.encode()).hexdigest(), 16) % 2:
                pair.reverse()
            prompt = (bench.BASE + SECOND.format(first=pair[0], second=pair[1]) + bench.TAIL
                      + json.dumps(rows[i]["text"], ensure_ascii=False))
            t0 = time.time()
            raw = bench.call(args.model, prompt)
            record = {"id": i, "seconds": round(time.time() - t0, 2)}
            try:
                record["answer"] = json.loads(raw["response"])
                assert record["answer"]["category"] in bench.CATEGORIES
            except Exception:
                record.pop("answer", None)
                record["parse_error"] = str(raw.get("response", ""))[:400]
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")
            fh.flush()
            finished += 1
    out.chmod(0o600)
    print(f"disputed {len(disputed)} of {len(first)} | did {finished} in {time.time() - started:.0f}s"
          f" | left {len(todo) - finished}")

    second = {r["id"]: r for r in map(json.loads, out.open(encoding="utf-8")) if "answer" in r}
    if args.split == "random_flagged":
        return
    clean = "Not Antisemitic"
    both = [i for i in disputed if i in second]

    def line(label, ids, pick):
        n = len(ids)
        yn = sum((pick(i) != clean) == (rows[i]["reference"] != clean) for i in ids)
        ex = sum(pick(i) == rows[i]["reference"] for i in ids)
        pos = [i for i in ids if rows[i]["reference"] != clean]
        neg = [i for i in ids if rows[i]["reference"] == clean]
        print(f"  {label:34s} yes/no right {100 * yn / n:5.1f}% | exact {100 * ex / n:5.1f}%"
              f" | catches {100 * sum(pick(i) != clean for i in pos) / max(len(pos), 1):5.1f}%"
              f" | false alarm {100 * sum(pick(i) != clean for i in neg) / max(len(neg), 1):5.1f}%")

    print(f"on the {len(both)} disputed posts, against the AI reference:")
    line("their flag", both, lambda i: family(rows[i]["their"]))
    line("round 1", both, lambda i: first[i]["answer"]["category"])
    line("round 2", both, lambda i: second[i]["answer"]["category"])
    everything = [i for i in first if i in second or i not in disputed]
    print(f"on all {len(everything)} posts:")
    line("one round only", everything, lambda i: first[i]["answer"]["category"])
    line("two rounds", everything, lambda i: second[i]["answer"]["category"] if i in second else first[i]["answer"]["category"])
    changed = sum(second[i]["answer"]["category"] != first[i]["answer"]["category"] for i in both)
    secs = sorted(second[i]["seconds"] for i in both)
    print(f"  round 2 changed round 1 on {changed}/{len(both)} | seconds median {secs[len(secs) // 2]:.1f}")


if __name__ == "__main__":
    main()
