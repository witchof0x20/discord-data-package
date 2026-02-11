"""Insight: geographic footprint from Discord usage locations."""

import datetime
from collections import defaultdict
from zipfile import ZipFile

from .base import Insight


class Geography(Insight):
    name = "geography"
    description = "Geographic footprint — where you've used Discord from over time"

    def run(self, zip_file: ZipFile) -> None:
        event_files = self.find_files(zip_file, "activity/reporting/events-*.json")
        if not event_files:
            event_files = self.find_files(zip_file, "activity/tns/events-*.json")
        if not event_files:
            print("No activity events found.")
            return

        # (city, region, country) -> set of year-month strings
        locations: dict[tuple[str, str, str], set[str]] = defaultdict(set)
        # Also track timezone changes
        timezones: dict[str, set[str]] = defaultdict(set)  # tz -> months

        print("Reading events (this may take a few minutes for large exports)...")

        event_count = 0
        for path in sorted(event_files):
            for row in self.iter_ndjson(zip_file, path):
                event_count += 1
                city = row.get("city")
                country = row.get("country_code")
                day_utc = row.get("_day_utc")

                if not (city and country and day_utc):
                    continue

                try:
                    dt = datetime.datetime.fromisoformat(day_utc)
                    month = dt.strftime("%Y-%m")
                except ValueError:
                    continue

                region = row.get("region_code", "")
                locations[(city, region, country)].add(month)

                tz = row.get("time_zone")
                if tz:
                    timezones[tz].add(month)

        print(f"Processed {event_count:,} events.\n")

        if not locations:
            print("No geographic data found in events.")
            return

        sorted_locs = sorted(locations.items(), key=lambda x: -len(x[1]))

        print(f"Unique locations: {len(sorted_locs)}\n")

        # Primary locations (>= 3 months)
        primary = [(loc, months) for loc, months in sorted_locs if len(months) >= 3]
        if primary:
            print("Primary locations (3+ months):")
            for (city, region, country), months in primary:
                region_str = f", {region}" if region else ""
                print(f"  {city}{region_str}, {country} — {len(months)} months ({min(months)} to {max(months)})")
            print()

        # Transient locations (< 3 months)
        transient = [(loc, months) for loc, months in sorted_locs if len(months) < 3]
        if transient:
            print(f"Other locations ({len(transient)}):")
            for (city, region, country), months in transient:
                region_str = f", {region}" if region else ""
                month_list = ", ".join(sorted(months))
                print(f"  {city}{region_str}, {country} — {month_list}")
            print()

        # Timezone summary
        if timezones:
            print("Timezones used:")
            for tz, months in sorted(timezones.items(), key=lambda x: -len(x[1])):
                print(f"  {tz} — {len(months)} months")
