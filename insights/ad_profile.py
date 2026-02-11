"""Insight: what Discord thinks about you for ad targeting."""

from zipfile import ZipFile

from .base import Insight

# Fields worth surfacing, in display order
DISPLAY_FIELDS = [
    ("age_group", "Age group"),
    ("is_underage", "Is underage"),
    ("primary_platform_l30", "Primary platform (last 30d)"),
    ("reg_country_code", "Registration country"),
    ("reg_region", "Registration region"),
    ("has_active_subscription", "Active subscription"),
    ("subscription_premium_type", "Premium type"),
    ("game_names_clean_l90", "Games played (last 90d)"),
    ("game_names_clean_l365", "Games played (last 365d)"),
    ("genre_names_l90", "Game genres (last 90d)"),
    ("theme_names_l90", "Game themes (last 90d)"),
    ("movie_and_tv_genre_names", "Movie & TV preferences"),
    ("music_and_audio_genre_names", "Music preferences"),
    ("ml_mobile_genre_names_v1", "ML-inferred genre preferences"),
    ("custom_audiences", "Custom ad audiences"),
]


class AdProfile(Insight):
    name = "ad_profile"
    description = "What Discord thinks about you for ad targeting"

    def run(self, zip_file: ZipFile) -> None:
        traits_files = self.find_files(zip_file, "ads/traits.json")
        if not traits_files:
            print("No ad targeting data found (Ads/traits.json).")
            return

        data = self.read_json(zip_file, traits_files[0])

        for key, label in DISPLAY_FIELDS:
            val = data.get(key)
            if val is None:
                continue
            if isinstance(val, list):
                if not val:
                    continue
                print(f"{label}:")
                for item in val:
                    # Strip common prefixes like "Movie and TV > "
                    display = item.split(" > ", 1)[-1] if isinstance(item, str) and " > " in item else item
                    print(f"  - {display}")
            else:
                print(f"{label}: {val}")

        # Show any game IDs even if names aren't available
        for period in ["l30", "l90", "l365", "l730"]:
            ids_key = f"game_ids_{period}"
            names_key = f"game_names_clean_{period}"
            ids = data.get(ids_key, [])
            names = data.get(names_key, [])
            if ids and not names:
                print(f"\nGame IDs ({period}, names unavailable): {', '.join(ids)}")
