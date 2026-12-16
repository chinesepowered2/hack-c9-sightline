import { useEffect, useMemo, useRef, useState } from 'react';
import type { KeyboardEvent } from 'react';
import { formatOpHeadline } from '../data/analysis';
import { loadMapBundle, loadOpMapProfile } from '../data/loaders';
import type {
  Manifest,
  MapBundle,
  OpMapProfile,
  OpWindowName,
  PlayerWeaponBuyRate,
  RoundType,
} from '../data/types';
import { renderOpSetupCanvas } from '../heatmap/renderer';
import {
  formatTeamLabel,
  pickMostPlayedMap,
  sortTeamsForSelector,
  type FilterState,
} from '../state/filters';

export interface OpProfilerProps {
  readonly manifest: Manifest;
  readonly filters: FilterState;
  readonly activeWindow: OpWindowName;
  readonly onChangeWindow: (window: OpWindowName) => void;
  readonly onChangeFilters: (updater: (prev: FilterState) => FilterState) => void;
}

const WINDOW_TABS: readonly { readonly id: OpWindowName; readonly label: string }[] = [
  { id: 'freeze', label: 'Freeze time' },
  { id: '0-20', label: '0-20 s' },
  { id: '20-40', label: '20-40 s' },
  { id: '40+', label: '40 s+' },
];

function windowLabel(w: OpWindowName): string {
  return w === 'freeze' ? 'freeze time' : `${w} s`;
}

const ROUND_TYPE_ORDER: readonly RoundType[] = ['pistol', 'eco', 'half', 'full'];

const AGGRESSION_METHOD_TOOLTIP =
  'Aggressive forward: merged defense stretch with net displacement <= 1500 cm and mean position closer to attacker freeze centroid than defender freeze centroid. Otherwise passive deep.';

function capitalize(value: string): string {
  return value.length > 0 ? value[0]!.toUpperCase() + value.slice(1) : value;
}

function formatPct(ratio: number): string {
  return `${Math.round(Math.max(0, Math.min(1, ratio)) * 100)}%`;
}

interface PlayerBuyRow {
  readonly key: string;
  readonly player: string;
  readonly agent: string;
  readonly byRoundType: Readonly<Record<RoundType, PlayerWeaponBuyRate | undefined>>;
}

function groupPlayerBuyRates(rows: readonly PlayerWeaponBuyRate[]): readonly PlayerBuyRow[] {
  const map = new Map<string, { player: string; agent: string; byRt: Record<string, PlayerWeaponBuyRate> }>();
  for (const row of rows) {
    const key = `${row.player}|${row.agent}`;
    let entry = map.get(key);
    if (entry === undefined) {
      entry = { player: row.player, agent: row.agent, byRt: {} };
      map.set(key, entry);
    }
    entry.byRt[row.round_type] = row;
  }
  return Array.from(map.entries())
    .sort((a, b) => a[1].player.localeCompare(b[1].player) || a[1].agent.localeCompare(b[1].agent))
    .map(([key, entry]) => ({
      key,
      player: entry.player,
      agent: entry.agent,
      byRoundType: {
        pistol: entry.byRt['pistol'],
        eco: entry.byRt['eco'],
        half: entry.byRt['half'],
        full: entry.byRt['full'],
      },
    }));
}

