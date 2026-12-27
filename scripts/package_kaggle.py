from __future__ import annotations

import argparse
from pathlib import Path

from safegate.pipeline.package import create_kaggle_package


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, default=Path("data/ppe"))
    parser.add_argument("--output", type=Path, default=Path("dist/kaggle_package"))
    args = parser.parse_args()
    project = Path(__file__).resolve().parents[1]
    output = args.output.resolve()
    inbox = (project / "data/inbox").resolve()
    if project not in output.parents or output.is_relative_to(inbox) or inbox.is_relative_to(output):
        parser.error("Package output must be inside the project and outside the inbox")
    print(create_kaggle_package(project, args.dataset, output))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
