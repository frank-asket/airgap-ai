#!/usr/bin/env python3
"""Generate the synthetic finance and healthcare PDFs used by the demo guide."""

import argparse
from pathlib import Path

from app.demo_corpus import DEMO_DOCUMENTS, build_pdf


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("../../demo-artifacts"),
        help="Directory where generated PDFs will be written.",
    )
    parser.add_argument(
        "--industry",
        choices=("all", "finance", "healthcare"),
        default="all",
        help="Generate one industry corpus or both.",
    )
    args = parser.parse_args()
    output_dir = args.output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    documents = [
        item
        for item in DEMO_DOCUMENTS
        if args.industry == "all" or item.industry == args.industry
    ]
    for document in documents:
        destination = output_dir / document.filename
        destination.write_bytes(build_pdf(document))
        print(f"Generated {destination}")
    print(f"Generated {len(documents)} synthetic PDFs in {output_dir}")


if __name__ == "__main__":
    main()
