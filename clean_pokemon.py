# Project 2 data cleaning: data/pokemon_gen1_9.csv -> data/pokemon_clean.csv
#
# Cleaning steps
#   1. Names: the /pokemon endpoint returns form slugs ("deoxys-normal", "mr-mime").
#      Replace them with the official English name from /pokemon-species ("Deoxys", "Mr. Mime").
#   2. Category: add Legendary / Mythical / Regular from /pokemon-species, so charts can
#      show whether a trend is driven by a few very strong legendaries.
#   3. Secondary type: blank means single-type, so write "None" instead of an empty cell.
#   4. Clear column names: special_attack, special_defense, base_stat_total.
#   5. image_url: link to the 2D sprite in the PokeAPI sprites repo (no image files in the dataset).
#   6. Validate: unique ids, no missing values, total = sum of the six stats, sane ranges.
#   7. Reorder columns and save.
#
# Run once:  python clean_pokemon.py
# The species lookup is saved to data/species_info.csv, so re-running doesn't call the API again.

import os
import time
import requests
import pandas as pd

STATS = ["hp", "attack", "defense", "special_attack", "special_defense", "speed"]
SPECIES_FILE = "data/species_info.csv"
SPRITE_URL = "https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/{}.png"

df = pd.read_csv("data/pokemon_gen1_9.csv")
print("Raw rows:", len(df))

# ---------- Steps 1 and 2: official names and legendary status from the species endpoint
if os.path.exists(SPECIES_FILE):
    species = pd.read_csv(SPECIES_FILE)
else:
    species_rows = []
    session = requests.Session()
    for pokemon_id in df["id"]:
        url = f"https://pokeapi.co/api/v2/pokemon-species/{pokemon_id}/"
        data = session.get(url, timeout=20).json()

        english = [n["name"] for n in data["names"] if n["language"]["name"] == "en"]
        if data["is_legendary"]:
            category = "Legendary"
        elif data["is_mythical"]:
            category = "Mythical"
        else:
            category = "Regular"

        species_rows.append({"id": pokemon_id, "official_name": english[0], "category": category})
        time.sleep(0.05)  # be polite to the free API
    species = pd.DataFrame(species_rows)
    species.to_csv(SPECIES_FILE, index=False)

df = df.merge(species, on="id", how="left")
renamed = (df["name"] != df["official_name"]).sum()
df["name"] = df["official_name"]
df = df.drop(columns="official_name")
print("Names corrected:", renamed)

# ---------- Step 3: explicit value for single-type Pokemon
df["secondary_type"] = df["secondary_type"].fillna("None")

# ---------- Step 4: clearer column names
df = df.rename(columns={"sp_attack": "special_attack", "sp_defense": "special_defense",
                        "total": "base_stat_total"})

# ---------- Step 5: sprite link built from the id
df["image_url"] = df["id"].map(SPRITE_URL.format)

# ---------- Step 6: validation (stop if anything is wrong)
assert df["id"].is_unique, "duplicate ids"
assert df.notna().all().all(), "missing values"
assert (df[STATS].sum(axis=1) == df["base_stat_total"]).all(), "total does not match the six stats"
assert df[STATS].min().min() >= 1 and df[STATS].max().max() <= 255, "stat out of range"
assert df["generation"].between(1, 9).all(), "bad generation"

# ---------- Step 7: tidy column order and save
df = df[["id", "name", "generation", "gen_year", "category", "primary_type", "secondary_type",
         *STATS, "base_stat_total", "height_m", "weight_kg", "image_url"]]
df.to_csv("data/pokemon_clean.csv", index=False)

print("Category counts:", df["category"].value_counts().to_dict())
print("Saved", len(df), "rows to data/pokemon_clean.csv")
