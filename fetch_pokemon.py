# Project 2 data pull: PokeAPI -> CSV
# Same pattern as Assignment 3 (requests loop -> list of dicts -> DataFrame),
# extended from 5 Pokemon to all 9 generations so the app can show a trend.
# API documentation: https://pokeapi.co/docs/v2#pokemon-section
#
# Run once:  python fetch_pokemon.py
# Output:    data/pokemon_gen1_9.csv  (local copy; upload it to S3 only once it's final)

import time
import requests
import pandas as pd

# Each generation = (first id, last id, release year of its first games)
GENERATIONS = {
    1: (1, 151, 1996),
    2: (152, 251, 1999),
    3: (252, 386, 2002),
    4: (387, 493, 2006),
    5: (494, 649, 2010),
    6: (650, 721, 2013),
    7: (722, 809, 2016),
    8: (810, 905, 2019),
    9: (906, 1025, 2022),
}

# Short column names for the six base stats
STAT_NAMES = {
    "hp": "hp",
    "attack": "attack",
    "defense": "defense",
    "special-attack": "sp_attack",
    "special-defense": "sp_defense",
    "speed": "speed",
}

pokemons = []
session = requests.Session()

for gen, (first_id, last_id, year) in GENERATIONS.items():
    for pokemon_id in range(first_id, last_id + 1):

        url = f"https://pokeapi.co/api/v2/pokemon/{pokemon_id}/"
        response = session.get(url, timeout=20)

        if response.status_code != 200:
            print("Skipped id", pokemon_id, "status", response.status_code)
            continue

        data = response.json()

        # Stats are nested: [{"base_stat": 45, "stat": {"name": "hp"}}, ...]
        row = {"id": data["id"], "name": data["name"].replace("-", " ").title()}
        for stat in data["stats"]:
            row[STAT_NAMES[stat["stat"]["name"]]] = stat["base_stat"]
        row["total"] = sum(row[col] for col in STAT_NAMES.values())

        # Types are ordered by slot: slot 1 = primary, slot 2 = secondary
        types = sorted(data["types"], key=lambda t: t["slot"])
        row["primary_type"] = types[0]["type"]["name"].title()
        row["secondary_type"] = types[1]["type"]["name"].title() if len(types) > 1 else ""

        # PokeAPI stores height in decimetres and weight in hectograms
        row["height_m"] = data["height"] / 10
        row["weight_kg"] = data["weight"] / 10
        row["generation"] = gen
        row["gen_year"] = year

        pokemons.append(row)
        time.sleep(0.05)  # be polite to the free API

    print(f"Generation {gen} done, {len(pokemons)} Pokemon so far")

df = pd.DataFrame(pokemons)
df.to_csv("data/pokemon_gen1_9.csv", index=False)
print("Saved", len(df), "rows to data/pokemon_gen1_9.csv")
