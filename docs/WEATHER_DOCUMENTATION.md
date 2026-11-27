# Weather System & Agro-Meteorological Intelligence Documentation

## 1. Provider Evaluation & Selection
| Provider | Live Forecast | Historical Archive | API Key Required | Licensing / Reliability | Selection Decision |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Open-Meteo (`api.open-meteo.com`)** | Hourly/Current + 7-Day Daily | Past 7 Days + ERA5 | None (Free non-commercial) | Open-Data CC-BY 4.0, high uptime, sub-second JSON | **Selected for Live & 7-Day Village Weather** |
| **NASA POWER (`power.larc.nasa.gov`)** | Near-real-time | 1981–Present (`MERRA-2` AG) | None | Official NASA Open Government Data | **Selected for 1997–2015 District Agroclimatology** |
| **OpenWeatherMap** | Current + 5-Day | Paid tier | Mandatory API Key | Restrictive free historical access | Not required |

## 2. Location Validation & Coordinate Integrity
- Weather requests resolve `village_id` against MySQL `villages(latitude, longitude)` derived from Survey of India polygon centroids (`48,749` verified villages).
- If a village is one of the `664` records without verified coordinates (`latitude IS NULL`), `/api/weather/<village_id>` returns `status: "coordinates_missing"` and `data_type: "UNAVAILABLE"` — it **never** substitutes weather from an unrelated city or fabricates numbers.

## 3. Caching, Rate-Limit Protection & Fallback Architecture
1. **Fresh Cache (`REAL_LIVE`, TTL = 60 minutes):** Live Open-Meteo responses are persisted in MySQL `weather_data` (`UNIQUE(village_id, recorded_date, data_type)`). Repeat page loads within 60 minutes are served directly from MySQL (`cache_hit: true`) without redundant external HTTP calls.
2. **Graceful Offline Fallback (`CACHED`):** If Open-Meteo times out (`8s` timeout) or is unreachable, `weather_service.py` retrieves the most recent verified observation for that village from `weather_data`, stamps `data_type: "CACHED"`, `fallback_mode: true`, and surfaces `last_updated`.
3. **Explicit Data-Type Badges:** Every UI card and table row displays `REAL_LIVE`, `FORECAST`, `HISTORICAL`, `CACHED`, or `UNAVAILABLE`.

## 4. Scientifically Justified Agro-Weather Risk Thresholds
Implemented in `generate_agricultural_weather_insights()` (`services/weather_service.py`) based on India Meteorological Department (IMD) and Odisha University of Agriculture & Technology (OUAT) field guidelines:
1. **Heavy Rainfall & Waterlogging Risk (`High`):** 24-hour precipitation $\ge 64.5\text{ mm}$ (IMD Heavy Rain criterion) — advises clearing low-lying paddy drainage channels and postponing urea/foliar sprays.
2. **Crop Heat Stress Advisory (`Medium` / `High`):** 5-day forecast $T_{\max} \ge 38.0\,^\circ\text{C}$ ($\ge 40.0\,^\circ\text{C}$ High) — warns of spikelet sterility at flowering and recommends early-morning/evening irrigation.
3. **High-Humidity Fungal Disease Risk (`Medium`):** Relative humidity $\ge 85\%$ paired with canopy temperature $22\text{–}32\,^\circ\text{C}$ — conditions conducive to *Magnaporthe oryzae* (Rice Blast) and *Rhizoctonia solani* (Sheath Blight).
4. **Dry Spell / Potential Water Stress (`Medium`):** Cumulative 5-day forecast rainfall $< 5.0\text{ mm}$ with $T_{\max} \ge 32.0\,^\circ\text{C}$ — recommends bund moisture conservation and supplementary lifesaving irrigation.
