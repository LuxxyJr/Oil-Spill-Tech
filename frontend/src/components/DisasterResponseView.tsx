import React, { useState, useMemo } from 'react';
import { SlickIncident, LiveMarineConditions } from '../types';
import { downloadIcsActionLogPDF } from '../services/exportService';
import { 
  ShieldAlert, 
  Wind, 
  Waves, 
  Radio, 
  Users, 
  Truck, 
  Anchor, 
  Leaf, 
  Clock, 
  CheckCircle2, 
  Circle, 
  AlertTriangle,
  FileText,
  PhoneCall,
  Send,
  LifeBuoy,
  Navigation,
  MapPin,
  Flame,
  Check,
  Megaphone
} from 'lucide-react';

interface DisasterResponseViewProps {
  incident: SlickIncident;
  marineConditions: LiveMarineConditions;
}

interface ProtectionZone {
  id: string;
  name: string;
  esiScore: string;
  category: string;
  distanceKm: number;
  timeToLandfallHrs: number;
  requiredBoomMeters: number;
  isBoomDeployed: boolean;
  priority: 'Immediate Critical' | 'High Risk' | 'Monitored';
  description: string;
}

interface ResponseAsset {
  id: string;
  name: string;
  type: string;
  status: 'Deployed' | 'En Route' | 'Standby';
  quantity: string;
}

