# dashboards/app.py

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import numpy as np
from datetime import datetime
import os

# --- Page Config ---
st.set_page_config(
    page_title="US Weather + Energy Dashboard",
    page_icon="⚡",
    layout="wide"
)

# --- Path setup ---
DASHBOARD_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(DASHBOARD_DIR)
PROCESSED_DATA_PATH = os.path.join(PROJECT_ROOT, "data", "processed", "combined_weather_energy.csv")

# --- Load Data ---
@st.cache_data(ttl=3600)  # Cache for 1 hour
def load_data():
    if not os.path.exists(PROCESSED_DATA_PATH):
        st.error(f"❌ Data file not found at `{PROCESSED_DATA_PATH}`. Please run the main pipeline first.")
        st.info("From the project root, run: `python -m src.pipeline`")
        return pd.DataFrame()
    
    try:
        df = pd.read_csv(PROCESSED_DATA_PATH)
        df['date'] = pd.to_datetime(df['date'])
        df['day_of_week'] = df['date'].dt.day_name()
        df['weekend'] = df['date'].dt.weekday >= 5
        return df
    except Exception as e:
        st.error(f"❌ Failed to load data: {e}")
        return pd.DataFrame()

# --- City Metadata ---
CITY_META = {
    "New York": {"lat": 40.7128, "lon": -74.0060, "state": "New York"},
    "Chicago": {"lat": 41.8781, "lon": -87.6298, "state": "Illinois"},
    "Houston": {"lat": 29.7604, "lon": -95.3698, "state": "Texas"},
    "Phoenix": {"lat": 33.4484, "lon": -112.0740, "state": "Arizona"},
    "Seattle": {"lat": 47.6062, "lon": -122.3321, "state": "Washington"}
}

# --- Sidebar Filters ---
st.sidebar.title("⚡ Dashboard Controls")

df = load_data()

if df.empty:
    st.stop()

# Date Range Filter
min_date = df['date'].min().date()
max_date = df['date'].max().date()
selected_dates = st.sidebar.date_input(
    "Select Date Range",
    value=[min_date, max_date],
    min_value=min_date,
    max_value=max_date
)

# City Filter
cities = df['city'].unique().tolist()
selected_cities = st.sidebar.multiselect(
    "Select Cities",
    options=cities,
    default=cities
)

# Apply Filters
filtered_df = df[
    (df['city'].isin(selected_cities)) &
    (df['date'] >= pd.Timestamp(selected_dates[0])) &
    (df['date'] <= pd.Timestamp(selected_dates[1]))
]

# --- Title ---
st.title("US Weather + Energy Consumption Dashboard")
st.markdown(f"📅 **Last Updated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} | 🔁 Data Range: {selected_dates[0]} to {selected_dates[1]}")

# --- Visualization 1: Geographic Overview ---
st.markdown("### 🌍 1. Geographic Overview")
st.markdown("Current conditions for selected cities")

# Get most recent data per city
latest_data = filtered_df.loc[filtered_df.groupby('city')['date'].idxmax()]

# Add lat/lon
latest_data = latest_data.copy()
latest_data['lat'] = latest_data['city'].map(lambda x: CITY_META[x]['lat'])
latest_data['lon'] = latest_data['city'].map(lambda x: CITY_META[x]['lon'])
latest_data['state'] = latest_data['city'].map(lambda x: CITY_META[x]['state'])

# Calculate % change from previous day robustly
prev_day_data = df[df['date'] == (latest_data['date'].max() - pd.Timedelta(days=1))]
prev_usage_map = pd.Series(dtype=float)
if not prev_day_data.empty:
    prev_usage_map = prev_day_data.set_index('city')['energy_usage']

latest_data['prev_usage'] = latest_data['city'].map(prev_usage_map)
latest_data['change'] = ((latest_data['energy_usage'] - latest_data['prev_usage']) / latest_data['prev_usage'] * 100).fillna(0)

fig_map = px.scatter_mapbox(
    latest_data,
    lat='lat',
    lon='lon',
    size='energy_usage',
    color='temp_max_f',
    color_continuous_scale='RdYlBu_r',
    hover_name='city',
    hover_data={
        'state': True,
        'temp_max_f': ':.1f°F',
        'energy_usage': ':.0f MW',
        'change': '+.1f%'
    },
    size_max=25,
    zoom=3,
    title="City Energy Usage & Temperature (Latest Data)"
)

fig_map.update_layout(mapbox_style="carto-positron")
fig_map.update_layout(margin={"r":0,"t":30,"l":0,"b":0})
st.plotly_chart(fig_map, use_container_width=True)

