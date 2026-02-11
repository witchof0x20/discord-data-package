from collections import defaultdict
from zipfile import ZipFile

from .base import Insight

# Known Discord age bracket labels and their midpoints.
# These may need updating if Discord changes their model's buckets.
AGE_BRACKET_MIDPOINTS = {
    "13-17": 15,
    "18-24": 21,
    "25-34": 29.5,
    "35-44": 39.5,
    "45-54": 49.5,
    "55-64": 59.5,
    "65+": 70,
}


def parse_midpoint(label: str) -> float | None:
    """Try to extract a midpoint from an age bracket label."""
    if label in AGE_BRACKET_MIDPOINTS:
        return AGE_BRACKET_MIDPOINTS[label]
    # Try parsing "N-M" format
    parts = label.replace("+", "").split("-")
    try:
        nums = [float(p) for p in parts if p]
        if len(nums) == 2:
            return (nums[0] + nums[1]) / 2
        if len(nums) == 1:
            return nums[0]
    except ValueError:
        pass
    return None


class AgeEstimation(Insight):
    name = "age_estimation"
    description = "Compute expected age from Discord's age prediction probabilities over time"

    def run(self, zip_file: ZipFile) -> None:
        event_files = self.find_files(zip_file, "activity/analytics/events-*.json")
        if not event_files:
            print("No analytics data found (activity/analytics/events-*.json).")
            print()
            print("To get this data:")
            print("  1. Open Discord Settings > Privacy & Safety")
            print('  2. Enable "Use data to improve Discord"')
            print("  3. Request a new data export")
            print("  4. Wait up to 30 days for it to arrive")
            return

        # Collect age predictions grouped by date
        # Each entry: {date: {label: probability}}
        predictions_by_date: dict[str, dict[str, float]] = defaultdict(dict)
        model_versions = set()

        for path in sorted(event_files):
            for row in self.iter_ndjson(zip_file, path):
                stat = row.get("stat", "")
                if stat.lower() != "age":
                    continue
                date = row.get("date", "unknown")
                label = row.get("label", "")
                value = row.get("value", 0)
                model_version = row.get("model_version")
                if model_version:
                    model_versions.add(model_version)
                try:
                    predictions_by_date[date][label] = float(value)
                except (ValueError, TypeError):
                    continue

        if not predictions_by_date:
            print("Analytics files found but no age prediction entries detected.")
            print("The data may use a different format or stat name.")
            return

        # Compute E[age] for each date
        dates = sorted(predictions_by_date.keys())
        expected_ages = []

        print(f"Found {len(dates)} age prediction snapshot(s)")
        if model_versions:
            print(f"Model version(s): {', '.join(sorted(model_versions))}")
        print()

        for date in dates:
            dist = predictions_by_date[date]
            e_age = 0.0
            total_prob = 0.0
            print(f"  {date}:")
            for label, prob in sorted(dist.items()):
                midpoint = parse_midpoint(label)
                mid_str = f" (midpoint={midpoint})" if midpoint else ""
                print(f"    {label}: {prob:.4f}{mid_str}")
                if midpoint is not None:
                    e_age += midpoint * prob
                    total_prob += prob

            if total_prob > 0:
                e_age /= total_prob
                expected_ages.append(e_age)
                print(f"    -> E[age] = {e_age:.1f}")
            else:
                expected_ages.append(None)
                print("    -> Could not compute E[age] (no recognized brackets)")
            print()

        # Plot if we have multiple data points
        valid = [(d, a) for d, a in zip(dates, expected_ages) if a is not None]
        if len(valid) >= 2:
            import matplotlib.pyplot as plt

            plot_dates, plot_ages = zip(*valid)
            fig, ax = plt.subplots(figsize=(10, 5))
            ax.plot(range(len(plot_ages)), plot_ages, "o-", markersize=6)
            ax.set_xticks(range(len(plot_dates)))
            ax.set_xticklabels(plot_dates, rotation=45, ha="right")
            ax.set_ylabel("E[age]")
            ax.set_title("Discord's Age Estimate Over Time")
            ax.grid(True, alpha=0.3)
            fig.tight_layout()
            plt.savefig("age_estimation.png", dpi=150)
            print("Plot saved to age_estimation.png")
            plt.show()
        elif len(valid) == 1:
            print(f"Only one data point — E[age] = {valid[0][1]:.1f} on {valid[0][0]}")
