import { useEffect, useMemo, useState } from 'react';
import { formatPatchRange } from '../components/EvidenceBadge';
import { formatAbilityLabel } from '../data/abilities';
import {
  buildReportPages,
  formatOpHeadline,
  selectDefaultReportMaps,
  sortCounterCards,
  sortTeamMapsByPlayCount,
} from '../data/analysis';
import {
  loadOpMapProfile,
  loadTeamCounterPlan,
  loadTeamMapBundle,
  loadTeamPistolProfile,
} from '../data/loaders';
import type {
  CounterCard,
  Fingerprint,
  Manifest,
  OpMapProfile,
  PistolMapProfile,
  TeamCounterPlan,
  TeamMapBundle,
  TeamPistolProfile,
} from '../data/types';
import {
  formatTeamLabel,
  pickMostPlayedMap,
  sortTeamsForSelector,
  type FilterState,
} from '../state/filters';
import type { ReportPageSize } from '../state/urlState';

export interface ReportProps {
  readonly manifest: Manifest;
  readonly filters: FilterState;
  readonly selectedMaps: readonly string[];
  readonly pageSize: ReportPageSize;
  readonly onChangeMaps: (maps: readonly string[]) => void;
  readonly onChangePageSize: (size: ReportPageSize) => void;
  readonly onChangeFilters: (updater: (prev: FilterState) => FilterState) => void;
}

interface MapDossierData {
  readonly teamMap: TeamMapBundle;
  readonly opProfile: OpMapProfile;
  readonly pistol: PistolMapProfile | undefined;
  readonly topCounters: readonly CounterCard[];
  readonly events: readonly string[];
  readonly patches: readonly string[];
}

function capitalize(value: string): string {
  return value.length > 0 ? value[0]!.toUpperCase() + value.slice(1) : value;
}

function topFingerprintsBySide(
  fps: readonly Fingerprint[],
  side: 'defender' | 'attacker',
  limit = 4,
): readonly Fingerprint[] {
  return fps
    .filter((fp) => fp.side === side)
    .sort((a, b) => b.share - a.share || b.n_rounds - a.n_rounds)
    .slice(0, limit);
}

function collectMetadata(bundle: TeamMapBundle): {
  readonly events: readonly string[];
  readonly patches: readonly string[];
} {
  const events = new Set<string>();
  const patches = new Set<string>();
  for (const g of bundle.groups) {
    for (const ev of g.events) events.add(ev);
    for (const p of g.patches) patches.add(p);
  }
  return {
    events: Array.from(events).sort(),
    patches: Array.from(patches).sort(),
  };
}