function getZonesForIncident(incident: SlickIncident): ProtectionZone[] {
  const name = incident.locationName || '';
  const lng = incident.lng || 69.4;
  const lat = incident.lat || 18.2;
  const mass = incident.estimatedSpillMT || 28;

  if (name.includes('Bay of Bengal') || lng > 80) {
    return [
      {
        id: 'pz-1',
        name: 'Sundarbans Biosphere Mangrove Delta',
        esiScore: 'ESI 10A (Critical)',
        category: 'Intertidal Wetland & Biosphere Reserve',
        distanceKm: Math.round(mass * 1.2 * 10) / 10,
        timeToLandfallHrs: Math.round((mass * 1.5) * 10) / 10,
        requiredBoomMeters: 3500,
        isBoomDeployed: true,
        priority: 'Immediate Critical',
        description: 'Dense mangrove root system vulnerable to oil entrapment. High priority for deflection booming at estuary mouths.'
      },
      {
        id: 'pz-2',
        name: 'Dhamra & Gahirmatha Turtle Sanctuary',
        esiScore: 'ESI 9C (High)',
        category: 'Olive Ridley Sea Turtle Mass Nesting Grounds',
        distanceKm: Math.round(mass * 1.8 * 10) / 10,
        timeToLandfallHrs: Math.round((mass * 2.2) * 10) / 10,
        requiredBoomMeters: 2200,
        isBoomDeployed: false,
        priority: 'High Risk',
        description: 'Mass nesting season active. Sorbent booms and non-toxic mechanical skimming enforced.'
      },
      {
        id: 'pz-3',
        name: 'Paradip Port Fairway Channel',
        esiScore: 'ESI 6B (Moderate)',
        category: 'Commercial Shipping Corridor & Finfish Zone',
        distanceKm: Math.round(mass * 2.5 * 10) / 10,
        timeToLandfallHrs: Math.round((mass * 3.1) * 10) / 10,
        requiredBoomMeters: 1200,
        isBoomDeployed: false,
        priority: 'Monitored',
        description: 'Port authority traffic control in effect. In-situ skimmers active near outer fairway buoy.'
      }
    ];
  } else if (name.includes('Oman') || lng < 65) {
    return [
      {
        id: 'pz-1',
        name: 'Masirah Island Coral Reef & Sanctuary',
        esiScore: 'ESI 10B (Critical)',
        category: 'Fringing Coral Reef & Shellfish Ecosystem',
        distanceKm: Math.round(mass * 1.1 * 10) / 10,
        timeToLandfallHrs: Math.round((mass * 1.4) * 10) / 10,
        requiredBoomMeters: 4000,
        isBoomDeployed: true,
        priority: 'Immediate Critical',
        description: 'High coral sensitivity. Chemical dispersant ban enforced within 10km reef radius.'
      },
      {
        id: 'pz-2',
        name: 'Daymaniyat Archipelago Marine Reserve',
        esiScore: 'ESI 9A (High)',
        category: 'Protected Turtle Breeding Islands',
        distanceKm: Math.round(mass * 1.6 * 10) / 10,
        timeToLandfallHrs: Math.round((mass * 2.0) * 10) / 10,
        requiredBoomMeters: 2800,
        isBoomDeployed: false,
        priority: 'High Risk',
        description: 'Sub-surface barrier curtains deployed to protect shallow lagoon coral inlets.'
      },
      {
        id: 'pz-3',
        name: 'Sur Artisanal Fishery & Coastal Belt',
        esiScore: 'ESI 7A (Moderate)',
        category: 'Commercial Tuna & Kingfish Grounds',
        distanceKm: Math.round(mass * 2.4 * 10) / 10,
        timeToLandfallHrs: Math.round((mass * 2.9) * 10) / 10,
        requiredBoomMeters: 1500,
        isBoomDeployed: false,
        priority: 'Monitored',
        description: 'Precautionary fishing prohibition issued by regional maritime safety authority.'
      }
    ];
  } else if (name.includes('Hormuz') || lat > 24) {
    return [
      {
        id: 'pz-1',
        name: 'Larak Island Coral Fringe Reserve',
        esiScore: 'ESI 10A (Critical)',
        category: 'Narrow Passage Coral System',
        distanceKm: Math.round(mass * 0.9 * 10) / 10,
        timeToLandfallHrs: Math.round((mass * 1.2) * 10) / 10,
        requiredBoomMeters: 3200,
        isBoomDeployed: true,
        priority: 'Immediate Critical',
        description: 'Narrow sea passage requires immediate fast-water response boom deployment.'
      },
      {
        id: 'pz-2',
        name: 'Qeshm Island Hara Mangrove Wetland',
        esiScore: 'ESI 9B (High)',
        category: 'Protected Intertidal Wetland',
        distanceKm: Math.round(mass * 1.5 * 10) / 10,
        timeToLandfallHrs: Math.round((mass * 1.9) * 10) / 10,
        requiredBoomMeters: 2600,
        isBoomDeployed: false,
        priority: 'High Risk',
        description: 'Tidal channel gates monitored. Dynamic skimmers positioned at inlet channels.'
      },
      {
        id: 'pz-3',
        name: 'Fujairah Offshore Bunkering Corridor',
        esiScore: 'ESI 5A (Moderate)',
        category: 'Industrial Port & Anchorage Zone',
        distanceKm: Math.round(mass * 2.2 * 10) / 10,
        timeToLandfallHrs: Math.round((mass * 2.7) * 10) / 10,
        requiredBoomMeters: 1000,
        isBoomDeployed: false,
        priority: 'Monitored',
        description: 'Port State Control tugs equipped with high-speed skimmer arms.'
      }
    ];
  } else {
    // Default: Western Seaboard / Raigad / JNPT
    return [
      {
        id: 'pz-1',
        name: 'Raigad Estuarine Mangrove Sanctuary',
        esiScore: 'ESI 10A (Critical)',
        category: 'Intertidal Mudflats & Breeding Mangroves',
        distanceKm: 14.5,
        timeToLandfallHrs: 18.2,
        requiredBoomMeters: 3000,
        isBoomDeployed: true,
        priority: 'Immediate Critical',
        description: 'Mangrove root system vulnerable to oil entrapment. Deflection boom required across inlet mouth.'
      },
      {
        id: 'pz-2',
        name: 'JNPT Spawning Grounds & Fish Nursery',
        esiScore: 'ESI 8B (High)',
        category: 'Coastal Fisheries & Larval Habitat',
        distanceKm: 21.0,
        timeToLandfallHrs: 26.5,
        requiredBoomMeters: 2000,
        isBoomDeployed: false,
        priority: 'High Risk',
        description: 'Active fish breeding zone. Mechanical skimmer priority to prevent sub-surface oil toxicity.'
      },
      {
        id: 'pz-3',
        name: 'Alibaug Public Shoreline & Reef Belt',
        esiScore: 'ESI 6A (Moderate)',
        category: 'Public Coastal & Tourism Zone',
        distanceKm: 28.4,
        timeToLandfallHrs: 35.8,
        requiredBoomMeters: 1500,
        isBoomDeployed: false,
        priority: 'Monitored',
        description: 'Beach crest sorbent boom placement to intercept emulsified oil wash.'
      }
    ];
  }
}

