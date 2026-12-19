"""Make a CSV of 10,000 articles from the provided CSV of 1,000, for the measurement.

Run as: python3 scripts/make_articles_10k.py

It needs the Python standard library only. It reads data/seed/articles.csv and
writes scratch/seed10k/articles.csv (`scratch/` is not in the repo).

The rows 1-1000 are the rows of the provided CSV. Each later row is a copy of
one of them with a new id, a later date, and one more sentence with a number
at the end of the body, so that every body is another text and gets a vector
of its own. The output is the same on every run.
"""

import argparse
import csv
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
COLUMNS = ["id", "title", "content", "author", "category", "published_at"]
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--rows", type=int, default=10_000)
    parser.add_argument(
        "--source", type=Path, default=ROOT / "data" / "seed" / "articles.csv"
    )
    parser.add_argument(
        "--out", type=Path, default=ROOT / "scratch" / "seed10k" / "articles.csv"
    )
    args = parser.parse_args()

    with open(args.source, newline="", encoding="utf-8") as f:
        source = list(csv.DictReader(f))
    if args.rows < len(source):
        parser.error(f"--rows must be {len(source)} or more")

    args.out.parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(source)

        next_id = max(int(row["id"]) for row in source) + 1
        for new_id in range(next_id, next_id + args.rows - len(source)):
            n = new_id - next_id
            original = source[n % len(source)]
            copy = n // len(source) + 1
            published_at = datetime.strptime(
                original["published_at"], DATE_FORMAT
            ) + timedelta(days=copy, minutes=copy)
            writer.writerow(
                {
                    "id": new_id,
                    "title": original["title"],
                    "content": (
                        f"{original['content']} This is copy {copy} of "
                        f"article {original['id']}, with the number {new_id}."
                    ),
                    "author": original["author"],
                    "category": original["category"],
                    "published_at": published_at.strftime(DATE_FORMAT),
                }
            )

    print(f"wrote {args.rows} rows to {args.out}")


if __name__ == "__main__":
    main()
