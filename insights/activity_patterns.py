"""Combined insight: activity heatmap, sleep schedule, session/platform patterns."""

import datetime
from collections import Counter, defaultdict
from zipfile import ZipFile

from .base import Insight

DAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def parse_ts(raw):
    """Parse event timestamp (has extra surrounding quotes)."""
    return datetime.datetime.fromisoformat(raw.strip('"'))


class ActivityPatterns(Insight):
    name = "activity_patterns"
    description = "Activity heatmap, sleep schedule, and session/platform breakdown"

    def run(self, zip_file: ZipFile) -> None:
        event_files = self.find_files(zip_file, "activity/reporting/events-*.json")
        if not event_files:
            event_files = self.find_files(zip_file, "activity/tns/events-*.json")
        if not event_files:
            print("No activity events found.")
            return

        # Single-pass collectors
        msg_hours = Counter()  # (day_of_week, hour) -> count
        day_first_last = {}  # date -> (first_hour_decimal, last_hour_decimal)
        session_starts = {}  # session_id -> (ts, os, browser)
        session_durations = []  # (seconds, os, browser)
        platform_counter = Counter()  # os -> count
        event_count = 0

        print("Reading events (this may take a few minutes for large exports)...")

        for path in sorted(event_files):
            for row in self.iter_ndjson(zip_file, path):
                event_count += 1
                event_type = row.get("event_type", "")

                # Sleep: track first/last activity per day from precise timestamp
                ts_raw = row.get("timestamp")
                if ts_raw:
                    try:
                        ts = parse_ts(ts_raw)
                        date_key = ts.date()
                        hour_dec = ts.hour + ts.minute / 60
                        if date_key not in day_first_last:
                            day_first_last[date_key] = (hour_dec, hour_dec)
                        else:
                            first, last = day_first_last[date_key]
                            day_first_last[date_key] = (
                                min(first, hour_dec),
                                max(last, hour_dec),
                            )
                    except (ValueError, AttributeError):
                        pass

                # Heatmap: count send_message by (dow, hour) from _hour_utc
                if event_type == "send_message":
                    hour_utc = row.get("_hour_utc")
                    if hour_utc:
                        try:
                            dt = datetime.datetime.fromisoformat(hour_utc)
                            msg_hours[(dt.weekday(), dt.hour)] += 1
                        except ValueError:
                            pass

                # Sessions
                if event_type == "session_start":
                    os_name = row.get("os", "Unknown")
                    browser = row.get("browser", "Unknown")
                    platform_counter[os_name] += 1
                    sid = row.get("session")
                    if sid and ts_raw:
                        try:
                            session_starts[sid] = (parse_ts(ts_raw), os_name, browser)
                        except ValueError:
                            pass
                elif event_type == "session_end":
                    sid = row.get("session")
                    if sid and sid in session_starts and ts_raw:
                        try:
                            end_ts = parse_ts(ts_raw)
                            start_ts, os_name, browser = session_starts.pop(sid)
                            dur = (end_ts - start_ts).total_seconds()
                            if 0 < dur < 86400 * 7:
                                session_durations.append((dur, os_name, browser))
                        except ValueError:
                            pass

        print(f"Processed {event_count:,} events.\n")

        self._heatmap(msg_hours)
        self._sleep(day_first_last)
        self._sessions(platform_counter, session_durations)

    def _heatmap(self, msg_hours):
        if not msg_hours:
            print("No message data for heatmap.\n")
            return

        import matplotlib.pyplot as plt
        import numpy as np

        grid = np.zeros((7, 24))
        for (dow, hour), count in msg_hours.items():
            grid[dow, hour] = count

        fig, ax = plt.subplots(figsize=(14, 4))
        im = ax.imshow(grid, aspect="auto", cmap="YlOrRd", interpolation="nearest")
        ax.set_yticks(range(7))
        ax.set_yticklabels(DAY_NAMES)
        ax.set_xticks(range(24))
        ax.set_xticklabels([f"{h:02d}" for h in range(24)])
        ax.set_xlabel("Hour (UTC)")
        ax.set_title("Messages Sent — Day of Week vs Hour")
        fig.colorbar(im, ax=ax, label="Messages")
        fig.tight_layout()
        plt.savefig("activity_heatmap.png", dpi=150)
        print("Heatmap saved to activity_heatmap.png")
        plt.close()

        top = sorted(msg_hours.items(), key=lambda x: -x[1])[:5]
        print("Top 5 most active hours:")
        for (dow, hour), count in top:
            print(f"  {DAY_NAMES[dow]} {hour:02d}:00 UTC — {count:,} messages")
        print(f"Total messages: {sum(msg_hours.values()):,}\n")

    def _sleep(self, day_first_last):
        if len(day_first_last) < 14:
            print("Not enough daily data for sleep analysis.\n")
            return

        import matplotlib.pyplot as plt
        import numpy as np

        dates = sorted(day_first_last.keys())
        wake_times = [day_first_last[d][0] for d in dates]
        sleep_times = [day_first_last[d][1] for d in dates]

        fig, ax = plt.subplots(figsize=(14, 5))
        ax.scatter(range(len(dates)), wake_times, s=1, alpha=0.3, color="orange")
        ax.scatter(range(len(dates)), sleep_times, s=1, alpha=0.3, color="royalblue")

        # Smoothed rolling average
        window = min(30, len(dates) // 4)
        if window >= 3:
            kernel = np.ones(window) / window
            wake_smooth = np.convolve(wake_times, kernel, mode="valid")
            sleep_smooth = np.convolve(sleep_times, kernel, mode="valid")
            offset = window // 2
            smooth_x = range(offset, offset + len(wake_smooth))
            ax.plot(smooth_x, wake_smooth, color="orange", lw=2, label=f"First activity ({window}-day avg)")
            ax.plot(smooth_x, sleep_smooth, color="royalblue", lw=2, label=f"Last activity ({window}-day avg)")

        n_labels = min(12, len(dates))
        step = max(1, len(dates) // n_labels)
        tick_pos = list(range(0, len(dates), step))
        ax.set_xticks(tick_pos)
        ax.set_xticklabels([str(dates[i]) for i in tick_pos], rotation=45, ha="right")
        ax.set_ylabel("Hour (UTC)")
        ax.set_yticks(range(0, 25, 2))
        ax.set_ylim(0, 24)
        ax.set_title("Daily Activity Window — First & Last Activity (UTC)")
        ax.legend()
        ax.grid(True, alpha=0.3)
        fig.tight_layout()
        plt.savefig("sleep_schedule.png", dpi=150)
        print("Sleep schedule saved to sleep_schedule.png")
        plt.close()

        wake_arr = np.array(wake_times)
        sleep_arr = np.array(sleep_times)

        def fmt_hour(h):
            return f"{int(h):02d}:{int((h % 1) * 60):02d}"

        print(f"Average first activity: {fmt_hour(np.mean(wake_arr))} UTC")
        print(f"Average last activity:  {fmt_hour(np.mean(sleep_arr))} UTC")
        print(f"Days tracked: {len(dates)} ({dates[0]} to {dates[-1]})\n")

    def _sessions(self, platform_counter, session_durations):
        if not platform_counter:
            print("No session data found.\n")
            return

        import matplotlib.pyplot as plt
        import numpy as np

        print("Sessions by platform:")
        for os_name, count in platform_counter.most_common():
            print(f"  {os_name}: {count:,}")
        print()

        if session_durations:
            durations_min = np.array([d / 60 for d, _, _ in session_durations])
            print(f"Session duration ({len(session_durations):,} matched pairs):")
            print(f"  Median: {np.median(durations_min):.0f} min")
            print(f"  Mean:   {np.mean(durations_min):.0f} min")
            print(f"  p95:    {np.percentile(durations_min, 95):.0f} min")
            print()

            by_platform = defaultdict(list)
            for dur, os_name, _ in session_durations:
                by_platform[os_name].append(dur / 60)
            print("Median session by platform:")
            for os_name, durs in sorted(by_platform.items(), key=lambda x: -len(x[1])):
                print(f"  {os_name}: {np.median(durs):.0f} min ({len(durs):,} sessions)")
            print()

        labels, sizes = zip(*platform_counter.most_common())
        fig, ax = plt.subplots(figsize=(7, 7))
        ax.pie(sizes, labels=labels, autopct="%1.1f%%", startangle=90)
        ax.set_title("Sessions by Platform")
        fig.tight_layout()
        plt.savefig("platform_breakdown.png", dpi=150)
        print("Platform chart saved to platform_breakdown.png")
        plt.close()
