# src/data_processor.py

import os
import pandas as pd
import glob
from datetime import datetime
from loguru import logger

# --- Paths ---
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SCRIPT_DIR)
RAW_WEATHER_DIR = os.path.join(PROJECT_ROOT, "data", "raw", "weather")
RAW_ENERGY_DIR = os.path.join(PROJECT_ROOT, "data", "raw", "energy")
PROCESSED_DIR = os.path.join(PROJECT_ROOT, "data", "processed")
os.makedirs(PROCESSED_DIR, exist_ok=True)

# --- Mappings ---
CITY_TIMEZONES = {
    "New York": "Eastern",
    "Chicago": "Central",
    "Houston": "Central",
    "Phoenix": "Arizona",
    "Seattle": "Pacific",
}

def celsius_to_fahrenheit(temp_c: float) -> float:
    """Converts temperature from tenths of a degree Celsius to Fahrenheit."""
    if pd.isna(temp_c):
        return temp_c
    return round((temp_c / 10.0) * 9/5 + 32, 2)  # Convert tenths of °C

def load_weather_data() -> pd.DataFrame:
    """Loads and processes weather data from CSV files."""
    logger.info("🔍 Loading weather CSVs...")
    files = glob.glob(os.path.join(RAW_WEATHER_DIR, "*.csv"))
    if not files:
        logger.error("❌ No weather CSVs found!")
        return pd.DataFrame()

    all_dfs = []
    for file in files:
        try:
            df = pd.read_csv(file)
            logger.debug(f"📄 Found columns: {list(df.columns)} in {file}")

            # Extract city from filename
            base = os.path.basename(file)
            # Improved city name extraction
            city_name_part = base.replace('_weather.csv', '')
            city = city_name_part.replace('_', ' ').title()

            # Standardize column names
            if 'datatype' not in df.columns or 'value' not in df.columns:
                logger.warning(f"⚠️ Unexpected columns in {file}: {list(df.columns)}")
                continue

            # Filter TMAX/TMIN
            df = df[df['datatype'].isin(['TMAX', 'TMIN'])]
            if df.empty:
                continue

            # Pivot
            df_pivot = df.pivot_table(index='date', columns='datatype', values='value', aggfunc='first').reset_index()
            df_pivot['city'] = city
            all_dfs.append(df_pivot)

        except Exception as e:
            logger.error(f"❌ Failed to read {file}: {e}")

    if not all_dfs:
        logger.error("❌ No valid weather data loaded.")
        return pd.DataFrame()

    combined = pd.concat(all_dfs, ignore_index=True)
    combined.rename(columns={'TMAX': 'temp_max_c', 'TMIN': 'temp_min_c'}, inplace=True)
    combined['temp_max_f'] = combined['temp_max_c'].apply(celsius_to_fahrenheit)
    combined['temp_min_f'] = combined['temp_min_c'].apply(celsius_to_fahrenheit)
    logger.info(f"✅ Loaded {len(combined)} weather records")
    return combined

def load_energy_data() -> pd.DataFrame:
    """Loads and processes energy data from CSV files."""
    logger.info("⚡ Loading energy CSVs...")
    files = glob.glob(os.path.join(RAW_ENERGY_DIR, "*.csv"))
    if not files:
        logger.error("❌ No energy CSVs found!")
        return pd.DataFrame()

    all_dfs = []
    for file in files:
        try:
            df = pd.read_csv(file)
            base = os.path.basename(file)

            # Improved city name extraction
            city_name_part = base.replace('_energy.csv', '')
            city = city_name_part.replace('_', ' ').title()

            if city not in CITY_TIMEZONES:
                logger.warning(f"⚠️ Timezone for city '{city}' not found. Skipping file {file}.")
                continue

            logger.debug(f"📄 Processing energy file for {city} from {file}")

            # --- Filter for relevant data ---
            # 1. Filter for Demand data (type 'D')
            df_demand = df[df['type'] == 'D'].copy()
            
            # 2. Filter for the correct timezone for the city
            target_timezone = CITY_TIMEZONES[city]
            df_filtered = df_demand[df_demand['timezone'] == target_timezone]

            if df_filtered.empty:
                logger.warning(f"⚠️ No demand data found for timezone '{target_timezone}' in {file}")
                continue

            # --- Standardize columns ---
            df_final = df_filtered[['period', 'value']].copy()
            df_final.rename(columns={'period': 'date', 'value': 'energy_usage'}, inplace=True)
            df_final['city'] = city
            
            all_dfs.append(df_final)

        except Exception as e:
            logger.error(f"❌ Failed to process {file}: {e}")

    if not all_dfs:
        logger.error("❌ No valid energy data loaded after filtering.")
        return pd.DataFrame()

    combined = pd.concat(all_dfs, ignore_index=True)
    logger.info(f"✅ Loaded {len(combined)} filtered energy records")
    return combined

def combine_city_data() -> pd.DataFrame | None:
    """Combines weather and energy data and saves it to a CSV file."""
    logger.info("🔄 Starting data merge...")

    weather = load_weather_data()
    energy = load_energy_data()

    if weather.empty:
        logger.critical("❌ No weather data → stopping")
        return None
    if energy.empty:
        logger.critical("❌ No energy data → stopping")
        return None

    # Ensure date is datetime and normalized to midnight for a clean merge
    weather['date'] = pd.to_datetime(weather['date']).dt.normalize()
    energy['date'] = pd.to_datetime(energy['date']).dt.normalize()

    # Drop invalid dates
    weather.dropna(subset=['date'], inplace=True)
    energy.dropna(subset=['date'], inplace=True)

    # Merge
    logger.info(f"Attempting to merge {len(energy)} energy records with {len(weather)} weather records...")
    merged = pd.merge(weather, energy, on=['date', 'city'], how='inner')
    if merged.empty:
        logger.critical("❌ No matching dates/cities after merge!")
        return

    # Final dataset
    final = merged[['date', 'city', 'temp_max_f', 'temp_min_f', 'energy_usage']].dropna()
    output = os.path.join(PROCESSED_DIR, "combined_weather_energy.csv")
    final.to_csv(output, index=False)
    logger.info(f"🎉 Success! Saved {len(final)} rows to {output}")

    # Quality report
    logger.info(f"📊 Data Quality: {final.shape}")
    logger.info(f"🌡️  Temp Range: {final['temp_max_f'].min():.1f}°F – {final['temp_max_f'].max():.1f}°F")
    logger.info(f"⚡ Usage Range: {final['energy_usage'].min():.0f} – {final['energy_usage'].max():.0f} MW")

    return final

if __name__ == "__main__":
    combine_city_data()