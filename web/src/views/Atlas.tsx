import {
  useEffect,
  useMemo,
  useRef,
  useState,
  type KeyboardEvent,
  type MouseEvent,
} from 'react';
import { EvidenceBadge } from '../components/EvidenceBadge';
import { FilterRail } from '../components/FilterRail';
import { formatAbilityLabel } from '../data/abilities';
import {
  aggregateCube,
  extractBundleFacets,
  filterFingerprints,
  formatDenominatorLabel,
  hasUnreflectedDenominatorFilters,
  type AggregatedCell,
  type BundleFacetOptions,
} from '../data/aggregate';
import { loadMapBundle, loadTeamMapBundle } from '../data/loaders';
import type { Fingerprint, Manifest, MapBundle, TeamMapBundle } from '../data/types';
import { buildGradientCss } from '../heatmap/colormaps';
import {
  computeDrawRect,
  findCellAtCanvasPoint,
  findNeighborCell,
  type DrawRect,
} from '../heatmap/coords';
import { renderHeatmapCanvas } from '../heatmap/renderer';
import { formatTeamLabel, type FilterState } from '../state/filters';

export interface AtlasProps {
  readonly manifest: Manifest;
  readonly filters: FilterState;
  readonly onChangeFilters: (updater: (prev: FilterState) => FilterState) => void;
  readonly onResetFilters: () => void;
  readonly embedded?: boolean;
}

const EMPTY_FACETS: BundleFacetOptions = {
  abilities: [],
  abilityGroupCounts: {
    sentinel: 0,
    recon: 0,
    smokes: 0,
    stalls: 0,
    flashes: 0,
    other: 0,
  },
  players: [],
  agents: [],
  patches: [],
  events: [],
  years: [],
  opponents: [],
};

function capitalize(value: string): string {
  return value.length > 0 ? value[0]!.toUpperCase() + value.slice(1) : value;
}

function fingerprintKey(fp: Fingerprint): string {
  return `${fp.side}|${fp.player}|${fp.ability}|${fp.cx}|${fp.cy}`;
}