# --- Visualization 2: Time Series Analysis ---
st.markdown("### 📈 2. Time Series Analysis")
st.markdown("Temperature vs Energy Consumption over Time")

# Resample daily
ts_df = filtered_df.groupby(['date', 'city']).agg({
    'temp_max_f': 'mean',
    'energy_usage': 'sum'
}).reset_index()

fig_ts = go.Figure()

# Add temperature (left axis)
for city in selected_cities:
    city_data = ts_df[ts_df['city'] == city]
    fig_ts.add_trace(go.Scatter(
        x=city_data['date'],
        y=city_data['temp_max_f'],
        name=f"{city} Temp (°F)",
        mode='lines',
        line=dict(width=2)
    ))

# Add energy (right axis)
fig_ts.add_trace(go.Scatter(
    x=ts_df['date'],
    y=ts_df['energy_usage'],
    name="Energy Usage (MW)",
    mode='lines',
    line=dict(dash='dot', width=2),
    yaxis='y2'
))

# Highlight weekends
weekends = ts_df[ts_df['date'].dt.weekday >= 5].groupby((ts_df['date'].dt.weekday >= 5).cumsum())
for _, group in weekends:
    fig_ts.add_vrect(
        x0=group['date'].min(),
        x1=group['date'].max(),
        fillcolor="lightgray",
        opacity=0.3,
        layer="below",
        line_width=0,
    )

fig_ts.update_layout(
    title="Temperature (solid) vs Energy Usage (dotted) - Dual Axis",
    xaxis_title="Date",
    yaxis_title="Temperature (°F)",
    yaxis2=dict(
        title="Energy Usage (MW)",
        overlaying="y",
        side="right"
    ),
    legend=dict(orientation="h", y=1.02),
    hovermode='x unified'
)

st.plotly_chart(fig_ts, use_container_width=True)

# --- Visualization 3: Correlation Analysis ---
st.markdown("### 🔀 3. Correlation Analysis")
st.markdown("Temperature vs Energy Consumption with Regression")

corr_df = filtered_df[['temp_max_f', 'energy_usage', 'city', 'date']].dropna()

fig_corr = px.scatter(
    corr_df,
    x='temp_max_f',
    y='energy_usage',
    color='city',
    hover_data=['date'],
    title="Temperature vs Energy Consumption"
)

# Add regression line
z = np.polyfit(corr_df['temp_max_f'], corr_df['energy_usage'], 1)
p = np.poly1d(z)
fig_corr.add_scatter(
    x=corr_df['temp_max_f'],
    y=p(corr_df['temp_max_f']),
    mode='lines',
    name='Regression Line',
    line=dict(color='black', width=2),
    showlegend=True
)

# Calculate R-squared
correlation = corr_df['temp_max_f'].corr(corr_df['energy_usage'])
r_squared = correlation ** 2

fig_corr.add_annotation(
    x=corr_df['temp_max_f'].min(),
    y=corr_df['energy_usage'].max(),
    text=f"Correlation: {correlation:.3f}<br>R²: {r_squared:.3f}",
    showarrow=False,
    font=dict(size=14, color="black"),
    align="left",
    bgcolor="white",
    bordercolor="black",
    borderwidth=1
)

st.plotly_chart(fig_corr, use_container_width=True)

# --- Visualization 4: Usage Patterns Heatmap ---
st.markdown("### 🔥 4. Usage Patterns Heatmap")
st.markdown("Average Energy Usage by Temperature Range and Day of Week")

# Temperature bins
bins = [-np.inf, 50, 60, 70, 80, 90, np.inf]
labels = ['<50°F', '50-60°F', '60-70°F', '70-80°F', '80-90°F', '>90°F']

heatmap_df = filtered_df.assign(temp_bin = pd.cut(filtered_df['temp_max_f'], bins=bins, labels=labels))

# Pivot table
heatmap_data = heatmap_df.pivot_table(
    values='energy_usage',
    index='temp_bin',
    columns='day_of_week',
    aggfunc='mean',
    observed=True
)

# Reorder days
day_order = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
heatmap_data = heatmap_data[day_order]

# Plot heatmap
fig_heat = px.imshow(
    heatmap_data,
    color_continuous_scale='Blues',
    text_auto=True,
    aspect="auto",
    title="Average Energy Usage (MW) by Temp Range and Day of Week"
)

fig_heat.update_layout(
    xaxis_title="Day of Week",
    yaxis_title="Temperature Range",
    coloraxis_colorbar=dict(title="Avg Usage (MW)")
)

st.plotly_chart(fig_heat, use_container_width=True)

# --- Footer ---
st.markdown("---")
st.caption("⚡ Built with Streamlit | Data: NOAA & EIA | Project: US Weather + Energy Analysis Pipeline")