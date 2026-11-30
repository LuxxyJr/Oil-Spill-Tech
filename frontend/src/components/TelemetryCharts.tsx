import React, { useState } from 'react';
import { SlickIncident, LiveMarineConditions } from '../types';
import { Activity, TrendingUp, Compass, Wind, Waves, ShieldAlert, BarChart3 } from 'lucide-react';

interface TelemetryChartsProps {
  incident: SlickIncident;
  marineConditions: LiveMarineConditions;
}

export const TelemetryCharts: React.FC<TelemetryChartsProps> = ({ incident, marineConditions }) => {
  const [activeTab, setActiveTab] = useState<'sar' | 'propagation' | 'metocean'>('sar');

  // Slick area & mass growth over time (Forecast 0h to +48h)
  const propagationData = [
    { hour: '0h (Now)', areaSqKm: Math.round(incident.plumeLengthKm * 1.8 * 10) / 10, massMT: incident.estimatedSpillMT, risk: 'Moderate' },
    { hour: '+6h', areaSqKm: Math.round(incident.plumeLengthKm * 2.4 * 10) / 10, massMT: Math.round(incident.estimatedSpillMT * 1.25 * 10) / 10, risk: 'High' },
    { hour: '+12h', areaSqKm: Math.round(incident.plumeLengthKm * 3.2 * 10) / 10, massMT: Math.round(incident.estimatedSpillMT * 1.55 * 10) / 10, risk: 'High' },
    { hour: '+24h', areaSqKm: Math.round(incident.plumeLengthKm * 4.6 * 10) / 10, massMT: Math.round(incident.estimatedSpillMT * 1.95 * 10) / 10, risk: 'Critical' },
    { hour: '+48h', areaSqKm: Math.round(incident.plumeLengthKm * 6.8 * 10) / 10, massMT: Math.round(incident.estimatedSpillMT * 2.40 * 10) / 10, risk: 'Critical Coast' }
  ];

  return (
    <div className="w-full rounded-lg border border-[var(--color-outline-variant)]/70 bg-[var(--color-surface)] p-4 sm:p-5 shadow-xs transition-colors mt-6">
      
      {/* Header with Navigation Tabs */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--color-outline-variant)]/40 pb-3 mb-4">
        <div className="flex items-center gap-2">
          <Activity className="w-4 h-4 text-[var(--color-primary)]" />
          <h3 className="font-serif-display text-lg font-bold text-[var(--color-on-surface)]">
            SAR Telemetry & Dispersion Analytics
          </h3>
        </div>

        {/* Tab Controls */}
        <div className="flex items-center gap-1 bg-[var(--color-surface-container)] p-1 rounded-md border border-[var(--color-outline-variant)]/60 text-xs font-mono">
          <button
            onClick={() => setActiveTab('sar')}
            className={`px-3 py-1 rounded transition-colors ${
              activeTab === 'sar'
                ? 'bg-[var(--color-primary)] text-white font-semibold shadow-xs'
                : 'text-[var(--color-on-surface-variant)] hover:text-[var(--color-on-surface)]'
            }`}
          >
            SAR Backscatter (dB)
          </button>
          <button
            onClick={() => setActiveTab('propagation')}
            className={`px-3 py-1 rounded transition-colors ${
              activeTab === 'propagation'
                ? 'bg-[var(--color-primary)] text-white font-semibold shadow-xs'
                : 'text-[var(--color-on-surface-variant)] hover:text-[var(--color-on-surface)]'
            }`}
          >
            Slick Propagation (+48h)
          </button>
          <button
            onClick={() => setActiveTab('metocean')}
            className={`px-3 py-1 rounded transition-colors ${
              activeTab === 'metocean'
                ? 'bg-[var(--color-primary)] text-white font-semibold shadow-xs'
                : 'text-[var(--color-on-surface-variant)] hover:text-[var(--color-on-surface)]'
            }`}
          >
            MetOcean Gauges
          </button>
        </div>
      </div>

      {/* TAB 1: SAR BACKSCATTER dB PROFILE */}
      {activeTab === 'sar' && (
        <div className="flex flex-col gap-4">
          <div className="flex items-center justify-between text-xs font-mono text-[var(--color-on-surface-variant)]">
            <span>Sensor: Sentinel-1 C-SAR (VV Polarisation)</span>
            <span className="text-[var(--color-primary)] font-bold">
              Max Wave Damping: -12.4 dB Depression
            </span>
          </div>

          {/* SVG Backscatter Curve */}
          <div className="w-full h-44 bg-[var(--color-surface-container)]/50 rounded border border-[var(--color-outline-variant)]/50 p-3 relative flex items-center justify-center">
            <svg viewBox="0 0 500 140" className="w-full h-full">
              {/* Background Grid Lines */}
              <line x1="0" y1="20" x2="500" y2="20" stroke="var(--color-outline-variant)" strokeOpacity="0.4" strokeDasharray="4 4" />
              <line x1="0" y1="60" x2="500" y2="60" stroke="var(--color-outline-variant)" strokeOpacity="0.4" strokeDasharray="4 4" />
              <line x1="0" y1="100" x2="500" y2="100" stroke="var(--color-outline-variant)" strokeOpacity="0.4" strokeDasharray="4 4" />

              {/* dB Axis Labels */}
              <text x="5" y="24" className="font-mono text-[9px]" fill="var(--color-on-surface-variant)">-10 dB (Clean Sea)</text>
              <text x="5" y="64" className="font-mono text-[9px]" fill="var(--color-on-surface-variant)">-18 dB (Emulsion)</text>
              <text x="5" y="104" className="font-mono text-[9px]" fill="var(--color-primary)">-25 dB (Slick Core)</text>

              {/* Backscatter Filled Gradient Area */}
              <defs>
                <linearGradient id="sarDipGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="var(--color-primary)" stopOpacity="0.4" />
                  <stop offset="100%" stopColor="var(--color-primary)" stopOpacity="0.05" />
                </linearGradient>
              </defs>

              {/* Smooth Curve Path */}
              <path
                d={`M 0 ${20 + (-11.8 + 10) * -6} 
                    C 100 ${20 + (-12 + 10) * -6}, 150 ${20 + (-17.5 + 10) * -6}, 200 ${20 + (-22.8 + 10) * -6} 
                    S 250 ${20 + (-24.2 + 10) * -6}, 300 ${20 + (-23.1 + 10) * -6} 
                    S 400 ${20 + (-13.2 + 10) * -6}, 500 ${20 + (-11.9 + 10) * -6}`}
                fill="none"
                stroke="var(--color-primary)"
                strokeWidth="2.5"
              />

              {/* Filled Area Under Curve */}
              <path
                d={`M 0 ${20 + (-11.8 + 10) * -6} 
                    C 100 ${20 + (-12 + 10) * -6}, 150 ${20 + (-17.5 + 10) * -6}, 200 ${20 + (-22.8 + 10) * -6} 
                    S 250 ${20 + (-24.2 + 10) * -6}, 300 ${20 + (-23.1 + 10) * -6} 
                    S 400 ${20 + (-13.2 + 10) * -6}, 500 ${20 + (-11.9 + 10) * -6} 
                    L 500 130 L 0 130 Z`}
                fill="url(#sarDipGrad)"
              />

              {/* Core Slick Dip Highlight Circle */}
              <circle cx="250" cy="105" r="5" fill="var(--color-primary)" />
              <circle cx="250" cy="105" r="10" fill="none" stroke="var(--color-primary)" strokeWidth="1.5" strokeDasharray="2 2" />
              <text x="265" y="108" className="font-mono text-[10px] font-bold" fill="var(--color-primary)">
                Oil Damping Core (-24.2 dB)
              </text>
            </svg>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
            <div className="p-2.5 rounded bg-[var(--color-surface-container)]/60 border border-[var(--color-outline-variant)]/40">
              <span className="block text-[10px] font-mono uppercase text-[var(--color-outline)]">Clean Sea Mean</span>
              <span className="font-mono text-sm font-semibold text-[var(--color-on-surface)]">-11.9 dB</span>
            </div>
            <div className="p-2.5 rounded bg-[var(--color-surface-container)]/60 border border-[var(--color-outline-variant)]/40">
              <span className="block text-[10px] font-mono uppercase text-[var(--color-outline)]">Oil Damping Ratio</span>
              <span className="font-mono text-sm font-bold text-[var(--color-primary)]">2.03x Backscatter Dip</span>
            </div>
            <div className="p-2.5 rounded bg-[var(--color-surface-container)]/60 border border-[var(--color-outline-variant)]/40">
              <span className="block text-[10px] font-mono uppercase text-[var(--color-outline)]">Entropy Index</span>
              <span className="font-mono text-sm font-semibold text-[var(--color-on-surface)]">0.842 (Anisotropic)</span>
            </div>
          </div>
        </div>
      )}

      {/* TAB 2: SLICK PROPAGATION CURVE (+48h) */}
      {activeTab === 'propagation' && (
        <div className="flex flex-col gap-4">
          <div className="flex items-center justify-between text-xs font-mono text-[var(--color-on-surface-variant)]">
            <span>Hydrodynamic Advection-Diffusion Model</span>
            <span className="text-amber-700 dark:text-amber-400 font-bold">
              Coastal Impact Threshold: ~36 Hours
            </span>
          </div>

          {/* Bar Chart & Table */}
          <div className="grid grid-cols-1 md:grid-cols-5 gap-3">
            {propagationData.map((item, idx) => (
              <div
                key={idx}
                className="p-3 rounded bg-[var(--color-surface-container)]/70 border border-[var(--color-outline-variant)]/50 flex flex-col justify-between gap-2"
              >
                <div className="flex items-center justify-between text-xs font-mono">
                  <span className="font-bold text-[var(--color-on-surface)]">{item.hour}</span>
                  <span className={`text-[10px] px-1.5 py-0.5 rounded font-semibold ${
                    item.risk.includes('Critical')
                      ? 'bg-rose-100 dark:bg-rose-950 text-rose-700 dark:text-rose-300'
                      : item.risk === 'High'
                      ? 'bg-amber-100 dark:bg-amber-950 text-amber-800 dark:text-amber-300'
                      : 'bg-emerald-100 dark:bg-emerald-950 text-emerald-800 dark:text-emerald-300'
                  }`}>
                    {item.risk}
                  </span>
                </div>

                <div className="space-y-1 my-1">
                  <div className="text-xs font-mono text-[var(--color-primary)] font-bold">
                    {item.massMT} MT Mass
                  </div>
                  <div className="text-[11px] font-mono text-[var(--color-on-surface-variant)]">
                    {item.areaSqKm} km² Area
                  </div>
                </div>

                {/* Progress Bar Visualizer */}
                <div className="w-full bg-[var(--color-outline-variant)]/40 h-2 rounded-full overflow-hidden">
                  <div
                    className="bg-[var(--color-primary)] h-full rounded-full transition-all"
                    style={{ width: `${(item.massMT / (incident.estimatedSpillMT * 2.4)) * 100}%` }}
                  />
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* TAB 3: METOCEAN WIND & CURRENT GAUGES */}
      {activeTab === 'metocean' && (
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          
          {/* Gauge 1: Surface Wind Vector */}
          <div className="p-4 rounded bg-[var(--color-surface-container)]/60 border border-[var(--color-outline-variant)]/50 flex items-center gap-4">
            <div className="relative w-20 h-20 rounded-full border-2 border-[var(--color-outline-variant)] flex items-center justify-center bg-[var(--color-surface)] shadow-inner">
              <Compass className="w-16 h-16 text-[var(--color-outline-variant)] absolute opacity-30" />
              <div 
                className="w-1.5 h-10 bg-[var(--color-primary)] rounded-full transition-transform duration-500"
                style={{ transform: `rotate(${marineConditions.windDirectionDeg || 310}deg)` }}
              >
                <div className="w-3 h-3 bg-[var(--color-primary)] rounded-full -mt-1 -ml-0.75" />
              </div>
            </div>

            <div className="flex flex-col gap-1">
              <div className="flex items-center gap-1.5 text-xs font-mono uppercase text-[var(--color-outline)] font-semibold">
                <Wind className="w-3.5 h-3.5 text-[var(--color-primary)]" />
                <span>Surface Wind Vector</span>
              </div>
              <div className="font-serif-display text-xl font-bold text-[var(--color-on-surface)]">
                {marineConditions.windSpeedKnots || 14.2} knots @ {marineConditions.windDirectionDeg || 310}°
              </div>
              <span className="text-xs text-[var(--color-on-surface-variant)]">
                {marineConditions.seaState}
              </span>
            </div>
          </div>

          {/* Gauge 2: Ocean Current Vector */}
          <div className="p-4 rounded bg-[var(--color-surface-container)]/60 border border-[var(--color-outline-variant)]/50 flex items-center gap-4">
            <div className="relative w-20 h-20 rounded-full border-2 border-[var(--color-outline-variant)] flex items-center justify-center bg-[var(--color-surface)] shadow-inner">
              <Compass className="w-16 h-16 text-[var(--color-outline-variant)] absolute opacity-30" />
              <div 
                className="w-1.5 h-10 bg-[var(--color-secondary)] rounded-full transition-transform duration-500"
                style={{ transform: `rotate(${marineConditions.currentDirectionDeg || 188}deg)` }}
              >
                <div className="w-3 h-3 bg-[var(--color-secondary)] rounded-full -mt-1 -ml-0.75" />
              </div>
            </div>

            <div className="flex flex-col gap-1">
              <div className="flex items-center gap-1.5 text-xs font-mono uppercase text-[var(--color-outline)] font-semibold">
                <Waves className="w-3.5 h-3.5 text-[var(--color-secondary)]" />
                <span>Surface Current Vector</span>
              </div>
              <div className="font-serif-display text-xl font-bold text-[var(--color-on-surface)]">
                {marineConditions.currentSpeedKnots || 1.2} knots @ {marineConditions.currentDirectionDeg || 188}° S
              </div>
              <span className="text-xs text-[var(--color-on-surface-variant)]">
                Wave {marineConditions.waveHeightMeters}m @ {marineConditions.wavePeriodSeconds}s
              </span>
            </div>
          </div>

        </div>
      )}

    </div>
  );
};
