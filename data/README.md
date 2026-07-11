# Data Directory

The raw datasets are **NOT** included in this repository (they total ~514 MB across 10 countries).

## How to get the data

Download the **[Trending YouTube Video Statistics](https://www.kaggle.com/datasnaek/youtube-new)** dataset from Kaggle.

Unzip and place all files (10 country CSVs + 10 category JSONs) into this `data/` directory:

```
data/
├── USvideos.csv         US_category_id.json
├── GBvideos.csv         GB_category_id.json
├── DEvideos.csv         DE_category_id.json
├── FRvideos.csv         FR_category_id.json
├── CAvideos.csv         CA_category_id.json
├── INvideos.csv         IN_category_id.json
├── JPvideos.csv         JP_category_id.json
├── KRvideos.csv         KR_category_id.json
├── MXvideos.csv         MX_category_id.json
└── RUvideos.csv         RU_category_id.json
```

After placing the files, configure MySQL credentials:

```bash
cp .env.example .env
# edit .env with your MySQL password
```

Then run `python data_pipeline.py` from the project root to build the 10 aggregated MySQL tables.