export function Atlas({
  manifest,
  filters,
  onChangeFilters,
  onResetFilters,
  embedded = false,
}: AtlasProps) {
  const [mapBundle, setMapBundle] = useState<MapBundle | null>(null);
  const [teamBundle, setTeamBundle] = useState<TeamMapBundle | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [loading, setLoading] = useState<boolean>(true);

  const [selectedFpKey, setSelectedFpKey] = useState<string | null>(null);
  const [hoveredCell, setHoveredCell] = useState<AggregatedCell | null>(null);
  const [pinnedCellKey, setPinnedCellKey] = useState<string | null>(null);
  const [focusedCellKey, setFocusedCellKey] = useState<string | null>(null);
  const [tooltipPos, setTooltipPos] = useState<{ readonly x: number; readonly y: number } | null>(
    null,
  );
  const [canvasSize, setCanvasSize] = useState<{ readonly width: number; readonly height: number }>({
    width: 640,
    height: 640,
  });

  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const wrapRef = useRef<HTMLDivElement | null>(null);
  const drawRectRef = useRef<DrawRect>(computeDrawRect(640, 640, 20));

  useEffect(() => {
    setSelectedFpKey(null);
    setHoveredCell(null);
    setPinnedCellKey(null);
    setFocusedCellKey(null);
    setMapBundle(null);
    setTeamBundle(null);
    if (!filters.teamId || !filters.map) {
      setLoading(false);
      setLoadError(null);
      return;
    }
    let cancelled = false;
    setLoading(true);
    setLoadError(null);

    Promise.all([loadMapBundle(filters.map), loadTeamMapBundle(filters.teamId, filters.map)])
      .then(([mb, tb]) => {
        if (cancelled) return;
        setMapBundle(mb);
        setTeamBundle(tb);
        setLoading(false);
      })
      .catch((err: unknown) => {
        if (cancelled) return;
        const msg = err instanceof Error ? err.message : String(err);
        setLoadError(msg);
        setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [filters.teamId, filters.map]);

  useEffect(() => {
    const el = wrapRef.current;
    if (el === null) return;
    const observer = new ResizeObserver((entries) => {
      const entry = entries[0];
      if (entry === undefined) return;
      const w = Math.max(280, Math.floor(entry.contentRect.width));
      const h = Math.max(280, Math.floor(entry.contentRect.height));
      setCanvasSize((prev) => (prev.width === w && prev.height === h ? prev : { width: w, height: h }));
    });
    observer.observe(el);
    return () => {
      observer.disconnect();
    };
  }, []);

  const facets = useMemo(
    () => (teamBundle !== null ? extractBundleFacets(teamBundle) : EMPTY_FACETS),
    [teamBundle],
  );

  const aggregation = useMemo(
    () => (teamBundle !== null ? aggregateCube(teamBundle, filters) : null),
    [teamBundle, filters],
  );

  const fingerprints = useMemo(
    () => (teamBundle !== null ? filterFingerprints(teamBundle, filters) : []),
    [teamBundle, filters],
  );

  const denomLabel = useMemo(
    () =>
      aggregation !== null
        ? formatDenominatorLabel(
            { basis: aggregation.denomBasis, notes: aggregation.denomNotes },
            capitalize(filters.map),
            hasUnreflectedDenominatorFilters(filters),
          )
        : 'rounds',
    [aggregation, filters],
  );

  const noSelection = !filters.teamId || !filters.map;

  const selectedFingerprint = useMemo(() => {
    if (selectedFpKey === null) return null;
    const found = fingerprints.find((item) => fingerprintKey(item.fingerprint) === selectedFpKey);
    return found ? found.fingerprint : null;
  }, [fingerprints, selectedFpKey]);

  const activeCell = useMemo(() => {
    if (aggregation === null) return null;
    if (pinnedCellKey !== null) {
      const pinned = aggregation.cells.find((c) => c.key === pinnedCellKey);
      if (pinned !== undefined) return pinned;
    }
    if (hoveredCell !== null) return hoveredCell;
    if (focusedCellKey !== null) {
      return aggregation.cells.find((c) => c.key === focusedCellKey) ?? null;
    }
    return null;
  }, [aggregation, pinnedCellKey, hoveredCell, focusedCellKey]);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (canvas === null || mapBundle === null || teamBundle === null || aggregation === null) {
      return;
    }
    const dpr = window.devicePixelRatio || 1;
    drawRectRef.current = renderHeatmapCanvas({
      canvas,
      width: canvasSize.width,
      height: canvasSize.height,
      dpr,
      density: mapBundle.density,
      callouts: mapBundle.callouts.callouts,
      bounds: teamBundle.bounds,
      widthBins: teamBundle.width_bins,
      layer: filters.layer,
      cells: aggregation.cells,
      maxWeight: aggregation.maxWeight,
      selectedFingerprint,
      focusedCellKey,
      hoveredCellKey: hoveredCell?.key ?? pinnedCellKey,
    });
  }, [
    mapBundle,
    teamBundle,
    aggregation,
    canvasSize,
    filters.layer,
    selectedFingerprint,
    focusedCellKey,
    hoveredCell,
    pinnedCellKey,
  ]);

  const currentTeam = manifest.teams.find((t) => t.team_id === filters.teamId);
  const teamHeading = currentTeam ? formatTeamLabel(currentTeam) : filters.teamId;
  const weightLabel = filters.layer === 'landing' ? 'confidence-weighted' : 'exact cast count';
  const colormapName = filters.layer === 'cast' ? 'viridis' : 'cividis';

  const handleCanvasPointerMove = (event: MouseEvent<HTMLCanvasElement>): void => {
    if (teamBundle === null || aggregation === null) return;
    const rect = event.currentTarget.getBoundingClientRect();
    const px = event.clientX - rect.left;
    const py = event.clientY - rect.top;
    const hit = findCellAtCanvasPoint(
      px,
      py,
      aggregation.cells,
      teamBundle.bounds,
      teamBundle.width_bins,
      drawRectRef.current,
    );
    setHoveredCell(hit);
    if (hit !== null) {
      setTooltipPos({ x: px, y: py });
    }
  };

  const handleCanvasClick = (): void => {
    if (hoveredCell !== null) {
      setPinnedCellKey((prev) => (prev === hoveredCell.key ? null : hoveredCell.key));
      setFocusedCellKey(hoveredCell.key);
    } else {
      setPinnedCellKey(null);
    }
  };

  const handleCanvasKeyDown = (event: KeyboardEvent<HTMLCanvasElement>): void => {
    if (aggregation === null || aggregation.cells.length === 0) return;

    if (event.key === 'Escape') {
      setPinnedCellKey(null);
      setSelectedFpKey(null);
      return;
    }

    if (event.key === 'Enter') {
      event.preventDefault();
      if (focusedCellKey !== null) {
        setPinnedCellKey((prev) => (prev === focusedCellKey ? null : focusedCellKey));
      } else {
        const first = aggregation.cells[0];
        if (first !== undefined) {
          setFocusedCellKey(first.key);
          setPinnedCellKey(first.key);
        }
      }
      return;
    }

    let dx = 0;
    let dy = 0;
    if (event.key === 'ArrowRight') dx = 1;
    else if (event.key === 'ArrowLeft') dx = -1;
    else if (event.key === 'ArrowUp') dy = 1;
    else if (event.key === 'ArrowDown') dy = -1;
    else return;

    event.preventDefault();
    const current =
      aggregation.cells.find((c) => c.key === focusedCellKey) ?? aggregation.cells[0];
    if (current === undefined) return;
    const next = findNeighborCell(current, aggregation.cells, dx, dy);
    setFocusedCellKey(next.key);
  };

  const liveAnnouncement =
    activeCell !== null && aggregation !== null
      ? `Cell at (${Math.round(activeCell.cx)}, ${Math.round(activeCell.cy)}) cm: n=${activeCell.n}, weight=${activeCell.weightSum.toFixed(2)}, ${activeCell.n} casts across ${aggregation.denomRounds} ${denomLabel}.`
      : '';

  return (
    <div className={embedded ? 'atlas-layout atlas-layout-embedded' : 'atlas-layout'}>
      <FilterRail
        manifest={manifest}
        filters={filters}
        facets={facets}
        onChange={onChangeFilters}
        onReset={onResetFilters}
      />

      <main className="atlas-main">
        <div className="atlas-header">
          <div>
            {embedded ? (
              <h2 className="atlas-title">
                {teamHeading}: {capitalize(filters.map)} Utility Atlas
              </h2>
            ) : (
              <h1 className="atlas-title">
                {teamHeading}: {capitalize(filters.map)} Utility Atlas
              </h1>
            )}
            <p className="atlas-subtitle">
              Layer: {filters.layer === 'landing' ? 'Estimated landing spots' : 'Exact cast positions'} (
              {weightLabel}) | Side: {capitalize(filters.side)} | Window: {filters.tMin}s to{' '}
              {filters.tMax}s
            </p>
          </div>
          {aggregation !== null ? (
            <EvidenceBadge
              label={
                aggregation.chipAbility !== null
                  ? formatAbilityLabel(aggregation.chipAbility.ability)
                  : undefined
              }
              nRounds={aggregation.chipAbility?.nRounds ?? 0}
              denomRounds={aggregation.denomRounds}
              denomLabel={denomLabel}
              nMatches={aggregation.chipAbility?.nMatches ?? 0}
              minSample={filters.minSample}
              patches={aggregation.patches}
              lowSampleOverride={aggregation.isLowSample}
            />
          ) : null}
        </div>

        {loadError !== null ? (
          <div className="error-panel" role="alert">
            <h2>Unable to load map data</h2>
            <p>{loadError}</p>
          </div>
        ) : (
          <div className="canvas-stage">
            <div className="canvas-wrap" ref={wrapRef}>
              <canvas
                ref={canvasRef}
                className="heatmap-canvas"
                style={{ width: `${canvasSize.width}px`, height: `${canvasSize.height}px` }}
                tabIndex={0}
                aria-label={`${teamHeading} ${filters.map} utility heatmap. Use arrow keys to move across active bins and Enter to pin stats.`}
                onMouseMove={handleCanvasPointerMove}
                onMouseLeave={() => setHoveredCell(null)}
                onClick={handleCanvasClick}
                onKeyDown={handleCanvasKeyDown}
              />

              {loading ? <div className="canvas-overlay">Loading aggregates...</div> : null}

              {noSelection ? (
                <div className="canvas-overlay">Select a team and a map to load aggregates.</div>
              ) : null}

              {!loading && aggregation !== null && aggregation.cells.length === 0 ? (
                <div className="canvas-overlay">
                  No cells match active filters.
                  {aggregation.excludedLowSampleAbilityCount > 0 ? (
                    <button
                      type="button"
                      className="btn-small"
                      onClick={() =>
                        onChangeFilters((prev) => ({ ...prev, includeLowSample: true }))
                      }
                    >
                      Include {aggregation.excludedLowSampleAbilityCount} low-sample abilities
                    </button>
                  ) : null}
                </div>
              ) : null}

              {activeCell !== null && aggregation !== null ? (
                <div
                  className="cell-tooltip"
                  style={
                    tooltipPos !== null && pinnedCellKey === null
                      ? {
                          left: `${Math.min(canvasSize.width - 230, Math.max(12, tooltipPos.x + 14))}px`,
                          top: `${Math.min(canvasSize.height - 130, Math.max(12, tooltipPos.y + 14))}px`,
                        }
                      : { right: '14px', top: '14px' }
                  }
                >
                  <div className="tooltip-title">
                    Bin ({Math.round(activeCell.cx)}, {Math.round(activeCell.cy)}) cm
                    {pinnedCellKey === activeCell.key ? ' [Pinned]' : ''}
                  </div>
                  <div className="tooltip-row">
                    <span>Casts (n)</span>
                    <strong>{activeCell.n}</strong>
                  </div>
                  <div className="tooltip-row">
                    <span>Weight ({filters.layer === 'landing' ? 'conf. sum' : 'count'})</span>
                    <strong>{activeCell.weightSum.toFixed(2)}</strong>
                  </div>
                  <div className="tooltip-row">
                    <span>Casts across {denomLabel}</span>
                    <strong>
                      {activeCell.n} casts / {aggregation.denomRounds} rounds
                    </strong>
                  </div>
                  {filters.layer === 'landing' ? (
                    <div className="tooltip-row">
                      <span>Mean confidence</span>
                      <strong>
                        {Math.round(activeCell.meanConfidence * 100)}%
                        {activeCell.meanConfidence < 0.5 ? ' (dashed ring)' : ''}
                      </strong>
                    </div>
                  ) : null}
                </div>
              ) : null}
            </div>

            <div className="canvas-legend">
              <div className="legend-bar-group">
                <span className="legend-label">Low</span>
                <span
                  className="legend-bar"
                  style={{ background: buildGradientCss(colormapName) }}
                  aria-hidden="true"
                />
                <span className="legend-label">
                  High ({aggregation !== null ? aggregation.maxWeight.toFixed(1) : '0'})
                </span>
              </div>
              <div className="legend-notes">
                <span>
                  Scale: {colormapName} ({weightLabel})
                </span>
                {filters.layer === 'landing' ? (
                  <span className="legend-ring-note">
                    <span className="dashed-ring-swatch" aria-hidden="true" />
                    Dashed ring: mean confidence &lt; 0.50
                  </span>
                ) : null}
                <span>Keyboard: Arrows move bin, Enter pins, Esc clears</span>
              </div>
            </div>

            <div className="sr-only" aria-live="polite">
              {liveAnnouncement}
            </div>
          </div>
        )}
      </main>

      <aside className="atlas-sidebar" aria-label="Setup fingerprints and sample diagnostics">
        <section className="sidebar-section">
          <div className="sidebar-header">
            <h2 className="sidebar-title">Setup Fingerprints ({fingerprints.length})</h2>
            {selectedFpKey !== null ? (
              <button
                type="button"
                className="btn-link"
                onClick={() => setSelectedFpKey(null)}
              >
                Clear marker
              </button>
            ) : null}
          </div>
          <p className="sidebar-hint">
            Recurring early-round clusters. Click a card to center a target ring on the map.
          </p>

          {fingerprints.length === 0 ? (
            <p className="empty-state">No clustered setups match the current filters.</p>
          ) : (
            <ul className="fp-list">
              {fingerprints.map((item) => {
                const fp = item.fingerprint;
                const key = fingerprintKey(fp);
                const isSelected = key === selectedFpKey;
                return (
                  <li key={key}>
                    <button
                      type="button"
                      className={isSelected ? 'fp-card fp-card-selected' : 'fp-card'}
                      aria-pressed={isSelected}
                      onClick={() => setSelectedFpKey((prev) => (prev === key ? null : key))}
                    >
                      <div className="fp-top">
                        <span className="fp-ability">{formatAbilityLabel(fp.ability)}</span>
                        <span className="fp-callout">{fp.callout}</span>
                      </div>
                      <div className="fp-meta">
                        {fp.player} ({capitalize(fp.agent)}) | spread {(fp.spread_cm / 100).toFixed(1)}m
                      </div>
                      <div className="fp-share">{item.shareText}</div>
                      <div className="fp-badges">
                        <span className="badge-support">
                          n={fp.n_rounds}/{fp.denom_rounds} rds, {fp.n_matches}m
                        </span>
                        {item.isLowSample ? (
                          <span className="badge-low-sample">Low sample</span>
                        ) : null}
                      </div>
                    </button>
                  </li>
                );
              })}
            </ul>
          )}
        </section>

        {aggregation !== null && aggregation.lowSampleSummaries.length > 0 ? (
          <section className="sidebar-section">
            <div className="sidebar-header">
              <h2 className="sidebar-title">
                Low-Sample Groups ({aggregation.lowSampleSummaries.length})
              </h2>
              <button
                type="button"
                className="btn-link"
                onClick={() =>
                  onChangeFilters((prev) => ({
                    ...prev,
                    includeLowSample: !prev.includeLowSample,
                  }))
                }
              >
                {filters.includeLowSample ? 'Exclude from heat' : 'Include in heat'}
              </button>
            </div>
            <p className="sidebar-hint">
              Groups below {filters.minSample} rounds are badged here and never silently dropped.
            </p>
            <ul className="ls-list">
              {aggregation.lowSampleSummaries.slice(0, 12).map((ls) => (
                <li key={ls.key} className="ls-item">
                  <div>
                    <strong>{formatAbilityLabel(ls.ability)}</strong> | {ls.player} (
                    {capitalize(ls.agent)})
                  </div>
                  <div className="ls-meta">
                    <span>
                      n={ls.nRounds}/{aggregation.denomRounds} rds, {ls.nMatches}m
                    </span>
                    <span className="badge-low-sample">Low sample</span>
                  </div>
                </li>
              ))}
            </ul>
          </section>
        ) : null}
      </aside>
    </div>
  );
}
