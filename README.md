# What Makes a Pokémon Strong?

IE 6600 Project 2: an interactive Streamlit dashboard of all 1,025 Pokémon (Generations 1–9).

**Live app:** https://ie6600-project-2-huixin-hou.onrender.com/
(free Render instance: the first load after inactivity may take longer)

## Questions
1. Have Pokémon become stronger over time?
2. Which types are built for attack versus defense?

## What the dashboard shows
- **KPI row:** Pokémon selected, average of the chosen stat, strongest Pokémon.
- **Trend:** average stat by generation (release year).
- **Distribution:** how many Pokémon fall in each stat range.
- **Relationship:** total attack (Attack + Sp. Atk) vs. total defense (Defense + Sp. Def), one dot per Pokémon.
- **Comparison:** average stat by primary type.
- **Top 10** table with sprites; a details dialog compares one Pokémon's six stats with the average.

## Interaction
- **Filters** decide which Pokémon are in view: generation range, primary types and the Legendary/Mythical toggle.
- **Stat to compare** switches the measure used by the trend, distribution, type chart, KPIs and Top 10.
- **Look up a Pokémon** does not filter: it marks one Pokémon in red on every chart (Top 10 included) and opens its details on demand, keeping the current view.
- Brushing and linking: click a generation point, a histogram bar or a type bar, or drag a box on the scatter plot; every other chart, the KPIs and the Top 10 follow.
- Clicking a single dot marks that Pokémon in red on every chart.
- **Clear selection** resets every chart selection and the red mark.
- Data is loaded once and cached with `@st.cache_data`.

## Colors
Blue = all Pokémon in view, ochre orange = your selection, red = the Pokémon you looked up. All three stay distinct in protanopia, deuteranopia and tritanopia simulations and at least 3:1 against the white background.

## Data
- Source: [PokeAPI](https://pokeapi.co), pulled and cleaned in `Huixin_Hou_IE6600_Project2_Data_Pipeline.ipynb`.
- Cleaned file `pokemon_clean.csv` (1,025 rows × 17 columns, about 157 KB) is stored in Amazon S3 and read at startup. The data folder is not in this repository.

## Run locally
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export BUCKET_NAME="your-s3-bucket-name"
export AWS_DEFAULT_REGION="us-east-2"
export AWS_ACCESS_KEY_ID="your-access-key-id"
export AWS_SECRET_ACCESS_KEY="your-secret-access-key"
streamlit run app.py
```

## Deploy on Render
- Build command: `pip install -r requirements.txt`
- Start command: `streamlit run app.py --server.port $PORT --server.address 0.0.0.0`
- Environment variables: `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_DEFAULT_REGION`, `BUCKET_NAME`, `PYTHON_VERSION=3.13.16`

Credentials are only set as environment variables and are never committed.

## Tools
Python, Streamlit, Altair, pandas, boto3. AI assistance (Claude) was used for code and layout; see the submission PDF for the disclosure.
