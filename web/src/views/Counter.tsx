import { useEffect, useMemo, useState } from 'react';
import { formatPatchRange } from '../components/EvidenceBadge';
import {
  COUNTER_SUPPORT_FLOOR,
  filterAndSortCounterCards,
  groupCounterCardsByMap,
  parseCounterCardDetails,
} from '../data/analysis';
import { loadTeamCounterPlan } from '../data/loaders';
import type { Manifest, TeamCounterPlan } from '../data/types';
import {
  formatTeamLabel,
  pickMostPlayedMap,
  sortTeamsForSelector,
  type FilterState,
} from '../state/filters';

export interface CounterProps {
  readonly manifest: Manifest;
  readonly filters: FilterState;
  readonly selectedMap: string;
  readonly minSupport: number;
  readonly onChangeMap: (map: string) => void;
  readonly onChangeMinSupport: (minSupport: number) => void;
  readonly onChangeFilters: (updater: (prev: FilterState) => FilterState) => void;
}

function capitalize(value: string): string {
  return value.length > 0 ? value[0]!.toUpperCase() + value.slice(1) : value;
}

export function Counter({
  manifest,
  filters,
  selectedMap,
  minSupport,
  onChangeMap,
  onChangeMinSupport,
  onChangeFilters,
}: CounterProps) {
  const [plan, setPlan] = useState<TeamCounterPlan | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  const sortedTeams = useMemo(() => sortTeamsForSelector(manifest.teams), [manifest.teams]);
  const teamById = useMemo(
    () => new Map(manifest.teams.map((t) => [t.team_id, t])),
    [manifest.teams],
  );
  const currentTeam = teamById.get(filters.teamId);
  const teamHeading = currentTeam ? formatTeamLabel(currentTeam) : filters.teamId;

  useEffect(() => {
    setPlan(null);
    if (!filters.teamId) {
      setLoading(false);
      setError(null);
      return;
    }
    let cancelled = false;
    setLoading(true);
    setError(null);

    loadTeamCounterPlan(filters.teamId)
      .then((cp) => {
        if (cancelled) return;
        setPlan(cp);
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
  }, [filters.teamId]);

  const availableMaps = useMemo(() => {
    const set = new Set<string>(currentTeam?.maps ?? []);
    if (plan !== null) {
      for (const c of plan.cards) {
        set.add(c.map);
      }
    }
    return Array.from(set).sort();
  }, [currentTeam, plan]);

  const effectiveMinSupport = Math.min(0.95, Math.max(COUNTER_SUPPORT_FLOOR, minSupport));

  const filteredCards = useMemo(
    () =>
      plan !== null
        ? filterAndSortCounterCards(plan.cards, {
            map: selectedMap,
            minSupport: effectiveMinSupport,
            minRounds: plan.min_rounds,
            planMinSupport: plan.min_support,
          })
        : [],
    [plan, selectedMap, effectiveMinSupport],
  );

  const groupedByMap = useMemo(() => groupCounterCardsByMap(filteredCards), [filteredCards]);

  const handleTeamChange = (nextTeamId: string): void => {
    const nextTeam = teamById.get(nextTeamId);
    onChangeMap('all');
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
    <main className="view-page counter-page">
      <div className="view-toolbar" role="region" aria-label="Counter plan filters">
        <div className="toolbar-group">
          <label className="toolbar-label" htmlFor="counter-team-select">
            Opponent
          </label>
          <select
            id="counter-team-select"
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
          <label className="toolbar-label" htmlFor="counter-map-select">
            Map
          </label>
          <select
            id="counter-map-select"
            className="field-select toolbar-select"
            value={selectedMap}
            onChange={(e) => onChangeMap(e.target.value)}
          >
            <option value="all">All maps ({availableMaps.length})</option>
            {availableMaps.map((m) => (
              <option key={m} value={m}>
                {capitalize(m)}
              </option>
            ))}
          </select>
        </div>

        <div className="toolbar-group toolbar-slider-group">
          <label className="toolbar-label" htmlFor="counter-support-slider">
            Min support: {Math.round(effectiveMinSupport * 100)}%
          </label>
          <input
            id="counter-support-slider"
            type="range"
            min={60}
            max={95}
            step={5}
            value={Math.round(effectiveMinSupport * 100)}
            onChange={(e) => onChangeMinSupport(Number(e.target.value) / 100)}
          />
        </div>

        <div className="evidence-badge" role="status">
          <span className="evidence-counts">
            {filteredCards.length} of {plan?.cards.length ?? 0} deterministic cards
          </span>
          <span className="evidence-patches">
            Rule floor: &gt;=60% support, n &gt;= {plan?.min_rounds ?? 10} rounds
          </span>
        </div>
      </div>

      <div className="view-header">
        <div>
          <h1 className="atlas-title">{teamHeading}: Anti-Strat Counter Plan</h1>
          <p className="atlas-subtitle">
            Deterministic rule-based cards generated strictly from recurring tendencies (support &gt;= 60%,
            n &gt;= 10 rounds). No chatbot, no free-text generation.
          </p>
        </div>
      </div>

      {error !== null ? (
        <div className="error-panel" role="alert">
          <h2>Unable to load counter plan</h2>
          <p>{error}</p>
        </div>
      ) : null}

      {loading ? <p className="empty-note">Loading counter plan cards...</p> : null}

      {!loading && error === null && groupedByMap.length === 0 ? (
        <div className="panel">
          <p className="empty-note">
            No counter cards match{' '}
            {selectedMap === 'all' ? 'all maps' : `map "${selectedMap}"`} at &gt;=
            {Math.round(effectiveMinSupport * 100)}% support with n &gt;= {plan?.min_rounds ?? 10}{' '}
            rounds (total team cards: {plan?.cards.length ?? 0}).
          </p>
        </div>
      ) : null}

      <div className="counter-groups">
        {groupedByMap.map((group) => (
          <section key={group.map} className="counter-map-group" aria-label={`${group.map} counter cards`}>
            <div className="counter-group-header">
              <h2 className="panel-title">{capitalize(group.map)}</h2>
              <span className="badge-support">
                {group.cards.length} {group.cards.length === 1 ? 'card' : 'cards'}
              </span>
            </div>

            <div className="counter-card-grid">
              {group.cards.map((card) => {
                const details = parseCounterCardDetails(card);
                const supportPct = Math.round(card.support * 100);
                const patchText = formatPatchRange(card.patches);

                return (
                  <article key={card.id} className="counter-card" data-testid="counter-card">
                    <div className="counter-card-top">
                      <span className="counter-kind-tag">{card.kind.replaceAll('_', ' ')}</span>
                      <span className="counter-support-pill">
                        {supportPct}% (n={card.numerator}/{card.denominator} rounds)
                      </span>
                    </div>

                    <h3 className="counter-card-title">{card.title}</h3>
                    <p className="counter-card-rule">{details.conditionText}</p>

                    <div className="counter-answer-box">
                      <span className="counter-answer-label">Suggested answer (utility / timing)</span>
                      <p className="counter-answer-text">{details.suggestedAnswer}</p>
                    </div>

                    <div className="counter-evidence-line">
                      <span>
                        Support: <strong>{supportPct}%</strong> ({card.numerator}/{card.denominator}{' '}
                        {card.side} rounds)
                      </span>
                      <span>
                        {card.n_matches} {card.n_matches === 1 ? 'match' : 'matches'}
                      </span>
                      {patchText ? <span>{patchText}</span> : null}
                      {card.low_sample ? <span className="badge-low-sample">Low sample</span> : null}
                    </div>

                    <details className="counter-why">
                      <summary>Why (numbers)</summary>
                      <dl className="counter-why-grid">
                        <div>
                          <dt>Observed rounds</dt>
                          <dd>
                            {card.numerator} / {card.denominator} ({(card.support * 100).toFixed(1)}%)
                          </dd>
                        </div>
                        <div>
                          <dt>Matches</dt>
                          <dd>{card.n_matches}</dd>
                        </div>
                        <div>
                          <dt>Map / Side</dt>
                          <dd>
                            {capitalize(card.map)} ({capitalize(card.side)})
                          </dd>
                        </div>
                        <div>
                          <dt>Callout</dt>
                          <dd>{card.callout ?? 'Map-wide'}</dd>
                        </div>
                        <div>
                          <dt>Patches</dt>
                          <dd>{card.patches.length > 0 ? card.patches.join(', ') : 'n/a'}</dd>
                        </div>
                        <div>
                          <dt>Rule gate</dt>
                          <dd>
                            support &gt;= {Math.round((plan?.min_support ?? 0.6) * 100)}% and n &gt;={' '}
                            {plan?.min_rounds ?? 10} rounds
                          </dd>
                        </div>
                      </dl>
                    </details>
                  </article>
                );
              })}
            </div>
          </section>
        ))}
      </div>
    </main>
  );
}
