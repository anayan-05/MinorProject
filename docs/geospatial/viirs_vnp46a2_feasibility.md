# NASA Black Marble `VNP46A2` Collection 2.0 Feasibility & QA Assessment

## Assessment Scope
This document records the feasibility and quality-assurance investigation of NASA's daily **VNP46A2** Collection 2.0 product for Kolkata (`tile h26v06`), and explains why the existing **VNP46A3** monthly composite pipeline was selected for PathPilot Dataset B.

> **Download Status:** `VNP46A2` HDF5 granules were **assessed only and NOT downloaded**. Product availability on LAADS DAAC was verified via the public directory listing (`2025/001.json`).

## 1. Product Availability & Identifier
- **Product Identifier**: `VNP46A2` — *VIIRS/NPP Gap-Filled Lunar BRDF-Adjusted Nighttime Lights Daily L3 Global 500m (15 arc-second) Linear Lat Lon Grid*, **Collection 2.0** (`002`, archive ID `5200`).
- **Temporal Resolution**: Daily (`~365` granules per year per tile).
- **LAADS DAAC Availability Check**: Querying `https://ladsweb.modaps.eosdis.nasa.gov/archive/allData/5200/VNP46A2/2025/001.json` returned `540` global tile entries including `VNP46A2.A2025001.h26v06.002.2025046181100.h5` for Kolkata's tile `h26v06` (which also appeared in the `InputPointer` metadata of our `VNP46A3.A2025001` granule).

## 2. Documented QA Layers (`VNP46A2` Collection 2.0)
Per the *NASA Black Marble Collection 2.0 User Guide*, `VNP46A2` provides pixel-level daily QA fields not present in `VNP46A3`:
- **`Mandatory_Quality_Flag`**:
  - `0` = High-quality retrieval
  - `1` = Poor-quality retrieval (outlier / potential cloud contamination)
  - `2` = Poor-quality due to other conditions
  - `3` = Lunar eclipse
  - `4` = Aurora
  - `5` = Glint
  - `255` = No retrieval / Fill value
- **`QF_Cloud_Mask`** (16-bit unsigned bitmask):
  - **Bit 0**: Day/Night (`0` = Night, `1` = Day)
  - **Bits 1–3**: Land/Water Background (`000` = Land & Desert, `001` = Land no Desert, `010` = Inland Water, `011` = Sea Water, `101` = Coastal)
  - **Bits 4–5**: Cloud Mask Quality (`00` = Poor, `01` = Low, `10` = Medium, `11` = High)
  - **Bits 6–7**: Cloud Detection Confidence (`00` = Confident Clear, `01` = Probably Clear, `10` = Confident Cloudy)
- **QA Screening Consideration**: Daily `VNP46A2` requires bitmask decoding on `QF_Cloud_Mask` and `Mandatory_Quality_Flag == 0` filtering across 365 files/year, and Kolkata experiences heavy monsoon cloud cover (June–August), leaving many daily retrievals cloudy or gap-filled.

## 3. Spatial Resolution & Streetlight Limitation
- Native resolution is **15 arc-seconds** (`~461 m × 428 m` at Kolkata's latitude, projected to `450 m` in `EPSG:32645`), commonly referred to as `~500 m`.
- At `~500 m` scale, a single pixel spans multiple city blocks; VIIRS radiance measures **broad ambient nighttime brightness** and **cannot identify individual streetlights** or sidewalk illumination.

## 4. Authentication & Download Constraints
- **Authentication**: Downloading `.h5` granules from `https://ladsweb.modaps.eosdis.nasa.gov/archive/allData/5200/` requires **NASA Earthdata Login** authentication (via `EARTHDATA_TOKEN` Bearer token or `~/.netrc` for `urs.earthdata.nasa.gov`). Unauthenticated requests without credentials are rejected.
- **Volume & Throughput**: Based on observed LAADS DAAC transfer rates (`~187 KB/s` per stream during `VNP46A3` acquisition, `~120 MB` per granule), downloading `365` daily `VNP46A2` files (`~40+ GB`/year) would require multi-hour transfers and substantial local storage outside Git.

## 5. `VNP46A2` (Daily) vs. `VNP46A3` (Monthly) Pipeline
| Aspect | `VNP46A2` (Assessed) | `VNP46A3` (Implemented) |
|---|---|---|
| Temporal resolution | Daily (`~365` granules/year) | Monthly composite (`12` granules/year) |
| QA layers | `Mandatory_Quality_Flag`, `QF_Cloud_Mask` | `AllAngle_Composite_Snow_Free_Quality` (`0`=Good `>3` obs, `1`=Poor `<=3` obs, `2`=Gap-filled, `255`=Fill) |
| Suitability for PathPilot | High storage/download overhead; unnecessary for annual baseline | Compact (`12` bands), directly supports monthly seasonal comparison |
