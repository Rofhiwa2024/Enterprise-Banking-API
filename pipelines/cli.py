import argparse
import json
from pathlib import Path

from app.database import SessionLocal
from pipelines.export import export_data
from pipelines.reconcile import reconcile


def main() -> int:
    parser = argparse.ArgumentParser(description="Export and reconcile banking data")
    subparsers = parser.add_subparsers(dest="command", required=True)

    export_parser = subparsers.add_parser(
        "export", help="Export redacted ledger and accounts"
    )
    export_parser.add_argument("--format", choices=("jsonl", "csv"), default="jsonl")
    export_parser.add_argument("--output-dir", type=Path, default=Path("data/exports"))

    reconcile_parser = subparsers.add_parser(
        "reconcile", help="Check ledger and balances"
    )
    reconcile_parser.add_argument(
        "--report", type=Path, default=Path("reconciliation.json")
    )

    args = parser.parse_args()
    with SessionLocal() as session:
        if args.command == "export":
            paths = export_data(session, args.output_dir, args.format)
            print(json.dumps({"exported": [str(path) for path in paths]}))
            return 0

        report = reconcile(session)
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(report, indent=2))
        return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
