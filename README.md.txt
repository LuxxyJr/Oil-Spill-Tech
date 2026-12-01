SegFault - SIH 2026 PS26143

Satellite-based oil-spill detection and AIS vessel attribution.

Goal
- Detect potential oil slicks in Sentinel-1 SAR imagery.
- Convert detections into geospatial slick objects with area, bbox, elongation, and confidence.
- Correlate likely slick source windows with AIS vessel tracks.
- Produce confidence-ranked investigative leads, not legal guilt claims.

Current Pipeline
1. Preprocess Sentinel-1 GRD in ESA SNAP using:
   src/preprocessing/preprocessing_graph.xml
2. Train/validate the DARTIS oil-slick segmentation model:
   python src/segmentation/train.py
   python src/segmentation/validate_patches.py
3. Run full-scene inference:
   python src/segmentation/infer_scene.py --write-prob
4. Extract geospatial slick detections:
   python src/segmentation/extract_detections.py --prob data/processed/slick_prob.tif
5. Export detections for the backend and frontend:
   python src/product/export_frontend_data.py --detected-at 2019-05-22T15:56:43Z
6. Start the backend API:
   pip install -r backend/requirements.txt
   uvicorn backend.app:app --reload --host 127.0.0.1 --port 8000
7. Start the frontend dashboard:
   cd frontend
   npm install
   npm run dev

GitHub Pages Demo
- The frontend demo is deployed from `main` by `.github/workflows/deploy-pages.yml`.
- After the first successful workflow run, it is available at https://luxxyjr.github.io/Oil-Spill-Tech/.
- This is a static frontend demo only. The FastAPI backend is not hosted by GitHub Pages, so backend-backed detection, attribution, and Sentinel search features require a separately deployed API.
- Preloaded incidents are demonstration scenarios, not verified operational reports.

API Credentials
- Copy .env.example to .env.
- Rotate any credentials pasted in chat before using them.
- Set SH_CLIENT_ID and SH_CLIENT_SECRET for Sentinel Hub / Copernicus.
- Set GFW_TOKEN for Global Fishing Watch AIS data.

Important Positioning
- The product is an investigative lead-generation tool.
- Always output top candidate vessels with confidence/explanation.
- Do not claim a single vessel is guilty.
- Do not claim state-of-the-art segmentation accuracy unless benchmarked.
- If no AIS vessel matches, report likely_dark_vessel instead of hiding the result.

Best Next Product Work
- Add drift/backtracking using wind and ocean-current data.
- Score vessels by proximity, temporality, route alignment, speed/course behavior, and AIS gaps.
- Generate an inspection packet PDF/HTML with map, slick geometry, ranked candidates, and audit trail.
- Replace placeholder attribution scoring with track-geometry scoring once live AIS responses are confirmed.
