# test_config.py

import os
import yaml

print("📂 Current working directory:", os.getcwd())

try:
    with open("config/config.yaml", 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)
    print("✅ Config loaded successfully!")
    print("Config content:")
    print(config)
except Exception as e:
    print("❌ Error loading config:", e)