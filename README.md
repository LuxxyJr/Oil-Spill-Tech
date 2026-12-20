<div align="center">

# Nautica Vera (SlickTrack) — Satellite Oil-Spill Detection & AIS Vessel Attribution

**Smart India Hackathon (SIH) 2026 · Problem Statement `26143` · Theme: Disaster Management · Category: Software**  
**Team `Deadlock@123` (Team ID: `151717`)**

*Leveraging Sentinel-1 C-SAR imagery, physics-informed drift modeling, and AIS trajectory correlation to detect marine oil spills, attribute probable source vessels, and generate auditable MARPOL-ready dossiers.*

[![Live Demo](https://img.shields.io/badge/Live%20Demo-GitHub%20Pages-B91C1C?style=for-the-badge&logo=github)](https://luxxyjr.github.io/Oil-Spill-Tech/)
[![Demo Video](https://img.shields.io/badge/Demo%20Video-YouTube-FF0000?style=for-the-badge&logo=youtube&logoColor=white)](https://youtu.be/zPAj-48SX18)
[![SIH 2026](https://img.shields.io/badge/SIH%202026-PS%2026143-1E293B?style=for-the-badge)](docs/PS26143_Full_Proposal.pdf)
[![Backend](https://img.shields.io/badge/Backend-FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)](backend/app.py)
[![Frontend](https://img.shields.io/badge/Frontend-React%20%2B%20TypeScript-3178C6?style=for-the-badge&logo=react&logoColor=white)](frontend/package.json)

</div>

---

## Table of Contents

1. [Problem Statement & Motivation](#1-problem-statement--motivation)
2. [Solution Overview & Core USPs](#2-solution-overview--core-usps)
3. [Prototype Showcase (SlickTrack UI)](#3-prototype-showcase-slicktrack-ui)
4. [End-to-End Technical Architecture](#4-end-to-end-technical-architecture)
5. [Decision Logic & Evidence-Gated Attribution](#5-decision-logic--evidence-gated-attribution)
6. [Codebase Implementation & Pipeline Walkthrough](#6-codebase-implementation--pipeline-walkthrough)
7. [Local Setup & Running the Platform](#7-local-setup--running-the-platform)
8. [GitHub Pages Static Demo](#8-github-pages-static-demo)
9. [Feasibility, Risk Mitigation & Roadmap](#9-feasibility-risk-mitigation--roadmap)
10. [Research Basis & References](#10-research-basis--references)

---

## 1. Problem Statement & Motivation

- **Problem Statement ID:** `26143`
- **Title:** *Leveraging satellite imagery to determine oil spills at sea along with AIS data correlations to identify the vessel responsible for the spill*
- **The Operational Gap:** Oil spills at sea are frequently detected in satellite imagery, but **a satellite image only shows a slick — not its history**. Maritime responders and investigators need to know:
  1. **Where** did the slick originate and **when** was it released?
  2. **Which vessel(s)** match the spatiotemporal origin window?
  3. **Where** is the slick drifting next, **what** sensitive coastal assets will it hit, and **when**?
  4. **How certain** is the attribution, and what is the **auditable evidence trail**?

| Before (Current Reality) | After (Nautica Vera / SlickTrack) |
|---|---|
| Fragmented satellite, metocean, and AIS data | Unified EO + AIS + ocean-state intelligence |
| Manual source correlation & proximity-only guesses | Backward-drift hindcast + AIS trajectory correlation |
| Limited incident reconstruction across passes | Time-indexed **4D Incident Twin** |
| Hard-to-trace uncertainty & no audit trail | Evidence-gated attribution with SHA-256 dossier |
| Investigation and forecasting handled separately | Joint attribution + forward risk/exposure forecast |

---

## 2. Solution Overview & Core USPs

Nautica Vera follows a seven-stage operational chain:

```text
Observe ──▶ Reconstruct ──▶ Trace ──▶ Attribute ──▶ Forecast & Prioritise ──▶ Evidence ──▶ Human-in-the-Loop
```

1. **4D Incident Twin (`3D Space + Time`):** Links every satellite observation to a single evolving incident ID, maintaining a time-indexed spill history across multiple satellite passes.
2. **Counterfactual Attribution:** Tests candidate vessels against the spill rather than relying on naive proximity — reconstructing hypothetical releases from candidate AIS tracks, comparing simulated trajectories against observed slick evolution, and enforcing validation gates before assigning attribution.
3. **Probabilistic Risk & Evidence Trail:** Forecasts probable spill corridors and arrival-time (ETA) windows over ports, MPAs, mangroves, reefs, and fishing grounds while preserving model versions, inputs, hypotheses, and rejection reasons.
4. **Human-in-the-Loop Governance:** AI ranks candidates and quantifies uncertainty; authorized investigators (Coast Guard, DG Shipping, Disaster Authorities) make the final statutory assessment.

---

## 3. Prototype Showcase (SlickTrack UI)

> **Video Walkthrough:** Watch the full prototype demonstration on YouTube: https://youtu.be/zPAj-48SX18

### 3.1 Overview & High-Resolution Satellite Radar
Interactive tactical map overlaying Sentinel-1 C-SAR slick polygons, AIS vessel tracks, Closest Point of Approach (CPA) telemetry, drift forecast controls, and chain-of-custody seals.

![Overview and Satellite Radar](docs/screenshots/01-overview-radar.png)

### 3.2 SAR Telemetry & Dispersion Analytics
C-band VV backscatter depression profile comparing clean sea (`-10 dB`), emulsion (`-18 dB`), and slick core (`-25 dB` / `-24.2 dB` observed), alongside damping ratio and anisotropy entropy metrics.

![SAR Telemetry and Dispersion Analytics](docs/screenshots/02-sar-telemetry.png)

### 3.3 Vessel Inspection & Statutory Verification
Target vessel profile (`MMSI`, tonnage, navigation status, draft/speed anomalies) paired with a MARPOL Annex I inspection checklist (Oil Record Book, Oily Water Separator, ODME Interlock Telemetry, and Physical Bilge Sampling).

![Vessel Inspection and Statutory Verification](docs/screenshots/03-vessel-inspection.png)

### 3.4 Official Case Report & Tamper-Evident Dossier
Executive summary with SHA-256 evidentiary seal, statutory action notice, and one-click export to PDF, CSV, and GeoJSON for maritime enforcement authorities.

![Official Case Report and Dossier Export](docs/screenshots/04-case-report.png)

### 3.5 Disaster Response & Ecological Protection
NOS-DCP Tier-2 Incident Command view with shoreline landfall ETA countdown, coastal ecological sensitivity directives (mangroves, spawning grounds, reefs), and on-scene response asset dispatch.

![Disaster Response Command](docs/screenshots/05-disaster-response.png)

---

## 4. End-to-End Technical Architecture

### 4.1 14-Stage Target Processing Pipeline (Nautica Vera)

```mermaid
flowchart TD
    S0["Metadata & Sentinel EO (S-1 SAR core, S-2 optical, S-3/S-6 context)"] --> S1["01. Ingest + QC (Normalize, geolocation & quality checks)"]
    S1 --> S2["02. SAR / EO Preprocess (Calibration, masking, speckle/noise controls)"]
    S2 --> S3["03. Spill Detection (Attention U-Net segmentation + calibrated confidence)"]
    S3 --> S4["04. Look-Alike + Temporal QA (Persistent look-alikes & multi-temporal consistency)"]
    S4 --> S5["05. 4D Incident Digital Twin (Single incident ID, state updates across passes)"]
    S5 --> S6["06. Backward Drift / Hindcast (OpenDrift/OpenOil ensemble with wind, wave & current forcing)"]
    S6 --> S7["07. AIS Candidate Retrieval (Origin envelope + time window -> filtered vessel tracks)"]
    S7 --> S8{"08. Observation-Count Gate"}
    S8 -- "3+ passes + quality gates" --> S9["09. Counterfactual Attribution (Simulate candidate releases vs. observed states)"]
    S8 -- "1-2 passes or weak AIS" --> S8B["1-2 Pass Path (Candidate ranking only; no forced attribution)"]
    S9 --> S10["10. Forward Drift Forecast (Probabilistic spill corridors + arrival windows)"]
    S8B --> S10
    S10 --> S11["11. Risk + Exposure (Forecast probability x EEZ, ports, MPAs, mangroves, reefs)"]
    S11 --> S12["12. Evidence Graph + PostGIS (Provenance, model versions, hypotheses, rejection reasons)"]
    S12 --> S13["13. Decision Interface (Map, timeline, confidence band, exportable report)"]
    S13 --> S14["14. Human Review / Response (Coast Guard / Disaster Authority final decision)"]
```

### 4.2 Technology Stack

| Layer | Technologies |
|---|---|
| **Frontend (Implemented)** | React 19, TypeScript, Vite, Tailwind CSS v4, Leaflet, jsPDF, Lucide Icons |
| **Backend (Implemented)** | Python, FastAPI, Uvicorn, Shapely, Requests |
| **AI / ML & EO Processing** | PyTorch (Attention U-Net / ResNet-34 backbone), ESA SNAP (`preprocessing_graph.xml`), Rasterio / GeoTIFF |
| **Data Sources** | Sentinel-1 C-SAR GRD (Copernicus / Sentinel Hub), DARTIS 2019 dataset, Global Fishing Watch (AIS), Natural Earth / World EEZ boundaries |
| **Target Extensions (Roadmap)** | Sentinel-2 MSI, Sentinel-3/6, OpenDrift / OpenOil, ERA5 / HYCOM / WAVEWATCH-III / INCOIS forcing, PostGIS Evidence Graph |

---

## 5. Decision Logic & Evidence-Gated Attribution

A core principle of Nautica Vera is **never forcing attribution when evidence is weak**:

- **1 Satellite Pass:** No vessel attribution is assigned; outputs detection geometry, confidence, and forward drift forecast only.
- **2 Satellite Passes:** Candidate ranking with explicit low-evidence warning.
- **3+ Passes + Quality Gates:** Full counterfactual hypothesis testing comparing simulated vessel releases against multi-temporal observed slick states.
- **No AIS Match / Dark Vessel:** Explicitly surfaces `likely_dark_vessel` rather than hiding or suppressing the detection.
- **Forecast Without Forced Attribution:** Forward spill trajectory and coastal exposure forecasting continues regardless of attribution certainty so response teams are never delayed.

---

## 6. Codebase Implementation & Pipeline Walkthrough

This repository implements the core SAR-to-dashboard pipeline and the interactive `SlickTrack` frontend:

### 6.1 Repository Structure

```text
├── .github/workflows/
│   └── deploy-pages.yml          # Automated GitHub Pages build & deployment
├── backend/
│   ├── app.py                    # FastAPI server exposing detections, attribution & health endpoints
│   └── requirements.txt          # Backend Python dependencies
├── docs/
│   ├── PS26143_Full_Proposal.pdf # SIH 2026 full proposal document
│   ├── SIH2026-IDEA-Presentation-Format.pptx (1).pdf
│   └── screenshots/              # Prototype UI snapshots embedded in this README
├── frontend/
│   ├── src/
│   │   ├── components/           # Radar map, 3D globe, telemetry charts, vessel inspection, case report, disaster response
│   │   ├── data/                 # Static demo scenario data for GitHub Pages
│   │   ├── services/             # API client, crypto/SHA-256 seals, PDF/CSV/GeoJSON export, offline storage
│   │   └── App.tsx
│   └── package.json
├── src/
│   ├── ingestion/                # sentinel_hub_client.py — Copernicus / Sentinel Hub scene retrieval
│   ├── preprocessing/            # preprocessing_graph.xml (ESA SNAP) & check_scene_candidates.py
│   ├── segmentation/             # dataset.py, train.py, validate_patches.py, infer_scene.py, extract_detections.py
│   ├── attribution/              # gfw_client.py & fetch_ais_candidates.py — AIS vessel correlation
│   ├── product/                  # export_frontend_data.py & dashboard_data.py
│   ├── utils/                    # common.py shared utilities
│   ├── pipeline.py               # End-to-end pipeline orchestrator
│   └── run.py                    # CLI entry point
├── run_backend.cmd               # Windows helper to start FastAPI
└── run_frontend.cmd              # Windows helper to start Vite dev server
```

### 6.2 Running the ML & Geospatial Pipeline

1. **Preprocess Sentinel-1 GRD in ESA SNAP:**
   ```text
   src/preprocessing/preprocessing_graph.xml
   ```
2. **Train & validate the DARTIS oil-slick segmentation model:**
   ```bash
   python src/segmentation/train.py
   python src/segmentation/validate_patches.py
   ```
3. **Run full-scene inference (writes probability raster):**
   ```bash
   python src/segmentation/infer_scene.py --write-prob
   ```
4. **Extract geospatial slick detections (GeoJSON + mask):**
   ```bash
   python src/segmentation/extract_detections.py --prob data/processed/slick_prob.tif
   ```
5. **Export detections for the backend and frontend:**
   ```bash
   python src/product/export_frontend_data.py --detected-at 2019-05-22T15:56:43Z
   ```

---

## 7. Local Setup & Running the Platform

### 7.1 Configure Environment Variables
Copy the example environment file and add your API credentials:
```bash
cp frontend/.env.example .env
```
- `SH_CLIENT_ID` & `SH_CLIENT_SECRET` — Sentinel Hub / Copernicus Data Space credentials
- `GFW_TOKEN` — Global Fishing Watch AIS API token

> **Security:** `.env`, `data/`, `models/`, and `outputs/` are excluded via [.gitignore](.gitignore). Never commit credentials to version control.

### 7.2 Start the Backend API
```bash
pip install -r backend/requirements.txt
uvicorn backend.app:app --reload --host 127.0.0.1 --port 8000
```
*(Or double-click / run `run_backend.cmd` on Windows.)*

### 7.3 Start the Frontend Dashboard
```bash
cd frontend
npm install
npm run dev
```
*(Or run `run_frontend.cmd` on Windows.)*

---

## 8. GitHub Pages Static Demo

- **Live URL:** https://luxxyjr.github.io/Oil-Spill-Tech/
- Deployed automatically from `main` via [deploy-pages.yml](.github/workflows/deploy-pages.yml).
- **Important Note:** GitHub Pages serves the static React frontend demo only. Live backend SAR inference, AIS attribution, and Sentinel search require a running FastAPI backend. Preloaded incidents in the static demo are demonstration scenarios, not verified operational reports.

---

## 9. Feasibility, Risk Mitigation & Roadmap

### Key Challenges & Mitigations
| Challenge | Mitigation Strategy |
|---|---|
| **SAR Look-Alikes / Low Wind** | Look-alike subgroup testing, multi-temporal change detection, human-in-the-loop review |
| **AIS Transmission Gaps** | Quality flags, multi-provider comparison, explicit `no-match` / `likely_dark_vessel` state |
| **Drift & Origin Uncertainty** | Ensemble wind/wave/current forcing, residual tracking, real-incident validation |
| **Coverage & Domain Shift** | Observation-count gate, live Copernicus coverage audit, Indian EEZ external validation set |
| **AIS Data Licensing** | Provider-neutral adapters (GFW for research; licensed/government AIS feeds for production) |

### Implementation Roadmap
- **Phase 1 — Prototype (Current):** Attention U-Net SAR segmentation + AIS candidate matching + `SlickTrack` interactive dashboard & dossier export.
- **Phase 2 — Pilot:** Multi-pass 4D Incident Twin + OpenDrift/OpenOil ensemble hindcast/forecast + Sentinel-2/3/6 & INCOIS integration over Indian EEZ AOIs.
- **Phase 3 — Deployment:** Authorized government/coast-guard AIS feeds, PostGIS evidence graph, and operational monitoring.

---

## 10. Research Basis & References

- **Chen & Wang (2022)** — *Attention U-Net for SAR oil-spill detection* — [doi.org/10.3390/ijerph191912315](https://doi.org/10.3390/ijerph191912315)
- **Prajapati et al. (2025)** — *GSCAT-UNET* — [doi.org/10.1016/j.marpolbul.2025.117583](https://doi.org/10.1016/j.marpolbul.2025.117583)
- **Pärt et al. (2023)** — *OpenDrift trajectory forecasting* — [doi.org/10.1016/j.marpolbul.2023.115497](https://doi.org/10.1016/j.marpolbul.2023.115497)
- **Trinadha Rao et al. (2024)** — *Bay of Bengal Lagrangian coherent structures* — [doi.org/10.1038/s41598-024-58783-4](https://doi.org/10.1038/s41598-024-58783-4)
- **Rajendran et al. (2021)** — *Wakashio oil spill using Sentinel-1/2* — [doi.org/10.1016/j.envpol.2021.116618](https://doi.org/10.1016/j.envpol.2021.116618)
- **Sun et al. (2018)** — *Sanchi multisensor oil-spill tracking* — [doi.org/10.1002/2018GL077433](https://doi.org/10.1002/2018GL077433)
- **Copernicus Data Space STAC / Catalog API** — [documentation.dataspace.copernicus.eu/APIs/STAC.html](https://documentation.dataspace.copernicus.eu/APIs/STAC.html)
- **Data Sources:** ESA Sentinel-1 (`esa.int`) · INCOIS RSMC (`incois.gov.in`)
