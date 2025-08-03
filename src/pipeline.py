# src/pipeline.py

import yaml
import os
from loguru import logger
import sys

# Add project root to the Python path to allow absolute imports from `src`
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(PROJECT_ROOT)

from src.data_processor import combine_city_data

# --- Config Loading ---
def load_config():
    config_path = os.path.join(PROJECT_ROOT, "config", "config.yaml")
    try:
        with open(config_path, 'r', encoding='utf-8') as file:
            config = yaml.safe_load(file)
        logger.info("📂 Loaded config successfully")
        print(f"🔑 NOAA Token: {config['api_keys']['noaa_token'][:5]}...")
        print(f"🔑 EIA Key: {config['api_keys']['eia_token'][:5]}...")
        return config
    except (IOError, yaml.YAMLError) as e:
        logger.error(f"❌ Failed to load config from {config_path}: {e}")
        return None

# --- Main Pipeline ---
def run_pipeline():
    config = load_config()
    if not config:
        return

    logger.info("🚀 Starting US Weather + Energy Analysis Pipeline...")
    
    # You'll add data fetching logic here
    # For now, assume raw data is already fetched
    # Later: from src.data_fetcher import fetch_weather_data, fetch_energy_data

    # Process and combine
    combine_city_data()
    logger.info("🎉 Pipeline completed!")

if __name__ == "__main__":
    run_pipeline()