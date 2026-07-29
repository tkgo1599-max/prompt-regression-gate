"""pregate command line interface.

Subcommands:
  run              run the suite and write a results JSON
  gate             run the suite, compare to baseline, exit 1 on regression
  update-baseline  run the suite and overwrite the baseline file
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from pregate import __version__
from pregate.baseline import BaselineError, compare, load_baseline, save_baseline
from pregate.config import ConfigError, load_config
from pregate.engine import SuiteError, run_suite
from pregate.logutil import get_logger
from pregate.providers import ProviderError, build_provider

log = get_logger("pregate.cli")

EXIT_OK = 0
EXIT_REGRESSION = 1
EXIT_USAGE = 2


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="pregate", description=__doc__)
    parser.add_argument("--version", action="version", version=f"pregate {__version__}")
    parser.add_argument(
        "-c", "--config", default="pregate.yaml", help="path to config YAML (default: %(default)s)"
    )
    sub = parser.add_subparsers(dest="command", required=True)
    run_p = sub.add_parser("run", help="run the suite and write results JSON")
    run_p.add_argument(
        "-o", "--output", default=None, help="results path (default: results/run.json)"
    )
    sub.add_parser("gate", help="run suite, compare to baseline, exit 1 on regression")
    sub.add_parser("update-baseline", help="run the suite and overwrite the baseline")
    return parser


def _execute(cfg):
    provider = build_provider(cfg)
    return run_suite(cfg.suite_path, provider)


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    try:
        cfg = load_config(args.config if Path(args.config).exists() else None)
        cfg.validate()
    except ConfigError as exc:
        log.error("config error", extra={"ctx_error": str(exc)})
        return EXIT_USAGE

    try:
        if args.command == "run":
            result = _execute(cfg)
            out_path = Path(args.output or Path(cfg.results_dir) / "run.json")
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(
                json.dumps(result.to_dict(), indent=2) + "\n", encoding="utf-8"
            )
            print(f"results written to {out_path}")
            return EXIT_OK

        if args.command == "update-baseline":
            result = _execute(cfg)
            if result.errors:
                log.error(
                    "refusing to write baseline from a run with provider errors",
                    extra={"ctx_errors": result.errors},
                )
                return EXIT_USAGE
            save_baseline(result, cfg.baseline_path)
            print(f"baseline written to {cfg.baseline_path}")
            return EXIT_OK

        if args.command == "gate":
            result = _execute(cfg)
            try:
                baseline = load_baseline(cfg.baseline_path)
            except BaselineError as exc:
                if cfg.fail_on_missing_baseline:
                    log.error("baseline error", extra={"ctx_error": str(exc)})
                    return EXIT_USAGE
                print("no baseline; gate passes vacuously")
                return EXIT_OK
            regressions = compare(
                result, baseline, cfg.tolerance, cfg.per_case_tolerance
            )
            print(f"suite: {cfg.suite_path}")
            print(f"cases: {result.n_cases}  provider errors: {result.errors}")
            for check, score in result.mean_scores.items():
                base = baseline["mean_scores"].get(check)
                base_str = f"{base:.4f}" if base is not None else "n/a"
                print(f"  {check}: current {score:.4f}  baseline {base_str}")
            if result.errors:
                print("GATE: FAIL (provider errors are treated as failures)")
                return EXIT_REGRESSION
            if regressions:
                print(f"GATE: FAIL ({len(regressions)} regression(s))")
                for reg in regressions:
                    print("  " + reg.describe())
                return EXIT_REGRESSION
            print("GATE: PASS")
            return EXIT_OK

    except (SuiteError, ProviderError) as exc:
        log.error("run failed", extra={"ctx_error": str(exc)})
        return EXIT_USAGE

    return EXIT_USAGE


if __name__ == "__main__":
    sys.exit(main())
