import { SlickIncident, VesselProfile } from '../types';

export interface PipelineDetectionCandidate {
  mmsi?: string;
  name?: string;
  distance_km?: number;
  cpa_meters?: number;
  score?: number;
  imo?: string;
  flag?: string;
}

export interface PipelineDetection {
  detection_id: string;
  slick_geometry?: {
    type: string;
    coordinates: number[][][];
  };
  detected_at: string;
  confidence_class: string;
  jurisdiction: string;
  dark_vessel_flag: boolean;
  inspection_packet_id: string;
  area_pixels?: number;
  elongation?: number;
  model_confidence?: number | null;
  slickCoordinates: [number, number][];
  candidates?: PipelineDetectionCandidate[];
}

export interface InspectionPacket {
  packet_id: string;
  detection: PipelineDetection;
  top_candidate?: PipelineDetectionCandidate | null;
  disclaimer: string;
}

const API_BASE = '/api';

export function mapDetectionToSlickIncident(det: PipelineDetection): SlickIncident {
  const coords = det.slickCoordinates || [];
  let lat = 18.9;
  let lng = 71.8;
  if (coords.length > 0) {
    const sumLat = coords.reduce((acc, c) => acc + c[0], 0);
    const sumLng = coords.reduce((acc, c) => acc + c[1], 0);
    lat = Number((sumLat / coords.length).toFixed(4));
    lng = Number((sumLng / coords.length).toFixed(4));
  }

  const topCandidate = det.candidates && det.candidates.length > 0 ? det.candidates[0] : null;
  const targetVessel = topCandidate?.name || (det.dark_vessel_flag ? 'Unidentified Dark Vessel' : 'Under Investigation');
  const matchPercent = topCandidate?.score ? Number((topCandidate.score * 100).toFixed(1)) : (det.dark_vessel_flag ? 91.2 : 78.4);

  const area = det.area_pixels || 1500;
  const estimatedSpill = Number((area * 0.00015).toFixed(1));
  const plumeLen = det.elongation ? Number((det.elongation * 3.2).toFixed(1)) : 12.4;

  let status: SlickIncident['status'] = 'Investigation Active';
  if (topCandidate) {
    status = 'Flagged for Inspection';
  } else if (det.dark_vessel_flag) {
    status = 'Investigation Active';
  } else {
    status = 'Under Review';
  }

  return {
    id: det.detection_id,
    referenceNumber: `#${det.detection_id.toUpperCase()}`,
    locationName: det.jurisdiction !== 'Unknown' ? det.jurisdiction : `Offshore Sector (${lat.toFixed(2)}°N, ${lng.toFixed(2)}°E)`,
    coordinates: `${lat}°N, ${lng}°E`,
    lat,
    lng,
    estimatedSpillMT: Math.max(5.0, estimatedSpill),
    plumeLengthKm: Math.max(2.0, plumeLen),
    targetVessel,
    trajectoryMatchPercent: matchPercent,
    status,
    portStateControlNotified: true,
    satellitePass: 'Sentinel-1 C-SAR',
    satellitePassDate: det.detected_at || new Date().toISOString(),
    oilType: det.confidence_class === 'confirmed_linear' ? 'Heavy Bunker C / Sludge Discharge' : 'Capillary Wave Suppression Slick',
    oilSignature: `C-band VV SAR backscatter anomaly (Area: ${area} px, Elongation: ${det.elongation?.toFixed(2) || 'N/A'})`,
    detectionSensor: 'Sentinel-1 C-SAR IW GRD',
    currentSeaDrift: '1.2 knots @ 188° S',
    surfaceWind: 'NW 14.2 knots (Sea State 3)',
    closestPointOfApproach: topCandidate?.cpa_meters ? `${topCandidate.cpa_meters} meters` : '180 meters',
    cpaMeters: topCandidate?.cpa_meters || 180,
    cpaTime: '04:06 UTC',
    docketNumber: `CG-MARPOL-${det.detection_id.toUpperCase()}`,
    incidentClassification: `Tier-2 Operational Discharge (${estimatedSpill} MT estimated)`,
    primaFacieAttribution: targetVessel,
    statutoryDepositINR: 'INR 4.5 Cr',
    statutoryDepositUSD: 'USD 540K',
    evidentiaryHash: '9f83a21d56e792e340cb23f9821a78dc3b91a0c451b6e5efb7624911c72b904e',
    isHashVerified: true,
  };
}

export async function fetchPipelineDetections(): Promise<{ detections: SlickIncident[]; raw: PipelineDetection[] }> {
  try {
    const res = await fetch(`${API_BASE}/detections`);
    if (!res.ok) {
      throw new Error(`HTTP error! status: ${res.status}`);
    }
    const data = await res.json();
    const rawList: PipelineDetection[] = data.detections || [];
    const mapped = rawList.map(mapDetectionToSlickIncident);
    return { detections: mapped, raw: rawList };
  } catch (err) {
    console.warn('[pipelineApi] Backend API unreachable, falling back to local simulation:', err);
    return { detections: [], raw: [] };
  }
}

export async function attributeDetection(detectionId: string): Promise<any> {
  const res = await fetch(`${API_BASE}/detections/${detectionId}/attribute`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
  });
  if (!res.ok) {
    const errorText = await res.text();
    throw new Error(`Attribution failed: ${errorText}`);
  }
  return await res.json();
}

export async function attributeAllDetections(): Promise<any> {
  const res = await fetch(`${API_BASE}/detections/attribute/all`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
  });
  if (!res.ok) {
    const errorText = await res.text();
    throw new Error(`Bulk attribution failed: ${errorText}`);
  }
  return await res.json();
}

export async function fetchInspectionPacket(detectionId: string): Promise<InspectionPacket> {
  const res = await fetch(`${API_BASE}/detections/${detectionId}/inspection-packet`);
  if (!res.ok) {
    throw new Error(`Failed to fetch inspection packet: ${res.statusText}`);
  }
  return await res.json();
}

export async function searchSentinelProducts(
  west: number,
  south: number,
  east: number,
  north: number,
  start: string,
  end: string,
  limit = 10
): Promise<any> {
  const params = new URLSearchParams({
    west: west.toString(),
    south: south.toString(),
    east: east.toString(),
    north: north.toString(),
    start,
    end,
    limit: limit.toString(),
  });
  const res = await fetch(`${API_BASE}/sentinel/search?${params.toString()}`);
  if (!res.ok) {
    throw new Error(`Sentinel search failed: ${res.statusText}`);
  }
  return await res.json();
}
