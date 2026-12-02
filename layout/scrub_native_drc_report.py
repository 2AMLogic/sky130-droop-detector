"""Normalize allowed host paths in a native DRC JSON report and reject others."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from klayout_tools.env_provenance import find_absolute_path_fields


def scrub_report(
    path: str | Path,
    *,
    deck: str | None = None,
    pdk_root: str | None = None,
) -> None:
    report_path = Path(path)
    with report_path.open(encoding="utf-8") as handle:
        report = json.load(handle)

    environment = report["environment"]
    binary = Path(environment["klayout_binary"])
    environment["klayout_binary"] = f"<KLAYOUT_BIN_DIR>/{binary.name}"

    # klt leaves the absolute deck path when the active symlink points outside the root.
    if deck is not None and pdk_root is not None and report["deck"] == deck:
        report["deck"] = f"$PDK_ROOT/{Path(deck).relative_to(pdk_root).as_posix()}"

    remaining = find_absolute_path_fields(report)
    if remaining:
        raise SystemExit(f"absolute host path(s) still in {path}: {remaining}")

    with report_path.open("w", encoding="utf-8") as handle:
        handle.write(json.dumps(report, indent=2) + "\n")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "report",
        help="Path to the native DRC JSON report to normalize and validate in place.",
    )
    parser.add_argument(
        "--deck",
        default=None,
        help="Selected absolute deck path to normalize relative to --pdk-root.",
    )
    parser.add_argument(
        "--pdk-root",
        default=None,
        help="PDK root directory used to normalize --deck as $PDK_ROOT/<rel>.",
    )
    args = parser.parse_args(argv)
    if (args.deck is not None or args.pdk_root is not None) and (
        not args.deck or not args.pdk_root
    ):
        parser.error(
            "--deck and --pdk-root must both be non-empty when either is given"
        )
    scrub_report(args.report, deck=args.deck, pdk_root=args.pdk_root)


if __name__ == "__main__":
    main()
