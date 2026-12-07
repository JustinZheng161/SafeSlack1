"""English-language helper.


----------
SCI ""，""（p-hacking）。





----
    python -m safeslack.prereg create --group main30 \

        --metric delivered --secondary min_slack_eff --seeds 30 --tl 10

    python -m safeslack.prereg status --group main30



"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import sys

PREREG_DIR = os.path.join("experiments", "prereg")


def canonical(config: dict) -> str:
    """English-language helper."""
    return json.dumps(config, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def config_hash(config: dict) -> str:
    return hashlib.sha256(canonical(config).encode("utf8")).hexdigest()[:16]


def path_for(group: str, directory: str | None = None) -> str:
    return os.path.join(directory or PREREG_DIR, f"{group}.json")


def create(group: str, config: dict, *, hypothesis: str, metric: str,
           secondary: str = "", seeds=(), tl=None, directory: str | None = None,
           note: str = "") -> dict:
    """English-language helper."""
    target = path_for(group, directory)
    if os.path.exists(target):
        raise FileExistsError(
            f"{target} 。——。")
    record = {
        "schema": 1,
        "group": group,
        "created_at": dt.date.today().isoformat(),
        "hash_algo": "sha256:16",
        "config": config,
        "config_hash": config_hash(config),
        "hypothesis": hypothesis,
        "primary_metric": metric,
        "secondary_metric": secondary,
        "seeds": list(seeds),
        "tl": tl,
        "note": note,
    }
    os.makedirs(os.path.dirname(target) or ".", exist_ok=True)
    with open(target, "w", encoding="utf8") as handle:
        json.dump(record, handle, ensure_ascii=False, indent=2)
    return record


def load(group: str, directory: str | None = None) -> dict | None:
    target = path_for(group, directory)
    if not os.path.exists(target):
        return None
    with open(target, encoding="utf8") as handle:
        return json.load(handle)


def check(group: str, config: dict, directory: str | None = None) -> dict:
    """English-language helper."""
    record = load(group, directory)
    actual = config_hash(config)
    if record is None:
        return {"status": "missing", "hash": actual, "expected": None,
                "file": path_for(group, directory)}
    expected = record.get("config_hash")
    return {
        "status": "confirmed" if expected == actual else "exploratory",
        "hash": actual,
        "expected": expected,
        "file": path_for(group, directory),
    }


def _main(argv=None):
    parser = argparse.ArgumentParser(description="preregistration: fix hypotheses and primary metric before experiments")
    sub = parser.add_subparsers(dest="cmd", required=True)

    create_p = sub.add_parser("create", help="create a preregistration (do not overwrite)")
    create_p.add_argument("--group", required=True)
    create_p.add_argument("--hypothesis", required=True)
    create_p.add_argument("--metric", required=True, help="primary metric, e.g. delivered")
    create_p.add_argument("--secondary", default="", help="secondary metric, e.g. min_slack_eff")
    create_p.add_argument("--seeds", type=int, default=0, help="number of seeds (0 = default)")
    create_p.add_argument("--tl", type=float, default=None)
    create_p.add_argument("--config", default="", help="override config JSON (default: derived from group)")
    create_p.add_argument("--note", default="")

    status_p = sub.add_parser("status", help="check preregistration status of a group")
    status_p.add_argument("--group", required=True)
    status_p.add_argument("--config", default="", help="config JSON for verification; default reads <group>.config.json")

    args = parser.parse_args(argv)
    if args.cmd == "create":
        config = {}
        if args.config:
            with open(args.config, encoding="utf8") as handle:
                config = json.load(handle)
        record = create(args.group, config, hypothesis=args.hypothesis,
                        metric=args.metric, secondary=args.secondary,
                        seeds=range(args.seeds) if args.seeds else (), tl=args.tl,
                        note=args.note)
        print(f"written to {path_for(args.group)}  config_hash={record['config_hash']}")
        return 0
    config_path = args.config or os.path.join(PREREG_DIR, f"{args.group}.config.json")
    if not os.path.exists(config_path):
        print(json.dumps({"status": "missing", "config": config_path}, ensure_ascii=False, indent=2))
        return 1
    with open(config_path, encoding="utf8") as handle:
        config = json.load(handle)
    result = check(args.group, config)
    result["config"] = config_path
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["status"] == "confirmed" else 1


if __name__ == "__main__":
    sys.exit(_main())
