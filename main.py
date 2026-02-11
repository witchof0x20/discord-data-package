import argparse
import sys
from zipfile import ZipFile

import insights


def main():
    parser = argparse.ArgumentParser(description="Extract insights from a Discord data package")
    parser.add_argument("zipfile", help="Path to Discord data package zip")
    parser.add_argument("--list", action="store_true", help="List available insights")
    parser.add_argument("--insight", type=str, help="Run a specific insight by name")
    args = parser.parse_args()

    available = insights.list_insights()

    if args.list:
        print("Available insights:")
        for name, ins in sorted(available.items()):
            print(f"  {name}: {ins.description}")
        return

    with ZipFile(args.zipfile) as zf:
        if args.insight:
            if args.insight not in available:
                print(f"Unknown insight: {args.insight}")
                print(f"Available: {', '.join(sorted(available))}")
                sys.exit(1)
            insights.run_insight(args.insight, zf)
        else:
            for name in sorted(available):
                ins = available[name]
                print(f"=== {name}: {ins.description} ===")
                print()
                ins.run(zf)
                print()


if __name__ == "__main__":
    main()
