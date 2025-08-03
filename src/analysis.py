# src/analysis.py

import os
import json
import pandas as pd
import os

# Create logs directory if missing
os.makedirs("../logs", exist_ok=True)

def process_weather_file(file_path):
    """Process NOAA weather JSON into clean DataFrame"""
    with open(file_path, 'r') as f:
        data = json.load(f)

    records = []
    for item in data.get('results', []):
        date = item['date'][:10]
        datatype = item['datatype']
        value = (item['value'] / 10) * 9/5 + 32  # Convert tenths °C to °F
        records.append({'date': date, datatype: value})

    df = pd.DataFrame(records).pivot_table(index='date', values=['TMAX', 'TMIN'], aggfunc='first').reset_index()
    df['date'] = pd.to_datetime(df['date'])
    return df


def process_energy_file(file_path):
    """Process EIA energy JSON into clean DataFrame"""
    with open(file_path, 'r') as f:
        data = json.load(f)

    rows = data.get('response', {}).get('data', [])
    df = pd.DataFrame(rows)
    df['date'] = pd.to_datetime(df['period'])
    df['energy_usage'] = df['value'].astype(float)
    return df[['date', 'energy_usage']]


def merge_and_clean(weather_df, energy_df):
    """Merge and flag missing/outliers"""
    df = pd.merge(weather_df, energy_df, on='date', how='outer').sort_values('date')
    df.reset_index(drop=True, inplace=True)
    df['missing_tmax'] = df['TMAX'].isna()
    df['missing_tmin'] = df['TMIN'].isna()
    df['missing_energy'] = df['energy_usage'].isna()
    df['outlier_temp'] = ((df['TMAX'] > 130) | (df['TMAX'] < -50)) | ((df['TMIN'] > 130) | (df['TMIN'] < -50))
    df['outlier_energy'] = df['energy_usage'] < 0
    return df


def process_city(city_name):
    """Clean and save one city's data"""
    weather_file = f"../data/raw/{city_name}_noaa.json"
    energy_file = f"../data/raw/{city_name}_eia.json"

    if not os.path.exists(weather_file) or not os.path.exists(energy_file):
        print(f"❌ Missing raw files for {city_name}")
        return

    print(f"🧼 Processing {city_name}...")

    try:
        weather_df = process_weather_file(weather_file)
        energy_df = process_energy_file(energy_file)
    except Exception as e:
        print(f"⚠️ Error reading files for {city_name}: {e}")
        return

    if weather_df.empty or energy_df.empty:
        print(f"⚠️ Empty dataframe for {city_name}")
        return

    merged_df = merge_and_clean(weather_df, energy_df)
    output_path = f"../data/processed/{city_name}_cleaned.csv"
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    merged_df.to_csv(output_path, index=False)
    print(f"💾 Saved cleaned data for {city_name}")


def analyze_data():
    """Runs data cleaning and analysis for all cities"""
    cities = ["New_York", "Chicago", "Houston", "Phoenix", "Seattle"]
    for city in cities:
        process_city(city)


if __name__ == "__main__":
    analyze_data()