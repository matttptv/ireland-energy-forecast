# Ireland energy forecast

Work in progress. Every morning this project forecasts the electricity demand and wind power of the next day in Ireland, and compares older forecasts with what happened.

## Result so far

The model forecasts the 24 hours of the next day with what is known at 8:00. It is trained again every month and scored on the days that follow. Choices were made on July 2025 to June 2026. The numbers below are from July to December 2026, scored once at the end.

| Mean absolute error | Demand | Wind |
|---|---|---|
| Same hour last week | 145 MW (3.5%) | 895 MW (70%) |
| EirGrid forecast | not available | **229 MW (18%)** |
| This model | **96 MW (2.3%)** | 270 MW (21%) |

- **Demand:** 34% less error than repeating last week. The 80% interval held 80.2% of the hours.
- **Wind:** EirGrid is better. On the validation year the two were close (304 against 313 MW), but not on the test period. EirGrid does not say how early each of its values was made, so the comparison may favour it.

## Done

- Loads demand, wind, solar and CO2 intensity from EirGrid, every 15 minutes since January 2024.
- Loads weather forecasts for five places in Ireland, as they were two days before each hour, so the model never sees information from the future.
- Builds hourly and daily tables with dbt, with tests for missing hours and impossible values.
- Forecasts demand and wind for the next day, with a backtest that never uses later information.
- Runs every morning on GitHub Actions: loads, tests, forecasts and saves the result in `data/`. A published forecast is never changed.
- Finds missing days and asks for them again. What is still missing is reported, never filled in.

## Run it

```bash
python -m venv .venv
.venv\Scripts\activate          # Mac or Linux: source .venv/bin/activate
pip install -r requirements.txt
pip install -e .

docker compose up -d --wait
python -m energy.load                                  # download what is missing
dbt build --project-dir dbt --profiles-dir dbt         # build and test the tables
python -m energy.quality                               # gaps and strange values
python -m energy.export                                # save the hourly table to data/
python -m energy.backtest                              # train and score month by month
python -m energy.forecast                              # forecast tomorrow and score past forecasts
pytest
```

The first load takes a few minutes. After that, only recent and missing days are requested.

## Data

- Supported by [EirGrid Group](https://www.smartgriddashboard.com) Data.
- Weather by [Open-Meteo.com](https://open-meteo.com), CC BY 4.0.