export const DisasterResponseView: React.FC<DisasterResponseViewProps> = ({
  incident,
  marineConditions
}) => {
  // Weather scenario state (Observed vs Severe Weather Forecast)
  const [selectedScenario, setSelectedScenario] = useState<'observed' | 'high_wind' | 'monsoon'>('observed');

  // Interactive Public Advisory Banner State
  const [isAdvisoryIssued, setIsAdvisoryIssued] = useState<boolean>(false);
  const [advisoryMsg, setAdvisoryMsg] = useState<string>('');

  // Interactive Asset Deployment State
  const [assets, setAssets] = useState<ResponseAsset[]>([
    { id: 'asset-1', name: 'ICGS Samudra Preehar (Pollution Control OPV)', type: 'Offshore Vessel', status: 'Deployed', quantity: '1 Vessel' },
    { id: 'asset-2', name: 'Dornier 228 (OSD-II Dispersant Aircraft)', type: 'Aerial Sortie', status: 'En Route', quantity: '2 Aircraft' },
    { id: 'asset-3', name: 'Oleophilic Disc Skimmer Barges', type: 'Recovery Craft', status: 'Deployed', quantity: '3 Units' },
    { id: 'asset-4', name: 'Shoreline Deflection Boom Barriers', type: 'Containment', status: 'En Route', quantity: '2,400 meters' },
  ]);

  // Coastal Protection Zones re-calculated whenever incident changes
  const [zones, setZones] = useState<ProtectionZone[]>(() => getZonesForIncident(incident));

  // Re-sync zones & reset advisory whenever selected incident changes
  React.useEffect(() => {
    setZones(getZonesForIncident(incident));
    setIsAdvisoryIssued(false);
  }, [incident.id, incident.locationName, incident.lat, incident.lng, incident.estimatedSpillMT]);

  // Interactive Protocol Checklist
  const [checklist, setChecklist] = useState<Record<string, boolean>>({
    'p-1': true,
    'p-2': true,
    'p-3': true,
    'p-4': false,
    'p-5': false,
  });

  const toggleZoneBoom = (id: string) => {
    setZones(prev => prev.map(z => z.id === id ? { ...z, isBoomDeployed: !z.isBoomDeployed } : z));
  };

  const toggleChecklist = (id: string) => {
    setChecklist(prev => ({ ...prev, [id]: !prev[id] }));
  };

  const toggleAssetStatus = (id: string) => {
    setAssets(prev => prev.map(a => {
      if (a.id === id) {
        const nextStatus = a.status === 'Standby' ? 'En Route' : a.status === 'En Route' ? 'Deployed' : 'Standby';
        return { ...a, status: nextStatus };
      }
      return a;
    }));
  };

  const handleIssueAdvisory = () => {
    setIsAdvisoryIssued(true);
    setAdvisoryMsg(`Emergency Coastal Advisory Issued: Fishing Prohibition & Zone 4 Marine Exclusion Active for ${incident.referenceNumber}.`);
  };

  // Weather scenario calculations
  const effectiveWindSpeed = useMemo(() => {
    if (selectedScenario === 'high_wind') return 28;
    if (selectedScenario === 'monsoon') return 36;
    return Math.round(marineConditions.windSpeedKnots || 14);
  }, [selectedScenario, marineConditions.windSpeedKnots]);

  const estimatedLandfallHrs = useMemo(() => {
    const baseHrs = zones[0]?.timeToLandfallHrs || 18.2;
    if (selectedScenario === 'high_wind') return Math.round((baseHrs * 0.52) * 10) / 10;
    if (selectedScenario === 'monsoon') return Math.round((baseHrs * 0.34) * 10) / 10;
    return baseHrs;
  }, [selectedScenario, zones]);

  // Command Readiness Score
  const readinessPercent = useMemo(() => {
    const protocolDone = Object.values(checklist).filter(Boolean).length;
    const boomDone = zones.filter(z => z.isBoomDeployed).length;
    const assetDone = assets.filter(a => a.status === 'Deployed').length;
    
    const score = (protocolDone * 10) + (boomDone * 10) + (assetDone * 5) + (isAdvisoryIssued ? 15 : 0);
    return Math.min(100, Math.round(score));
  }, [checklist, zones, assets, isAdvisoryIssued]);

  return (
    <div className="max-w-[1600px] mx-auto px-4 sm:px-6 lg:px-8 py-6 space-y-6 text-[var(--color-on-surface)]">
      
      {/* 1. Incident Command Status & Emergency Trigger Header */}
      <div className="bg-[var(--color-surface-container)] border border-[var(--color-outline-variant)]/60 rounded-lg p-5 shadow-2xs">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          
          <div className="space-y-1">
            <div className="flex items-center gap-2 text-xs font-mono text-[var(--color-on-surface-variant)]">
              <span className="px-2.5 py-0.5 rounded bg-[var(--color-surface-container-high)] text-[var(--color-primary)] font-bold border border-[var(--color-outline-variant)]">
                NOS-DCP TIER 2 INCIDENT COMMAND
              </span>
              <span>Docket: {incident.referenceNumber}</span>
              <span>•</span>
              <span>{incident.locationName}</span>
            </div>
            <h2 className="text-xl font-bold font-serif-display tracking-tight text-[var(--color-on-surface)] flex items-center gap-2">
              <ShieldAlert className="w-5 h-5 text-[var(--color-primary)] shrink-0" />
              National Oil Spill Disaster Contingency & Public Safety Cell
            </h2>
          </div>

          {/* Quick Response Command Buttons */}
          <div className="flex items-center gap-3">
            <button 
              onClick={handleIssueAdvisory}
              disabled={isAdvisoryIssued}
              className={`px-3.5 py-2 rounded text-xs font-semibold flex items-center gap-2 transition-all ${
                isAdvisoryIssued 
                  ? 'bg-emerald-700/20 text-emerald-400 border border-emerald-500/40 cursor-default'
                  : 'bg-[var(--color-primary)] text-white hover:bg-[var(--color-primary-hover)] shadow-2xs'
              }`}
            >
              <Megaphone className="w-3.5 h-3.5" />
              {isAdvisoryIssued ? 'Coastal Advisory Broadcast Active' : 'Broadcast Coastal Exclusion Advisory'}
            </button>
            <button 
              onClick={() => downloadIcsActionLogPDF(incident, marineConditions, zones, assets)}
              className="px-3.5 py-2 bg-[var(--color-primary)] hover:bg-[var(--color-primary-hover)] text-white font-semibold rounded text-xs flex items-center gap-1.5 transition-colors shadow-2xs"
            >
              <FileText className="w-3.5 h-3.5" />
              Export ICS Action Log (PDF)
            </button>
          </div>

        </div>

        {/* Advisory Confirmation Alert */}
        {isAdvisoryIssued && (
          <div className="mt-3 p-3 bg-emerald-500/10 border border-emerald-500/30 rounded text-xs text-emerald-300 flex items-center justify-between font-mono animate-in fade-in">
            <div className="flex items-center gap-2">
              <Check className="w-4 h-4 text-emerald-400 shrink-0" />
              <span>{advisoryMsg}</span>
            </div>
            <span className="text-[10px] opacity-70">Broadcast via MRCC VHF Ch 16 & SEOC Alert</span>
          </div>
        )}
      </div>

      {/* Main Grid: 2 Columns */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        
        {/* Left Column (7 cols): Shoreline Impact Forecast & Ecological Defense Zones */}
        <div className="lg:col-span-7 space-y-6">
          
          {/* Real-time Coastal Impact & Landfall Countdown */}
          <div className="bg-[var(--color-surface-container)] border border-[var(--color-outline-variant)]/60 rounded-lg p-5 space-y-4">
            <div className="flex items-center justify-between border-b border-[var(--color-outline-variant)]/50 pb-3">
              <div className="flex items-center gap-2">
                <Clock className="w-4 h-4 text-[var(--color-primary)]" />
                <h3 className="text-xs font-mono uppercase font-bold tracking-wider text-[var(--color-on-surface)]">
                  Real-time Shoreline Impact Forecast & ETA
                </h3>
              </div>

              {/* Weather Scenario Selector */}
              <div className="flex items-center gap-1 bg-[var(--color-surface-container-low)] p-1 rounded border border-[var(--color-outline-variant)]/40 text-[10px] font-mono">
                <button
                  onClick={() => setSelectedScenario('observed')}
                  className={`px-2 py-0.5 rounded transition-colors ${selectedScenario === 'observed' ? 'bg-[var(--color-primary)] text-white font-bold' : 'text-[var(--color-on-surface-variant)] hover:text-[var(--color-on-surface)]'}`}
                >
                  Live Observed
                </button>
                <button
                  onClick={() => setSelectedScenario('high_wind')}
                  className={`px-2 py-0.5 rounded transition-colors ${selectedScenario === 'high_wind' ? 'bg-[var(--color-primary)] text-white font-bold' : 'text-[var(--color-on-surface-variant)] hover:text-[var(--color-on-surface)]'}`}
                >
                  High Wind (28kts)
                </button>
                <button
                  onClick={() => setSelectedScenario('monsoon')}
                  className={`px-2 py-0.5 rounded transition-colors ${selectedScenario === 'monsoon' ? 'bg-[var(--color-primary)] text-white font-bold' : 'text-[var(--color-on-surface-variant)] hover:text-[var(--color-on-surface)]'}`}
                >
                  Monsoon Swell
                </button>
              </div>
            </div>

            {/* Shoreline Impact Countdown Grid */}
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              <div className="bg-[var(--color-surface-container-low)] p-3.5 rounded border border-[var(--color-outline-variant)]/40 text-center space-y-1">
                <span className="text-[10px] font-mono text-[var(--color-on-surface-variant)] uppercase block">Landfall Countdown</span>
                <span className="text-xl font-bold font-mono text-[var(--color-primary)]">~{estimatedLandfallHrs} Hours</span>
                <span className="text-[10px] text-[var(--color-on-surface-variant)] block">Est. Reach to Coastal Inlets</span>
              </div>

              <div className="bg-[var(--color-surface-container-low)] p-3.5 rounded border border-[var(--color-outline-variant)]/40 text-center space-y-1">
                <span className="text-[10px] font-mono text-[var(--color-on-surface-variant)] uppercase block">Primary Threat Target</span>
                <span className="text-xs font-bold font-mono text-[var(--color-on-surface)] block truncate mt-1">{zones[0]?.name || 'Raigad Estuary Creek'}</span>
                <span className="text-[10px] text-[var(--color-on-surface-variant)] block">{zones[0]?.distanceKm || 14.5} km Drift Distance</span>
              </div>

              <div className="bg-[var(--color-surface-container-low)] p-3.5 rounded border border-[var(--color-outline-variant)]/40 text-center space-y-1">
                <span className="text-[10px] font-mono text-[var(--color-on-surface-variant)] uppercase block">Drift Conditions</span>
                <span className="text-xs font-bold font-mono text-[var(--color-on-surface)] block mt-1">{effectiveWindSpeed} kts / {marineConditions.windDirectionCardinal || 'NW'}</span>
                <span className="text-[10px] text-[var(--color-on-surface-variant)] block">Sea State 3</span>
              </div>
            </div>
          </div>

          {/* Ecological Sensitivity Index (ESI) Protection Directives */}
          <div className="bg-[var(--color-surface-container)] border border-[var(--color-outline-variant)]/60 rounded-lg p-5 space-y-4">
            <div className="flex items-center justify-between border-b border-[var(--color-outline-variant)]/50 pb-3">
              <div className="flex items-center gap-2">
                <Leaf className="w-4 h-4 text-[var(--color-primary)]" />
                <h3 className="text-xs font-mono uppercase font-bold tracking-wider text-[var(--color-on-surface)]">
                  Coastal Ecological Protection Directives
                </h3>
              </div>
              <span className="text-[11px] font-mono text-[var(--color-on-surface-variant)]">
                Click button to toggle boom deployment
              </span>
            </div>

            {/* ESI Protection Cards */}
            <div className="space-y-3">
              {zones.map((zone) => (
                <div 
                  key={zone.id}
                  className="bg-[var(--color-surface-container-low)] p-4 rounded border border-[var(--color-outline-variant)]/50 space-y-3"
                >
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-[var(--color-outline-variant)]/30 pb-2">
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="px-2 py-0.5 rounded text-[10px] font-mono font-bold bg-[var(--color-surface-container-high)] text-[var(--color-primary)] border border-[var(--color-outline-variant)]">
                          {zone.esiScore}
                        </span>
                        <h4 className="text-sm font-bold text-[var(--color-on-surface)]">{zone.name}</h4>
                      </div>
                      <p className="text-xs text-[var(--color-on-surface-variant)] mt-1">{zone.description}</p>
                    </div>

                    {/* Interactive Boom Deployment Toggle */}
                    <button
                      onClick={() => toggleZoneBoom(zone.id)}
                      className={`px-3 py-1.5 rounded text-xs font-mono font-semibold transition-all shrink-0 border ${
                        zone.isBoomDeployed 
                          ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/40 hover:bg-emerald-500/20' 
                          : 'bg-[var(--color-surface-container-high)] text-[var(--color-on-surface-variant)] border-[var(--color-outline-variant)] hover:text-[var(--color-on-surface)]'
                      }`}
                    >
                      {zone.isBoomDeployed ? '✓ Boom Deployed (3,000m)' : '+ Deploy Boom Barrier'}
                    </button>
                  </div>

                  <div className="flex flex-wrap items-center justify-between text-[11px] font-mono text-[var(--color-on-surface-variant)] pt-1">
                    <span>Category: <strong className="text-[var(--color-on-surface)]">{zone.category}</strong></span>
                    <span>Required Boom: <strong className="text-[var(--color-primary)]">{zone.requiredBoomMeters}m</strong></span>
                    <span>Distance: <strong className="text-[var(--color-on-surface)]">{zone.distanceKm} km</strong></span>
                  </div>
                </div>
              ))}
            </div>
          </div>

        </div>

        {/* Right Column (5 cols): Operational Asset Dispatch & NOS-DCP Action Protocol */}
        <div className="lg:col-span-5 space-y-6">
          
          {/* On-Scene Asset Deployment Manager */}
          <div className="bg-[var(--color-surface-container)] border border-[var(--color-outline-variant)]/60 rounded-lg p-5 space-y-4">
            <div className="flex items-center justify-between border-b border-[var(--color-outline-variant)]/50 pb-3">
              <div className="flex items-center gap-2">
                <Truck className="w-4 h-4 text-[var(--color-primary)]" />
                <h3 className="text-xs font-mono uppercase font-bold tracking-wider text-[var(--color-on-surface)]">
                  On-Scene Response Asset Dispatch
                </h3>
              </div>
              <span className="text-[10px] font-mono text-[var(--color-on-surface-variant)]">
                Click status to update deployment
              </span>
            </div>

            <div className="space-y-2.5">
              {assets.map((asset) => (
                <div 
                  key={asset.id}
                  className="p-3 rounded bg-[var(--color-surface-container-low)] border border-[var(--color-outline-variant)]/40 flex items-center justify-between text-xs"
                >
                  <div>
                    <div className="font-bold text-[var(--color-on-surface)]">{asset.name}</div>
                    <div className="text-[10px] font-mono text-[var(--color-on-surface-variant)]">{asset.type} • {asset.quantity}</div>
                  </div>

                  {/* Interactive Status Switcher */}
                  <button
                    onClick={() => toggleAssetStatus(asset.id)}
                    className={`px-2.5 py-1 rounded text-[11px] font-mono font-semibold transition-colors border ${
                      asset.status === 'Deployed'
                        ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/30'
                        : asset.status === 'En Route'
                        ? 'bg-sky-500/10 text-sky-400 border-sky-500/30'
                        : 'bg-[var(--color-surface-container-high)] text-[var(--color-on-surface-variant)] border-[var(--color-outline-variant)]'
                    }`}
                  >
                    {asset.status}
                  </button>
                </div>
              ))}
            </div>
          </div>

          {/* NOS-DCP Action Protocol Checklist */}
          <div className="bg-[var(--color-surface-container)] border border-[var(--color-outline-variant)]/60 rounded-lg p-5 space-y-4">
            <div className="flex items-center justify-between border-b border-[var(--color-outline-variant)]/50 pb-3">
              <div className="flex items-center gap-2">
                <CheckCircle2 className="w-4 h-4 text-[var(--color-primary)]" />
                <h3 className="text-xs font-mono uppercase font-bold tracking-wider text-[var(--color-on-surface)]">
                  NOS-DCP Incident Command Protocols
                </h3>
              </div>
              <span className="text-xs font-mono text-[var(--color-primary)] font-bold">
                {readinessPercent}% Ready
              </span>
            </div>

            <div className="space-y-2">
              {[
                { id: 'p-1', title: 'Phase 1: Offshore Boom Containment', desc: 'Deploy 1,500m sea boom at slick apex.' },
                { id: 'p-2', title: 'Phase 2: Aerial Dispersant Sortie', desc: 'Execute Dornier OSD-II spray run along outer perimeter.' },
                { id: 'p-3', title: 'Phase 3: Inter-Agency SEOC Broadcast', desc: 'Notify State Emergency Ops & Port State Control.' },
                { id: 'p-4', title: 'Phase 4: Estuarine Inlet Deflection', desc: 'Position shoreline deflection booms at Raigad creek entrance.' },
                { id: 'p-5', title: 'Phase 5: Oleophilic Skimmer Recovery', desc: 'Engage mechanical skimmers into oil storage barges.' },
              ].map((item) => {
                const isChecked = !!checklist[item.id];
                return (
                  <div 
                    key={item.id}
                    onClick={() => toggleChecklist(item.id)}
                    className={`p-3 rounded border transition-all cursor-pointer flex items-start gap-3 ${
                      isChecked 
                        ? 'bg-[var(--color-surface-container-low)] border-[var(--color-outline-variant)]/40 text-[var(--color-on-surface-variant)]' 
                        : 'bg-[var(--color-surface-container-high)] border-[var(--color-primary)]/40 text-[var(--color-on-surface)]'
                    }`}
                  >
                    {isChecked ? (
                      <CheckCircle2 className="w-4 h-4 text-[var(--color-primary)] shrink-0 mt-0.5" />
                    ) : (
                      <Circle className="w-4 h-4 text-[var(--color-outline)] shrink-0 mt-0.5" />
                    )}
                    <div>
                      <div className={`text-xs font-bold font-mono ${isChecked ? 'line-through opacity-70' : 'text-[var(--color-on-surface)]'}`}>
                        {item.title}
                      </div>
                      <p className="text-[11px] opacity-80 mt-0.5">{item.desc}</p>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          {/* Emergency Hotline Contacts */}
          <div className="bg-[var(--color-surface-container)] border border-[var(--color-outline-variant)]/60 rounded-lg p-4 flex items-center justify-between text-xs font-mono">
            <div className="flex items-center gap-2">
              <PhoneCall className="w-4 h-4 text-[var(--color-primary)]" />
              <span>ICG Maritime Emergency Cell (MRCC):</span>
            </div>
            <a href="tel:1554" className="font-bold text-[var(--color-primary)] hover:underline">
              1554 (Toll Free)
            </a>
          </div>

        </div>

      </div>

    </div>
  );
};
