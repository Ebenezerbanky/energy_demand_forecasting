# src/data_fetcher.py

import requests
import pandas as pd
import yaml
import os
from datetime import datetime, timedelta
from loguru import logger

# --- Paths ---
CONFIG_PATH = "./config/config.yaml"
RAW_WEATHER_DIR = "../data/raw/weather/"
RAW_ENERGY_DIR = "../data/raw/energy/"

os.makedirs(RAW_WEATHER_DIR, exist_ok=True)
os.makedirs(RAW_ENERGY_DIR, exist_ok=True)

# --- Load Config ---
def load_config():
    """Load configuration from YAML file."""
    try:
        with open(CONFIG_PATH, 'r', encoding='utf-8') as file:
            config = yaml.safe_load(file)
        logger.info("📂 Config loaded successfully")
        return config
    except FileNotFoundError:
        logger.critical(f"❌ Config file not found at {CONFIG_PATH}")
        return None
    except Exception as e:
        logger.critical(f"❌ Failed to parse config: {e}")
        return None

# --- NOAA Weather Fetcher ---
def fetch_weather_data(city, start_date, end_date, token):
    """
    Fetch TMAX and TMIN from NOAA CDO API
    Temperature values are in tenths of degrees Celsius → convert later
    """
    url = "https://www.ncei.noaa.gov/cdo-web/api/v2/data"
    headers = {"token": token}
    params = {
        'datasetid': 'GHCND',
        'stationid': city['noaa_station_id'],
        'startdate': start_date,
        'enddate': end_date,
        'datatypeid': 'TMAX,TMIN',
        'limit': 1000,
        'units': 'standard'
    }

    try:
        response = requests.get(url, headers=headers, params=params, timeout=30)
        if response.status_code == 200:
            data = response.json().get('results', [])
            if 'results' in response.json() and len(response.json()['results']) > 0:
                df = pd.DataFrame(data)
                df = df[['date', 'datatype', 'value']]
                filename = f"{city['name'].replace(' ', '_')}_weather_{start_date}_{end_date}.csv"
                path = os.path.join(RAW_WEATHER_DIR, filename)
                df.to_csv(path, index=False)
                logger.info(f"🌤️ Saved weather data for {city['name']} → {filename}")
            else:
                logger.warning(f"⚠️ No weather data for {city['name']} (station: {city['noaa_station_id']})")
        elif response.status_code == 404:
            logger.error(f"❌ 404 - Station not found for {city['name']}")
        elif response.status_code == 403:
            logger.error(f"❌ 403 - Invalid NOAA token")
        else:
            logger.error(f"❌ NOAA API Error {response.status_code}: {response.text}")
    except Exception as e:
        logger.error(f"❌ Failed to fetch weather for {city['name']}: {e}")

# --- EIA Energy Fetcher (CORRECT ENDPOINT) ---
def fetch_energy_data(city, start_date, end_date, api_key):
    """
    Fetch daily electricity demand from EIA API v2
    Endpoint: https://api.eia.gov/v2/electricity/rto/region-data/data/
    Facet: region = NYIS, PJM, ERCO, etc.
    """
    url = "https://api.eia.gov/v2/electricity/rto/region-data/data/"
    
    params = {
        "api_key": api_key,
        "frequency": "daily",
        "data[0]": "value",
        "sort[0][column]": "period",
        "sort[0][direction]": "desc",
        "offset": 0,
        "length": 1000,
        "facets[region][]": city['eia_region_code'],
        "start": start_date.replace("-", ""),
        "end": end_date.replace("-", "")
    }

    try:
        response = requests.get(url, params=params, timeout=30)
        
        if response.status_code == 200:
            json_data = response.json()
            if 'response' in json_data and 'data' in json_data['response']:
                df = pd.DataFrame(json_data['response']['data'])
                if 'period' in df.columns and 'value' in df.columns:
                    df = df[['period', 'value']].copy()
                    df.rename(columns={'period': 'date', 'value': 'energy_usage'}, inplace=True)
                    filename = f"{city['name'].replace(' ', '_')}_energy_{start_date}_{end_date}.csv"
                    path = os.path.join(RAW_ENERGY_DIR, filename)
                    df.to_csv(path, index=False)
                    logger.info(f"⚡ Saved energy data for {city['name']} → {filename}")
                else:
                    logger.warning(f"⚠️ Missing expected columns in energy data for {city['name']}")
            else:
                logger.warning(f"⚠️ No data in EIA response for {city['name']}")
        elif response.status_code == 403:
            logger.error(f"❌ EIA 403 - Invalid API key")
        elif response.status_code == 400:
            error_msg = response.json().get('error', 'Unknown error')
            logger.error(f"❌ EIA 400 - Bad request: {error_msg}")
        else:
            logger.error(f"❌ EIA API Error {response.status_code}: {response.text}")
    except requests.exceptions.ConnectionError:
        logger.error(f"❌ Network error: Could not connect to api.eia.gov (check internet)")
    except Exception as e:
        logger.error(f"❌ Failed to fetch energy for {city['name']}: {e}")

# --- Main Function ---
def fetch_all_data():
    """Orchestrate fetching weather and energy data for all cities."""
    config = load_config()
    if not config:
        return

    logger.info("🚀 Starting US Weather + Energy Analysis Pipeline...")
    
    # Date range: last 90 days
    end_date = datetime.today().strftime('%Y-%m-%d')
    start_date = (datetime.today() - timedelta(days=90)).strftime('%Y-%m-%d')
    
    logger.info(f"📅 Fetching data from {start_date} to {end_date}")

    for city in config['cities']:
        city_name = city['name']
        logger.info(f"📡 Fetching data for {city_name}...")

        try:
            fetch_weather_data(city, start_date, end_date, config['api_keys']['noaa_token'])
        except Exception as e:
            logger.error(f"🚨 Weather fetch failed for {city_name}: {e}")

        try:
            fetch_energy_data(city, start_date, end_date, config['api_keys']['eia_token'])
        except Exception as e:
            logger.error(f"🚨 Energy fetch failed for {city_name}: {e}")

    logger.info("🎉 Data fetching completed! Check raw folders for CSVs.")

# --- Run directly ---
if __name__ == "__main__":
    fetch_all_data()