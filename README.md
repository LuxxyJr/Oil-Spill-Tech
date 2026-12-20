<div align="center">

# SlickTrack — Satellite Oil-Spill Detection & AIS Attribution

**Team SegFault · Smart India Hackathon (SIH) 2026 · Problem Statement `PS26143`**

*Sentinel-1 C-SAR oil-slick segmentation, AIS vessel trajectory correlation, and MARPOL-ready investigative dossier generation.*

[![Live Demo](https://img.shields.io/badge/Live%20Demo-GitHub%20Pages-B91C1C?style=for-the-badge&logo=github)](https://luxxyjr.github.io/Oil-Spill-Tech/)
[![SIH 2026](https://img.shields.io/badge/SIH%202026-PS26143-1E293B?style=for-the-badge)](docs/PS26143_Full_Proposal.pdf)
[![Backend](https://img.shields.io/badge/Backend-FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)](backend/app.py)
[![Frontend](https://img.shields.io/badge/Frontend-React%20%2B%20TypeScript-3178C6?style=for-the-badge&logo=react&logoColor=white)](frontend/package.json)

</div>

---

## Prototype Showcase

### 1. Overview & High-Resolution Satellite Radar
Interactive tactical map overlaying Sentinel-1 C-SAR slick polygons, AIS vessel tracks, Closest Point of Approach (CPA) telemetry, drift forecast controls, and chain-of-custody seals.

![Overview and Satellite Radar](docs/screenshots/01-overview-radar.png)

### 2. SAR Telemetry & Dispersion Analytics
C-band VV backscatter depression profiles (clean sea vs. emulsion vs. slick core), damping ratios, and anisotropy metrics.

![SAR Telemetry and Dispersion Analytics](docs/screenshots/02-sar-telemetry.png)

### 3. Vessel Inspection & Statutory Verification
Target vessel profile paired with a MARPOL Annex I inspection checklist (Oil Record Book, Oily Water Separator, ODME Interlock Telemetry, and Bilge Sampling).

![Vessel Inspection and Statutory Verification](docs/screenshots/03-vessel-inspection.png)

### 4. Official Case Report & Tamper-Evident Dossier
Executive summary with SHA-256 evidentiary seal and one-click export to PDF, CSV, and GeoJSON.

![Official Case Report and Dossier Export](docs/screenshots/04-case-report.png)

### 5. Disaster Response & Ecological Protection
NOS-DCP Tier-2 Incident Command view with shoreline impact ETA, ecological sensitivity directives, and on-scene response asset dispatch.

![Disaster Response Command](docs/screenshots/05-disaster-response.png)

---

## Core Objectives

- **Detect** potential oil slicks in Sentinel-1 C-SAR GRD imagery.
- **Vectorize** detections into geospatial slick objects with area, bounding box, elongation, and confidence metrics.
- **Correlate** likely slick origin windows with AIS vessel tracks to surface ranked investigative leads (not legal guilt claims).
- **Support Response & Enforcement** with exportable PDF/GeoJSON/CSV dossiers and coastal contingency tracking.

---

## Pipeline Architecture

```mermaid
flowchart LR
    A[Sentinel-1 GRD] --> B[ESA SNAP Preprocessing]
    B --> C[U-Net Segmentation]
    C --> D[Geospatial Slick Extraction]
    D --> E[AIS Vessel Correlation]
    E --> F[FastAPI Backend]
    F --> G[SlickTrack React Dashboard]
```

### End-to-End Execution

1. **Preprocess Sentinel-1 GRD in ESA SNAP:**
   ```text
   src/preprocessing/preprocessing_graph.xml
   ```
2. **Train & validate the DARTIS oil-slick segmentation model:**
   ```bash
   python src/segmentation/train.py
   python src/segmentation/validate_patches.py
   ```
3. **Run full-scene inference:**
   ```bash
   python src/segmentation/infer_scene.py --write-prob
   ```
4. **Extract geospatial slick detections:**
   ```bash
   python src/segmentation/extract_detections.py --prob data/processed/slick_prob.tif
   ```
5. **Export detections for the backend and frontend:**
   ```bash
   python src/product/export_frontend_data.py --detected-at 2019-05-22T15:56:43Z
   ```

---

## Local Setup

### 1. API Credentials
Copy the environment template and configure your API keys:
```bash
cp frontend/.env.example .env
```
- `SH_CLIENT_ID` & `SH_CLIENT_SECRET` — Sentinel Hub / Copernicus credentials
- `GFW_TOKEN` — Global Fishing Watch AIS data token

> **Security note:** Never commit `.env` files, and rotate any credentials pasted in chat before using them.

### 2. Start the Backend API
```bash
pip install -r backend/requirements.txt
uvicorn backend.app:app --reload --host 127.0.0.1 --port 8000
```
*(Or run `run_backend.cmd` on Windows.)*

### 3. Start the Frontend Dashboard
```bash
cd frontend
npm install
npm run dev
```
*(Or run `run_frontend.cmd` on Windows.)*

---

## GitHub Pages Demo

- The static frontend demo is deployed automatically from `main` via [deploy-pages.yml](.github/workflows/deploy-pages.yml).
- **Live URL:** https://luxxyjr.github.io/Oil-Spill-Tech/
- **Note:** GitHub Pages hosts the static frontend demo only. Live backend detection, AIS attribution, and Sentinel search require a separately deployed FastAPI instance. Preloaded incidents in the static demo are demonstration scenarios, not verified operational reports.

---

## Project Structure

```text
├── .github/workflows/     # GitHub Pages deployment workflow
├── backend/               # FastAPI service (app.py, requirements.txt)
├── docs/                  # SIH 2026 proposal, presentation, and UI screenshots
├── frontend/              # React + TypeScript + Vite + Leaflet dashboard
├── src/
│   ├── ingestion/         # Sentinel Hub client
│   ├── preprocessing/     # ESA SNAP graph & scene candidate checks
│   ├── segmentation/      # DARTIS dataset, U-Net training, inference, extraction
│   ├── attribution/       # Global Fishing Watch & AIS candidate correlation
│   ├── product/           # Frontend data export & dashboard helpers
│   └── pipeline.py        # Orchestrated pipeline runner
├── run_backend.cmd        # Windows helper to launch FastAPI
└── run_frontend.cmd       # Windows helper to launch Vite dev server
```

---

## Important Positioning

- This platform is an **investigative lead-generation tool**.
- Always output top candidate vessels with confidence scores and supporting explanations.
- Do **not** claim a single vessel is legally guilty.
- Do **not** claim state-of-the-art segmentation accuracy unless formally benchmarked.
- If no AIS vessel matches, explicitly report `likely_dark_vessel` rather than hiding the detection.

## Next Product Milestones

- [ ] Add drift/backtracking using wind and ocean-current (ERA5 / MetOcean) data.
- [ ] Score vessels by proximity, temporality, route alignment, speed/course anomalies, and AIS transmission gaps.
- [ ] Generate automated inspection packet PDF/HTML exports with map, slick geometry, ranked candidates, and audit trail.
- [ ] Replace placeholder attribution scoring with full track-geometry scoring once live AIS responses are confirmed.
