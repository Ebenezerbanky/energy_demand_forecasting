# 📊 US Weather + Energy Analysis Pipeline

## 🚀 Overview
This project combines weather data with regional energy consumption to help utilities:
- optimize power generation,
- reduce waste,
- and save millions in forecasting costs.

You'll see how temperature extremes correlate with energy demand across major US cities.

---

## 🔗 Data Sources
- 🌦 **NOAA Climate Data Online**  
  Daily TMAX & TMIN for weather stations.

- ⚡ **EIA Open Data**  
  Daily electricity load by grid region.

---

## 🏗️ Pipeline Architecture

NOAA API + EIA API
↓
data_fetcher.py → raw JSON
↓
data_processor.py → cleaned CSVs
↓
analysis.py → correlation stats
↓
Streamlit dashboard → interactive insights

yaml
Copy
Edit


---

## ⚙️ How to Run
### 1️⃣ Clone and install
```bash
git clone https://github.com/yourusername/project1-energy-analysis.git
cd project1-energy-analysis
python -m venv .venv
source .venv/bin/activate    # on Windows: .venv\Scripts\activate
pip install -r requirements.txt
or 
uv pip install -r requirements.txt

Run the pipeline
bash
python src/data_fetcher.py
python src/data_processor.py
python src/analysis.py

streamlit run dashboards/app.py
