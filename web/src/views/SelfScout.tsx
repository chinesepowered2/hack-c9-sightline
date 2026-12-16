import { useEffect, useMemo, useState } from 'react';
import { EvidenceBadge } from '../components/EvidenceBadge';
import { formatAbilityLabel } from '../data/abilities';
import { classifyEntropy } from '../data/analysis';
import { loadTeamSelfScout } from '../data/loaders';
import type { Manifest, SideValue, TeamSelfScout } from '../data/types';
import {
  CLOUD9_GC_TEAM_ID,
  CLOUD9_MAIN_TEAM_ID,
  formatTeamLabel,
  getDefaultFilters,
  pickMostPlayedMap,
  type FilterState,
} from '../state/filters';
import { Atlas } from './Atlas';

export interface SelfScoutProps {
  readonly manifest: Manifest;
  readonly filters: FilterState;
  readonly selfScoutTeamId: string;
  readonly selfScoutSide: SideValue;
  readonly onChangeSelfScoutTeam: (teamId: string) => void;
  readonly onChangeSelfScoutSide: (side: SideValue) => void;
  readonly onChangeFilters: (updater: (prev: FilterState) => FilterState) => void;
}

const ENTROPY_FORMULA_TOOLTIP =
  'Support-weighted normalized Shannon entropy per player-agent-ability group over its setup-cluster round counts plus a residual of uncovered early rounds. 0 = every group repeats one setup, 1 = uniform variety. Readable < 0.35, mixed < 0.70, varied >= 0.70.';

function capitalize(value: string): string {
  return value.length > 0 ? value[0]!.toUpperCase() + value.slice(1) : value;
}