export function OpProfiler({
  manifest,
  filters,
  activeWindow,
  onChangeWindow,
  onChangeFilters,
}: OpProfilerProps) {
  const windowTabRefs = useRef<(HTMLButtonElement | null)[]>([]);

  const handleWindowTabKeyDown = (event: KeyboardEvent<HTMLButtonElement>, index: number): void => {
    const delta =
      event.key === 'ArrowRight' || event.key === 'ArrowDown'
        ? 1
        : event.key === 'ArrowLeft' || event.key === 'ArrowUp'
          ? -1
          : 0;
    if (delta === 0) return;
    event.preventDefault();
    const nextIndex = (index + delta + WINDOW_TABS.length) % WINDOW_TABS.length;
    const next = WINDOW_TABS[nextIndex];
    if (next === undefined) return;
    onChangeWindow(next.id);
    windowTabRefs.current[nextIndex]?.focus();
  };
  const [mapBundle, setMapBundle] = useState<MapBundle | null>(null);
  const [profile, setProfile] = useState<OpMapProfile | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedClusterIdx, setSelectedClusterIdx] = useState<number | null>(null);
  const [canvasSize, setCanvasSize] = useState<{ readonly width: number; readonly height: number }>({
    width: 560,
    height: 520,
  });

  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const wrapRef = useRef<HTMLDivElement | null>(null);

  const sortedTeams = useMemo(() => sortTeamsForSelector(manifest.teams), [manifest.teams]);
  const teamById = useMemo(
    () => new Map(manifest.teams.map((t) => [t.team_id, t])),
    [manifest.teams],
  );
  const currentTeam = teamById.get(filters.teamId);
  const availableMaps = currentTeam ? currentTeam.maps : Object.keys(manifest.maps).sort();
  const teamHeading = currentTeam ? formatTeamLabel(currentTeam) : filters.teamId;

  useEffect(() => {
    setSelectedClusterIdx(null);
    setMapBundle(null);
    setProfile(null);
    if (!filters.teamId || !filters.map) {
      setLoading(false);
      setError(null);
      return;
    }
    let cancelled = false;
    setLoading(true);
    setError(null);

    Promise.all([loadMapBundle(filters.map), loadOpMapProfile(filters.teamId, filters.map)])
      .then(([mb, op]) => {
        if (cancelled) return;
        setMapBundle(mb);
        setProfile(op);
        setLoading(false);
      })
      .catch((err: unknown) => {
        if (cancelled) return;
        setError(err instanceof Error ? err.message : String(err));
        setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [filters.teamId, filters.map]);

  useEffect(() => {
    setSelectedClusterIdx(null);
  }, [activeWindow]);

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

  const earlyWindow = useMemo(
    () => profile?.windows.find((w) => w.window === '0-20'),
    [profile],
  );

  const currentWindow = useMemo(
    () => profile?.windows.find((w) => w.window === activeWindow),
    [profile, activeWindow],
  );

  const headline = useMemo(
    () => (profile !== null ? formatOpHeadline(profile.team_name, earlyWindow) : ''),
    [profile, earlyWindow],
  );

  const teamBuyByRt = useMemo(() => {
    const out: Record<string, (typeof profile extends null ? never : OpMapProfile['buy_rates'][number]) | undefined> =
      {};
    if (profile !== null) {
      for (const row of profile.buy_rates) {
        out[row.round_type] = row;
      }
    }
    return out;
  }, [profile]);

  const playerBuyRows = useMemo(
    () => (profile !== null ? groupPlayerBuyRates(profile.player_buy_rates) : []),
    [profile],
  );

  const totalMapRounds = useMemo(
    () => profile?.buy_rates.reduce((sum, r) => sum + r.n_rounds, 0) ?? 0,
    [profile],
  );
  const maxMatches = useMemo(
    () => profile?.buy_rates.reduce((m, r) => Math.max(m, r.n_matches), 0) ?? 0,
    [profile],
  );
  const fullBuyStat = teamBuyByRt['full'];

  useEffect(() => {
    const canvas = canvasRef.current;
    if (canvas === null || mapBundle === null || profile === null) return;
    const dpr = window.devicePixelRatio || 1;
    renderOpSetupCanvas({
      canvas,
      width: canvasSize.width,
      height: canvasSize.height,
      dpr,
      density: mapBundle.density,
      callouts: mapBundle.callouts.callouts,
      bounds: profile.bounds,
      clusters: currentWindow?.clusters ?? [],
      selectedIndex: selectedClusterIdx,
    });
  }, [mapBundle, profile, currentWindow, selectedClusterIdx, canvasSize]);

  const handleTeamChange = (nextTeamId: string): void => {
    const nextTeam = teamById.get(nextTeamId);
    onChangeFilters((prev) => ({
      ...prev,
      teamId: nextTeamId,
      map:
        nextTeam !== undefined && nextTeam.maps.includes(prev.map)
          ? prev.map
          : nextTeam !== undefined
            ? pickMostPlayedMap(nextTeam, manifest)
            : prev.map,
    }));
  };

  return (
    <main className="view-page op-page">
      <div className="view-toolbar" role="region" aria-label="Op Profiler controls">
        <div className="toolbar-group">
          <label className="toolbar-label" htmlFor="op-team-select">
            Team
          </label>
          <select
            id="op-team-select"
            className="field-select toolbar-select"
            value={filters.teamId}
            onChange={(e) => handleTeamChange(e.target.value)}
          >
            {sortedTeams.map((team) => (
              <option key={team.team_id} value={team.team_id}>
                {formatTeamLabel(team)}
              </option>
            ))}
          </select>
        </div>

        <div className="toolbar-group">
          <label className="toolbar-label" htmlFor="op-map-select">
            Map
          </label>
          <select
            id="op-map-select"
            className="field-select toolbar-select"
            value={filters.map}
            onChange={(e) => onChangeFilters((prev) => ({ ...prev, map: e.target.value }))}
          >
            {availableMaps.map((m) => (
              <option key={m} value={m}>
                {capitalize(m)}
              </option>
            ))}
          </select>
        </div>

        <div className="toolbar-group">
          <label className="toolbar-label" htmlFor="op-min-sample">
            Min sample
          </label>
          <input
            id="op-min-sample"
            type="number"
            min={1}
            max={100}
            className="field-number"
            value={filters.minSample}
            onChange={(e) => {
              const n = Number(e.target.value);
              if (Number.isFinite(n) && n >= 1) {
                onChangeFilters((prev) => ({ ...prev, minSample: Math.min(100, Math.round(n)) }));
              }
            }}
          />
        </div>

        {profile !== null ? (
          <div className="evidence-badge" role="status">
            <span className="evidence-label">Op stretches</span>
            <span className="evidence-counts">
              n = {profile.merged_stretches} stretches over {totalMapRounds} rounds, {maxMatches}{' '}
              {maxMatches === 1 ? 'match' : 'matches'}
            </span>
            {totalMapRounds < filters.minSample ? (
              <span
                className="badge-low-sample"
                title={`Below minimum sample threshold (${filters.minSample} rounds)`}
              >
                Low sample (&lt;{filters.minSample})
              </span>
            ) : null}
          </div>
        ) : null}
      </div>

      <div className="view-header">
        <div>
          <h1 className="atlas-title">
            {teamHeading}: {capitalize(filters.map)} Operator and Odin Profiler
          </h1>
          <p className="op-headline" data-testid="op-headline">
            {loading ? 'Loading Operator profile...' : headline}
          </p>
        </div>
        {fullBuyStat !== undefined ? (
          <div className="op-quick-stat">
            <span className="op-quick-label">Full-buy Op rate</span>
            <strong className="op-quick-value">
              {formatPct(fullBuyStat.operator_rate)} (n={fullBuyStat.operator_rounds}/{fullBuyStat.n_rounds} rounds)
            </strong>
          </div>
        ) : null}
      </div>

      {error !== null ? (
        <div className="error-panel" role="alert">
          <h2>Unable to load Operator profile</h2>
          <p>{error}</p>
        </div>
      ) : null}

      {profile !== null ? (
        <div className="op-grid">
          <section className="panel op-map-panel" aria-label="Defense setup map">
            <div className="panel-header">
              <div>
                <h2 className="panel-title">Defense Setup Map</h2>
                <p className="panel-sub">
                  Merged stretches: {profile.merged_stretches} (raw {profile.raw_stretches})
                </p>
              </div>
              <div className="segmented-control op-window-tabs" role="tablist" aria-label="Defense time window">
                {WINDOW_TABS.map((tab, index) => {
                  const stat = profile.windows.find((w) => w.window === tab.id);
                  const isActive = tab.id === activeWindow;
                  return (
                    <button
                      key={tab.id}
                      ref={(el) => {
                        windowTabRefs.current[index] = el;
                      }}
                      type="button"
                      role="tab"
                      aria-selected={isActive}
                      tabIndex={isActive ? 0 : -1}
                      className={isActive ? 'seg-btn seg-btn-active' : 'seg-btn'}
                      onClick={() => onChangeWindow(tab.id)}
                      onKeyDown={(event) => handleWindowTabKeyDown(event, index)}
                    >
                      {tab.label} (n={stat?.n_stretches ?? 0})
                    </button>
                  );
                })}
              </div>
            </div>

            {currentWindow !== undefined ? (
              <div className="op-window-summary" data-testid="op-window-summary">
                <span>
                  Window {windowLabel(currentWindow.window)}: <strong>n={currentWindow.n_stretches} stretches</strong> (
                  {currentWindow.n_rounds} rounds, {currentWindow.n_matches}{' '}
                  {currentWindow.n_matches === 1 ? 'match' : 'matches'})
                </span>
                <span>
                  Mean hold: <strong>{currentWindow.mean_hold_s.toFixed(1)} s</strong>
                </span>
                <span>
                  Outcomes:{' '}
                  <strong>
                    {currentWindow.op_kills} op kills / {currentWindow.died_holding} died holding
                  </strong>
                </span>
                <span>
                  Posture:{' '}
                  <strong>
                    {currentWindow.n_stretches > 0
                      ? `${formatPct(currentWindow.aggressive_count / currentWindow.n_stretches)} aggressive`
                      : '0% aggressive'}{' '}
                    (n={currentWindow.aggressive_count}/{currentWindow.n_stretches})
                  </strong>
                </span>
                {currentWindow.n_stretches < filters.minSample || currentWindow.low_sample ? (
                  <span className="badge-low-sample">Low sample (&lt;{filters.minSample})</span>
                ) : null}
              </div>
            ) : null}

            {currentWindow !== undefined && currentWindow.callouts.length > 0 ? (
              <ul className="op-callout-list" aria-label="Operator holding share by callout">
                {currentWindow.callouts.map((co) => (
                  <li key={co.callout} className="op-callout-row">
                    <strong>{co.callout}</strong>
                    <span>
                      {formatPct(co.share)} (n={co.n_rounds}/{currentWindow.n_rounds} rounds,{' '}
                      {co.n_stretches} stretches)
                    </span>
                    {co.n_rounds < filters.minSample || co.low_sample ? (
                      <span className="badge-low-sample">Low sample</span>
                    ) : null}
                  </li>
                ))}
              </ul>
            ) : null}

            <div className="op-canvas-wrap" ref={wrapRef}>
              <canvas
                ref={canvasRef}
                className="heatmap-canvas"
                style={{ width: `${canvasSize.width}px`, height: `${canvasSize.height}px` }}
                role="img"
                aria-label={`${teamHeading} ${filters.map} defense Operator setup map for ${windowLabel(activeWindow)} window`}
              />
              {loading ? <div className="canvas-overlay">Loading map...</div> : null}
              {!loading && (currentWindow?.clusters.length ?? 0) === 0 ? (
                <div className="canvas-overlay">
                  No defense Op clusters (support &gt;= 4) in {windowLabel(activeWindow)} window (n=
                  {currentWindow?.n_stretches ?? 0} stretches).
                </div>
              ) : null}
            </div>

            <div className="op-map-legend">
              <span className="legend-chip" title={AGGRESSION_METHOD_TOOLTIP}>
                <span className="marker-diamond" aria-hidden="true" />
                Aggressive forward
              </span>
              <span className="legend-chip" title={AGGRESSION_METHOD_TOOLTIP}>
                <span className="marker-circle" aria-hidden="true" />
                Passive deep
              </span>
              <span className="legend-note" title={AGGRESSION_METHOD_TOOLTIP}>
                Method: displacement &lt;= 1500 cm and closer to attacker spawn centroid = aggressive forward.
              </span>
            </div>

            {currentWindow !== undefined && currentWindow.clusters.length > 0 ? (
              <div className="op-cluster-list">
                {currentWindow.clusters.map((cluster, idx) => {
                  const isSelected = selectedClusterIdx === idx;
                  const isLow = cluster.n_rounds < filters.minSample || cluster.low_sample;
                  return (
                    <button
                      key={`${cluster.callout}-${cluster.cx}-${cluster.cy}`}
                      type="button"
                      className={isSelected ? 'op-cluster-card op-cluster-card-active' : 'op-cluster-card'}
                      aria-pressed={isSelected}
                      onClick={() => setSelectedClusterIdx(isSelected ? null : idx)}
                    >
                      <div className="op-cluster-top">
                        <strong>{cluster.callout}</strong>
                        <span className="badge-support">
                          {formatPct(cluster.share)} of window rounds (n={cluster.n_rounds}/
                          {currentWindow.n_rounds} rounds, {cluster.n_stretches} stretches)
                        </span>
                      </div>
                      <div className="op-cluster-meta">
                        <span>
                          Top holder: {cluster.top_holder} ({capitalize(cluster.top_agent)})
                        </span>
                        <span>Mean hold: {cluster.mean_hold_s.toFixed(1)} s</span>
                        <span
                          className={
                            cluster.aggression === 'aggressive_forward'
                              ? 'badge-agg-forward'
                              : 'badge-agg-passive'
                          }
                          title={AGGRESSION_METHOD_TOOLTIP}
                        >
                          {cluster.aggression}
                        </span>
                        {isLow ? <span className="badge-low-sample">Low sample</span> : null}
                      </div>
                      <div className="op-cluster-outcome">
                        First-contact: {cluster.op_kills} op kills / {cluster.died_holding} died holding (
                        {cluster.n_stretches} stretches)
                      </div>
                    </button>
                  );
                })}
              </div>
            ) : null}
          </section>

          <div className="op-side-stack">
            <section className="panel" aria-label="Operator and Odin buy rates">
              <div className="panel-header">
                <h2 className="panel-title">Buy and Possession Rates (Operator / Odin)</h2>
                <span className="panel-sub">Post-buy inventory per round type</span>
              </div>

              <div className="table-scroll">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Scope</th>
                      {ROUND_TYPE_ORDER.map((rt) => (
                        <th key={rt}>{capitalize(rt)}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    <tr className="row-team">
                      <td>
                        <strong>Team total</strong>
                      </td>
                      {ROUND_TYPE_ORDER.map((rt) => {
                        const stat = teamBuyByRt[rt];
                        if (stat === undefined) {
                          return <td key={rt}>0/0 rounds</td>;
                        }
                        const opPct = Math.round(stat.operator_rate * 100);
                        const odinPct = Math.round(stat.odin_rate * 100);
                        const isLow = stat.n_rounds < filters.minSample || stat.low_sample;
                        return (
                          <td key={rt}>
                            <div className="rate-cell">
                              <div className="stacked-bar" aria-hidden="true">
                                <span
                                  className="bar-op"
                                  style={{ width: `${Math.min(100, opPct)}%` }}
                                />
                                <span
                                  className="bar-odin"
                                  style={{ width: `${Math.min(100 - Math.min(100, opPct), odinPct)}%` }}
                                />
                              </div>
                              <span className="rate-text">
                                Op {opPct}% ({stat.operator_rounds}/{stat.n_rounds} rounds)
                              </span>
                              <span className="rate-text-muted">
                                Odin {odinPct}% ({stat.odin_rounds}/{stat.n_rounds} rounds)
                              </span>
                              {isLow ? <span className="badge-low-sample">Low sample</span> : null}
                            </div>
                          </td>
                        );
                      })}
                    </tr>

                    {playerBuyRows.map((prow) => (
                      <tr key={prow.key}>
                        <td>
                          <div className="player-cell">
                            <strong>{prow.player}</strong>
                            <span className="player-agent">{capitalize(prow.agent)}</span>
                          </div>
                        </td>
                        {ROUND_TYPE_ORDER.map((rt) => {
                          const stat = prow.byRoundType[rt];
                          if (stat === undefined) {
                            return <td key={rt} className="muted-cell">0/0 rounds</td>;
                          }
                          const opPct = Math.round(stat.operator_rate * 100);
                          const odinPct = Math.round(stat.odin_rate * 100);
                          const isLow = stat.n_rounds < filters.minSample || stat.low_sample;
                          return (
                            <td key={rt}>
                              <div className="rate-cell">
                                <div className="stacked-bar" aria-hidden="true">
                                  <span
                                    className="bar-op"
                                    style={{ width: `${Math.min(100, opPct)}%` }}
                                  />
                                  <span
                                    className="bar-odin"
                                    style={{
                                      width: `${Math.min(100 - Math.min(100, opPct), odinPct)}%`,
                                    }}
                                  />
                                </div>
                                <span className="rate-text">
                                  Op {stat.operator_rounds}/{stat.n_rounds} ({opPct}%)
                                </span>
                                {stat.odin_rounds > 0 ? (
                                  <span className="rate-text-muted">
                                    Odin {stat.odin_rounds}/{stat.n_rounds} ({odinPct}%)
                                  </span>
                                ) : null}
                                {isLow ? <span className="badge-low-sample">Low sample</span> : null}
                              </div>
                            </td>
                          );
                        })}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <div className="bar-legend">
                <span className="legend-chip">
                  <span className="swatch-op" aria-hidden="true" />
                  Operator
                </span>
                <span className="legend-chip">
                  <span className="swatch-odin" aria-hidden="true" />
                  Odin
                </span>
              </div>
            </section>

            <section className="panel" aria-label="Operator holders">
              <div className="panel-header">
                <h2 className="panel-title">Holders</h2>
                <span className="panel-sub">Merged Op stretches per player and agent</span>
              </div>
              {profile.holders.length === 0 ? (
                <p className="empty-note">No Operator stretches recorded on this map (n=0).</p>
              ) : (
                <ul className="holder-list">
                  {profile.holders.map((h) => (
                    <li key={`${h.player}-${h.agent}`} className="holder-row" tabIndex={0}>
                      <div>
                        <strong>{h.player}</strong>{' '}
                        <span className="player-agent">({capitalize(h.agent)})</span>
                      </div>
                      <span className="badge-support">
                        {h.n_stretches} stretches | {h.n_rounds} rounds | {h.n_matches}{' '}
                        {h.n_matches === 1 ? 'match' : 'matches'}
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </section>

            <section className="panel" aria-label="Operator possession hand-offs">
              <div className="panel-header">
                <h2 className="panel-title">Possession Hand-offs</h2>
                <span className="panel-sub">Buyer or holder to pickup/drop within 15 s</span>
              </div>
              {profile.handoffs.length === 0 ? (
                <p className="empty-note">
                  No teammate hand-offs within 15 s gap observed on this map (n=0).
                </p>
              ) : (
                <ul className="handoff-list">
                  {profile.handoffs.map((hf) => (
                    <li
                      key={`${hf.from_player}-${hf.to_player}`}
                      className="handoff-row"
                      tabIndex={0}
                      aria-label={`Hand-off from ${hf.from_player} to ${hf.to_player}, ${hf.n} times across ${hf.n_rounds} rounds, gap at most 15 seconds`}
                    >
                      <span className="handoff-node">{hf.from_player}</span>
                      <svg
                        className="handoff-arrow"
                        width="56"
                        height="18"
                        viewBox="0 0 56 18"
                        aria-hidden="true"
                      >
                        <line x1="2" y1="9" x2="46" y2="9" stroke="#fde047" strokeWidth="2" />
                        <polygon points="44,4 54,9 44,14" fill="#fde047" />
                      </svg>
                      <span className="handoff-node">{hf.to_player}</span>
                      <span className="badge-support">
                        n={hf.n} ({hf.n_rounds} rounds, &lt;=15 s gap)
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </section>
          </div>
        </div>
      ) : null}
    </main>
  );
}