export function Report({
  manifest,
  filters,
  selectedMaps,
  pageSize,
  onChangeMaps,
  onChangePageSize,
  onChangeFilters,
}: ReportProps) {
  const [pistolPlan, setPistolPlan] = useState<TeamPistolProfile | null>(null);
  const [counterPlan, setCounterPlan] = useState<TeamCounterPlan | null>(null);
  const [mapData, setMapData] = useState<Readonly<Record<string, MapDossierData>>>({});
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  const sortedTeams = useMemo(() => sortTeamsForSelector(manifest.teams), [manifest.teams]);
  const teamById = useMemo(
    () => new Map(manifest.teams.map((t) => [t.team_id, t])),
    [manifest.teams],
  );
  const currentTeam = teamById.get(filters.teamId);
  const teamMapsOrdered = useMemo(
    () => (currentTeam !== undefined ? sortTeamMapsByPlayCount(currentTeam) : []),
    [currentTeam],
  );

  const effectiveMaps = useMemo(() => {
    if (currentTeam === undefined) return [];
    const validSelected = selectedMaps.filter((m) => currentTeam.maps.includes(m));
    if (validSelected.length > 0) {
      return validSelected;
    }
    return selectDefaultReportMaps(currentTeam, 3);
  }, [currentTeam, selectedMaps]);

  const pages = useMemo(() => buildReportPages(effectiveMaps), [effectiveMaps]);
  const teamHeading = currentTeam ? formatTeamLabel(currentTeam) : filters.teamId;
  const generatedDate = manifest.generated_at.slice(0, 10);

  useEffect(() => {
    setMapData({});
    setPistolPlan(null);
    setCounterPlan(null);
    if (!filters.teamId || effectiveMaps.length === 0) {
      setLoading(false);
      setError(null);
      return;
    }
    let cancelled = false;
    setLoading(true);
    setError(null);

    Promise.all([
      loadTeamPistolProfile(filters.teamId),
      loadTeamCounterPlan(filters.teamId),
      Promise.all(
        effectiveMaps.map(async (m) => {
          const [teamMap, opProfile] = await Promise.all([
            loadTeamMapBundle(filters.teamId, m),
            loadOpMapProfile(filters.teamId, m),
          ]);
          return { map: m, teamMap, opProfile };
        }),
      ),
    ])
      .then(([pistol, counter, perMap]) => {
        if (cancelled) return;
        setPistolPlan(pistol);
        setCounterPlan(counter);

        const nextData: Record<string, MapDossierData> = {};
        for (const item of perMap) {
          const meta = collectMetadata(item.teamMap);
          const mapCounters = sortCounterCards(
            counter.cards.filter((c) => c.map === item.map),
          ).slice(0, 3);
          nextData[item.map] = {
            teamMap: item.teamMap,
            opProfile: item.opProfile,
            pistol: pistol.maps[item.map],
            topCounters: mapCounters,
            events: meta.events,
            patches: meta.patches,
          };
        }
        setMapData(nextData);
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
  }, [filters.teamId, effectiveMaps]);

  const handleToggleMap = (mapName: string): void => {
    const exists = effectiveMaps.includes(mapName);
    if (exists) {
      if (effectiveMaps.length <= 1) return;
      onChangeMaps(effectiveMaps.filter((m) => m !== mapName));
    } else {
      const next = [...effectiveMaps, mapName];
      onChangeMaps(next);
    }
  };

  const handleTeamChange = (nextTeamId: string): void => {
    const nextTeam = teamById.get(nextTeamId);
    onChangeMaps([]);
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

  const pageRuleCss =
    pageSize === 'letter'
      ? '@page { size: letter portrait; margin: 12mm; }'
      : '@page { size: A4 portrait; margin: 12mm; }';

  return (
    <main className={`view-page report-view report-page-${pageSize}`}>
      <style>{pageRuleCss}</style>

      <div className="view-toolbar no-print" role="region" aria-label="Scouting Report controls">
        <div className="toolbar-group">
          <label className="toolbar-label" htmlFor="report-team-select">
            Opponent
          </label>
          <select
            id="report-team-select"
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

        <div className="toolbar-group" role="group" aria-label="Select maps for report">
          <span className="toolbar-label">Maps ({effectiveMaps.length})</span>
          <div className="report-map-chips">
            {teamMapsOrdered.map((m) => {
              const checked = effectiveMaps.includes(m);
              return (
                <button
                  key={m}
                  type="button"
                  className={checked ? 'chip-btn chip-btn-active' : 'chip-btn'}
                  aria-pressed={checked}
                  onClick={() => handleToggleMap(m)}
                >
                  {capitalize(m)}
                </button>
              );
            })}
          </div>
        </div>

        <div className="toolbar-group" role="group" aria-label="Print page size">
          <span className="toolbar-label">Page size</span>
          <button
            type="button"
            className={pageSize === 'a4' ? 'seg-btn seg-btn-active' : 'seg-btn'}
            aria-pressed={pageSize === 'a4'}
            onClick={() => onChangePageSize('a4')}
          >
            A4
          </button>
          <button
            type="button"
            className={pageSize === 'letter' ? 'seg-btn seg-btn-active' : 'seg-btn'}
            aria-pressed={pageSize === 'letter'}
            onClick={() => onChangePageSize('letter')}
          >
            Letter
          </button>
        </div>

        <button
          type="button"
          className="btn-primary"
          disabled={loading || error !== null || pages.length === 0}
          title={
            loading
              ? 'Wait for all map dossiers to finish loading before printing'
              : error !== null
                ? 'Fix the loading error before printing'
                : 'Print or save the scouting report as PDF'
          }
          onClick={() => window.print()}
        >
          Print / Save PDF
        </button>
      </div>

      {error !== null ? (
        <div className="error-panel" role="alert">
          <h2>Unable to build scouting report</h2>
          <p>{error}</p>
        </div>
      ) : null}

      {loading ? <p className="empty-note">Preparing printable map dossiers...</p> : null}

      <div className="report-pages">
        {pages.map((page) => {
          const data = mapData[page.map];
          const earlyWin = data?.opProfile.windows.find((w) => w.window === '0-20');
          const opHeadline =
            data !== undefined ? formatOpHeadline(data.opProfile.team_name, earlyWin) : '';
          const defFps =
            data !== undefined ? topFingerprintsBySide(data.teamMap.fingerprints, 'defender', 4) : [];
          const atkFps =
            data !== undefined ? topFingerprintsBySide(data.teamMap.fingerprints, 'attacker', 4) : [];
          const patchSummary =
            data !== undefined && data.patches.length > 0 ? formatPatchRange(data.patches) : 'all patches';
          const eventSummary =
            data !== undefined && data.events.length > 0
              ? data.events.slice(0, 3).join(', ')
              : 'GRID official feed';

          return (
            <article
              key={page.map}
              className={
                page.pageBreakBefore ? 'report-page report-page-break' : 'report-page'
              }
              data-testid={`report-page-${page.map}`}
            >
              <header className="report-page-header">
                <div>
                  <div className="report-kicker">
                    Sightline Scouting Dossier | Page {page.pageNumber} of {page.totalPages} ({pageSize.toUpperCase()})
                  </div>
                  <h1 className="report-title">
                    {teamHeading}: {capitalize(page.map)}
                  </h1>
                </div>
                <div className="report-meta-block">
                  <span>
                    Map sample:{' '}
                    {data !== undefined
                      ? `${data.teamMap.margins.total_matches} matches, ${data.teamMap.margins.total_rounds} rounds`
                      : loading
                        ? 'loading...'
                        : 'not loaded'}
                  </span>
                  <span>
                    Team corpus: {currentTeam?.n_matches ?? 0} matches, {currentTeam?.n_rounds ?? 0} rounds
                  </span>
                  <span>
                    Coverage: {eventSummary} | {patchSummary}
                  </span>
                  <span>Generated: {generatedDate}</span>
                </div>
              </header>

              {data === undefined ? (
                <p className="report-empty">
                  {loading ? 'Loading map dossier...' : 'Map dossier unavailable.'}
                </p>
              ) : null}

              {data !== undefined ? (
                <div className="report-sections">
                  <section className="report-section">
                    <h2>1. Default Utility Setups</h2>
                    <div className="report-two-col">
                      <div>
                        <h3>Defense setups</h3>
                        {defFps.length === 0 ? (
                          <p className="report-empty">No recurring defense setups (support &gt;= 4).</p>
                        ) : (
                          <ul className="report-list">
                            {defFps.map((fp) => (
                              <li key={`${fp.player}-${fp.ability}-${fp.cx}-${fp.cy}`}>
                                <strong>{fp.callout}</strong>: {fp.player} ({capitalize(fp.agent)}){' '}
                                {formatAbilityLabel(fp.ability)} in{' '}
                                <strong>{Math.round(fp.share * 100)}%</strong> (n={fp.n_rounds}/
                                {fp.denom_rounds} rounds, {fp.n_matches} matches)
                                {fp.n_rounds < filters.minSample || fp.low_sample ? ' [Low sample]' : ''}
                              </li>
                            ))}
                          </ul>
                        )}
                      </div>
                      <div>
                        <h3>Attack setups</h3>
                        {atkFps.length === 0 ? (
                          <p className="report-empty">No recurring attack setups (support &gt;= 4).</p>
                        ) : (
                          <ul className="report-list">
                            {atkFps.map((fp) => (
                              <li key={`${fp.player}-${fp.ability}-${fp.cx}-${fp.cy}`}>
                                <strong>{fp.callout}</strong>: {fp.player} ({capitalize(fp.agent)}){' '}
                                {formatAbilityLabel(fp.ability)} in{' '}
                                <strong>{Math.round(fp.share * 100)}%</strong> (n={fp.n_rounds}/
                                {fp.denom_rounds} rounds, {fp.n_matches} matches)
                                {fp.n_rounds < filters.minSample || fp.low_sample ? ' [Low sample]' : ''}
                              </li>
                            ))}
                          </ul>
                        )}
                      </div>
                    </div>
                  </section>

                  <section className="report-section">
                    <h2>2. Operator Habits</h2>
                    <p className="report-headline-line">{opHeadline}</p>
                    <div className="report-window-grid">
                      {data.opProfile.windows.map((w) => (
                        <div key={w.window} className="report-window-box">
                          <div className="report-window-title">
                            {w.window === 'freeze' ? 'Freeze time window' : `${w.window} s window`}
                          </div>
                          <div>
                            n={w.n_stretches} stretches (window n={w.n_rounds} rounds, mean hold{' '}
                            {w.mean_hold_s.toFixed(1)} s)
                          </div>
                          <div>
                            {w.op_kills} op kills / {w.died_holding} died holding
                          </div>
                          <div>
                            Aggressive {w.aggressive_count} / Passive {w.passive_count}
                            {w.n_rounds < filters.minSample || w.low_sample ? ' [Low sample]' : ''}
                          </div>
                        </div>
                      ))}
                    </div>
                  </section>

                  <section className="report-section">
                    <h2>3. Pistol Round Tendencies</h2>
                    {data.pistol === undefined ? (
                      <p className="report-empty">No pistol round summary for this map (n=0).</p>
                    ) : (
                      <div className="report-pistol-grid">
                        <div>
                          <p className="report-meta-line">
                            Total pistol rounds: n={data.pistol.total_pistol_rounds} ({data.pistol.n_matches}{' '}
                            {data.pistol.n_matches === 1 ? 'match' : 'matches'})
                            {data.pistol.total_pistol_rounds < filters.minSample || data.pistol.low_sample
                              ? ' [Low sample]'
                              : ''}
                          </p>
                          <ul className="report-list">
                            {data.pistol.by_side.map((s) => (
                              <li key={s.side}>
                                <strong>{capitalize(s.side)}</strong>: win rate{' '}
                                {Math.round(s.win_rate * 100)}% ({s.wins}/{s.n_rounds} rounds), opening
                                duel {Math.round(s.first_duel_win_rate * 100)}% ({s.first_duel_wins}/
                                {s.first_duel_total})
                                {s.first_duel_low_sample ? ' [Low sample]' : ''}
                              </li>
                            ))}
                          </ul>
                        </div>
                        <div>
                          <h3>Top pistol weapons</h3>
                          {data.pistol.top_weapons.length === 0 ? (
                            <p className="report-empty">No pistol weapon kills recorded.</p>
                          ) : (
                            <ul className="report-list">
                              {data.pistol.top_weapons.slice(0, 4).map((w) => (
                                <li key={w.weapon}>
                                  <strong>{capitalize(w.weapon)}</strong>: {Math.round(w.share * 100)}% (
                                  {w.kills}/{w.total_kills} kills)
                                </li>
                              ))}
                            </ul>
                          )}
                        </div>
                      </div>
                    )}
                  </section>

                  <section className="report-section">
                    <h2>4. Top Three Exploitable Patterns</h2>
                    {data.topCounters.length === 0 ? (
                      <p className="report-empty">
                        No deterministic counter patterns met the &gt;=60% and n&gt;=10 rounds threshold on{' '}
                        {capitalize(page.map)} (total team cards: {counterPlan?.cards.length ?? 0}, pistol
                        maps: {pistolPlan ? Object.keys(pistolPlan.maps).length : 0}).
                      </p>
                    ) : (
                      <ol className="report-counter-list">
                        {data.topCounters.map((card) => (
                          <li key={card.id} className="report-counter-item">
                            <div className="report-counter-head">
                              <strong>{card.title}</strong>
                              <span className="report-pattern-badge">
                                {Math.round(card.support * 100)}% (n={card.numerator}/{card.denominator}{' '}
                                rounds, {card.n_matches} matches)
                                {card.low_sample ? ' [Low sample]' : ''}
                              </span>
                            </div>
                            <p>{card.text}</p>
                          </li>
                        ))}
                      </ol>
                    )}
                  </section>
                </div>
              ) : null}

              <footer className="report-page-footer">
                <span>Match data is provided by GRID. This project is not endorsed by Riot Games.</span>
                <span>Sightline v{manifest.code_version}</span>
              </footer>
            </article>
          );
        })}
      </div>
    </main>
  );
}