export function SelfScout({
  manifest,
  filters,
  selfScoutTeamId,
  selfScoutSide,
  onChangeSelfScoutTeam,
  onChangeSelfScoutSide,
  onChangeFilters,
}: SelfScoutProps) {
  const [profile, setProfile] = useState<TeamSelfScout | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  const cloud9Teams = useMemo(
    () =>
      manifest.teams
        .filter((t) => t.team_id === CLOUD9_MAIN_TEAM_ID || t.team_id === CLOUD9_GC_TEAM_ID)
        .sort((a, b) => {
          if (a.team_id === CLOUD9_GC_TEAM_ID && b.team_id !== CLOUD9_GC_TEAM_ID) return -1;
          if (b.team_id === CLOUD9_GC_TEAM_ID && a.team_id !== CLOUD9_GC_TEAM_ID) return 1;
          return a.name.localeCompare(b.name);
        }),
    [manifest.teams],
  );

  const activeTeam = useMemo(() => {
    const found = manifest.teams.find((t) => t.team_id === selfScoutTeamId);
    return found ?? cloud9Teams[0];
  }, [manifest.teams, cloud9Teams, selfScoutTeamId]);

  const teamOptions = useMemo(() => {
    if (activeTeam === undefined || cloud9Teams.some((t) => t.team_id === activeTeam.team_id)) {
      return cloud9Teams;
    }
    return [...cloud9Teams, activeTeam];
  }, [cloud9Teams, activeTeam]);

  const activeTeamId = activeTeam?.team_id ?? selfScoutTeamId;
  const availableMaps = activeTeam ? activeTeam.maps : Object.keys(manifest.maps).sort();
  const activeMap =
    activeTeam !== undefined && activeTeam.maps.includes(filters.map)
      ? filters.map
      : activeTeam !== undefined
        ? pickMostPlayedMap(activeTeam, manifest)
        : filters.map;

  useEffect(() => {
    setProfile(null);
    if (!activeTeamId) {
      setLoading(false);
      setError(null);
      return;
    }
    let cancelled = false;
    setLoading(true);
    setError(null);

    loadTeamSelfScout(activeTeamId)
      .then((ss) => {
        if (cancelled) return;
        setProfile(ss);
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
  }, [activeTeamId]);

  const sideData = useMemo(() => {
    if (profile === null) return undefined;
    return profile.maps[activeMap]?.[selfScoutSide];
  }, [profile, activeMap, selfScoutSide]);

  const entropyClass = useMemo(
    () => classifyEntropy(sideData?.entropy_norm ?? null),
    [sideData],
  );

  const entropyNorm = sideData?.entropy_norm ?? null;
  const entropyPct =
    entropyNorm !== null ? Math.round(Math.max(0, Math.min(1, entropyNorm)) * 100) : 0;

  const atlasFilters: FilterState = useMemo(
    () => ({
      ...filters,
      teamId: activeTeamId,
      map: activeMap,
      side: selfScoutSide,
    }),
    [filters, activeTeamId, activeMap, selfScoutSide],
  );

  const handleAtlasFilterChange = (updater: (prev: FilterState) => FilterState): void => {
    const next = updater(atlasFilters);
    if ((next.side === 'attacker' || next.side === 'defender') && next.side !== selfScoutSide) {
      onChangeSelfScoutSide(next.side);
    }
    onChangeFilters((prev) => ({
      ...next,
      teamId: prev.teamId,
    }));
  };

  const handleResetFilters = (): void => {
    const base = getDefaultFilters(manifest);
    onChangeFilters((prev) => ({
      ...prev,
      layer: base.layer,
      abilityGroups: base.abilityGroups,
      abilities: base.abilities,
      roundTypes: base.roundTypes,
      phase: base.phase,
      tMin: base.tMin,
      tMax: base.tMax,
      playerId: undefined,
      agent: undefined,
      patch: undefined,
      event: undefined,
      year: undefined,
      opponent: undefined,
      minSample: base.minSample,
      includeLowSample: base.includeLowSample,
    }));
  };

  const teamHeading = activeTeam ? formatTeamLabel(activeTeam) : activeTeamId;

  return (
    <main className="view-page selfscout-page">
      <div className="view-toolbar" role="region" aria-label="Self-scout controls">
        <div className="toolbar-group">
          <label className="toolbar-label" htmlFor="selfscout-team-select">
            Cloud9 Roster
          </label>
          <select
            id="selfscout-team-select"
            className="field-select toolbar-select"
            value={activeTeamId}
            onChange={(e) => onChangeSelfScoutTeam(e.target.value)}
          >
            {teamOptions.map((team) => (
              <option key={team.team_id} value={team.team_id}>
                {formatTeamLabel(team)}
              </option>
            ))}
          </select>
        </div>

        <div className="toolbar-group">
          <label className="toolbar-label" htmlFor="selfscout-map-select">
            Map
          </label>
          <select
            id="selfscout-map-select"
            className="field-select toolbar-select"
            value={activeMap}
            onChange={(e) => onChangeFilters((prev) => ({ ...prev, map: e.target.value }))}
          >
            {availableMaps.map((m) => (
              <option key={m} value={m}>
                {capitalize(m)}
              </option>
            ))}
          </select>
        </div>

        <div className="toolbar-group" role="group" aria-label="Self-scout side">
          <span className="toolbar-label">Side</span>
          <button
            type="button"
            className={selfScoutSide === 'defender' ? 'seg-btn seg-btn-active' : 'seg-btn'}
            aria-pressed={selfScoutSide === 'defender'}
            onClick={() => onChangeSelfScoutSide('defender')}
          >
            Defense
          </button>
          <button
            type="button"
            className={selfScoutSide === 'attacker' ? 'seg-btn seg-btn-active' : 'seg-btn'}
            aria-pressed={selfScoutSide === 'attacker'}
            onClick={() => onChangeSelfScoutSide('attacker')}
          >
            Attack
          </button>
        </div>

        {sideData !== undefined ? (
          <EvidenceBadge
            nRounds={sideData.n_rounds}
            nMatches={sideData.n_matches}
            minSample={filters.minSample}
            lowSampleOverride={sideData.n_rounds < filters.minSample || sideData.low_sample}
            label="Self-scout sample"
          />
        ) : null}
      </div>

      <div className="view-header">
        <div>
          <h1 className="atlas-title">
            Self-Scout: {teamHeading} on {capitalize(activeMap)} ({capitalize(selfScoutSide)})
          </h1>
          <p className="atlas-subtitle">
            See what opponents see: normalized setup entropy and top recurring utility habits.
          </p>
        </div>
      </div>

      {error !== null ? (
        <div className="error-panel" role="alert">
          <h2>Unable to load self-scout profile</h2>
          <p>{error}</p>
        </div>
      ) : null}

      <div className="selfscout-top-grid">
        <section className="panel" aria-label="Predictability score gauge">
          <div className="panel-header">
            <h2 className="panel-title">Predictability Gauge</h2>
            <span className="panel-sub" title={ENTROPY_FORMULA_TOOLTIP}>
              Formula: H_norm = -sum(p log2 p) / log2(k)
            </span>
          </div>

          {loading ? (
            <p className="empty-note">Loading predictability score...</p>
          ) : error !== null ? (
            <p className="empty-note">Predictability score unavailable: loading failed.</p>
          ) : (
            <div className="entropy-card" title={ENTROPY_FORMULA_TOOLTIP}>
              <div className="entropy-score-row">
                <strong className="entropy-number" data-testid="entropy-value">
                  {sideData?.entropy_norm !== null && sideData?.entropy_norm !== undefined
                    ? sideData.entropy_norm.toFixed(3)
                    : 'n/a'}
                </strong>
                <span
                  className={`entropy-badge entropy-badge-${entropyClass.band}`}
                  data-testid="entropy-label"
                >
                  {entropyClass.label}
                </span>
              </div>

              <div
                className="entropy-gauge-track"
                role="meter"
                aria-label="Normalized setup entropy"
                aria-valuemin={0}
                aria-valuemax={1}
                aria-valuenow={entropyNorm ?? undefined}
                aria-valuetext={entropyNorm === null ? 'not available' : entropyNorm.toFixed(3)}
              >
                <div className="entropy-gauge-fill" style={{ width: `${entropyPct}%` }} />
                <span className="entropy-tick" style={{ left: '35%' }} aria-hidden="true" />
                <span className="entropy-tick" style={{ left: '70%' }} aria-hidden="true" />
              </div>

              <div className="entropy-scale-labels">
                <span>0.00 Readable (&lt;0.35)</span>
                <span>0.35 Mixed</span>
                <span>0.70 Varied</span>
                <span>1.00</span>
              </div>

              <p className="entropy-summary">{entropyClass.summary}</p>
              <p className="entropy-denom">
                Based on {sideData?.n_clusters ?? 0} recurring clusters across n={sideData?.n_rounds ?? 0}{' '}
                {selfScoutSide} rounds ({sideData?.n_matches ?? 0}{' '}
                {(sideData?.n_matches ?? 0) === 1 ? 'match' : 'matches'}).
              </p>
            </div>
          )}
        </section>

        <section className="panel" aria-label="Top 3 readable habits">
          <div className="panel-header">
            <h2 className="panel-title">Top 3 Readable Habits</h2>
            <span className="panel-sub">Highest-share recurring setups opponents can prep against</span>
          </div>

          {loading ? (
            <p className="empty-note">Loading readable habits...</p>
          ) : error !== null ? (
            <p className="empty-note">Readable habits unavailable: loading failed.</p>
          ) : (sideData?.top_readable_habits.length ?? 0) === 0 ? (
            <p className="empty-note">
              No recurring setup clusters (support &gt;= 4) recorded on {capitalize(activeMap)}{' '}
              {selfScoutSide}.
            </p>
          ) : (
            <ol className="habit-list">
              {(sideData?.top_readable_habits ?? []).slice(0, 3).map((habit) => {
                const isLow = habit.n_rounds < filters.minSample || habit.low_sample;
                return (
                  <li
                    key={`${habit.player}-${habit.ability}-${habit.cx}-${habit.cy}`}
                    className="habit-item"
                  >
                    <div className="habit-top">
                      <strong>
                        {habit.player} ({capitalize(habit.agent)})
                      </strong>
                      <span className="badge-support">
                        {Math.round(habit.share * 100)}% (n={habit.n_rounds}/{habit.denom_rounds} rounds)
                      </span>
                    </div>
                    <div className="habit-meta">
                      <span>
                        {formatAbilityLabel(habit.ability)} at <strong>{habit.callout}</strong>
                      </span>
                      <span>
                        {habit.n_matches} {habit.n_matches === 1 ? 'match' : 'matches'}
                      </span>
                      {isLow ? <span className="badge-low-sample">Low sample</span> : null}
                    </div>
                  </li>
                );
              })}
            </ol>
          )}
        </section>
      </div>

      <section className="selfscout-atlas-wrap" aria-label="Own-team Utility Atlas">
        <div className="selfscout-atlas-banner">
          <h2>Opponent View: Own-Team Utility Atlas ({teamHeading})</h2>
          <span>Inspect the exact heatmap and setup fingerprints an opponent scout sees.</span>
        </div>
        <Atlas
          manifest={manifest}
          filters={atlasFilters}
          onChangeFilters={handleAtlasFilterChange}
          onResetFilters={handleResetFilters}
          embedded
        />
      </section>
    </main>
  );
}
