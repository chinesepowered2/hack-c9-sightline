import { isAbilityGroup } from '../data/abilities';
import type {
  AbilityGroup,
  LayerType,
  Manifest,
  ManifestTeam,
  PhaseFilter,
  RoundType,
  SideFilter,
} from '../data/types';

export const CLOUD9_MAIN_TEAM_ID = '79';
export const CLOUD9_GC_TEAM_ID = '3429';
export const FALLBACK_DEMO_OPPONENT_ID = '52324';

export interface FilterState {
  readonly teamId: string;
  readonly map: string;
  readonly side: SideFilter;
  readonly layer: LayerType;
  readonly abilityGroups: readonly AbilityGroup[];
  readonly abilities: readonly string[];
  readonly roundTypes: readonly RoundType[];
  readonly phase: PhaseFilter;
  readonly tMin: number;
  readonly tMax: number;
  readonly playerId?: string;
  readonly agent?: string;
  readonly patch?: string;
  readonly event?: string;
  readonly year?: string;
  readonly opponent?: string;
  readonly minSample: number;
  readonly includeLowSample: boolean;
}

export function isPinnedCloud9Team(teamId: string): boolean {
  return teamId === CLOUD9_MAIN_TEAM_ID || teamId === CLOUD9_GC_TEAM_ID;
}

export function formatTeamSeasonTag(team: ManifestTeam): string {
  if (team.seasons.length === 0) return '';
  if (team.seasons.length === 1) return `${team.seasons[0]} season`;
  return `${team.seasons[0]}-${team.seasons[team.seasons.length - 1]} seasons`;
}

export function formatTeamLabel(team: ManifestTeam): string {
  const tag = formatTeamSeasonTag(team);
  return tag ? `${team.name} (${tag})` : team.name;
}

export function sortTeamsForSelector(teams: readonly ManifestTeam[]): readonly ManifestTeam[] {
  const pinned: ManifestTeam[] = [];
  const opponents: ManifestTeam[] = [];

  for (const team of teams) {
    if (isPinnedCloud9Team(team.team_id)) {
      pinned.push(team);
    } else {
      opponents.push(team);
    }
  }

  pinned.sort((a, b) => {
    if (a.team_id === CLOUD9_MAIN_TEAM_ID && b.team_id !== CLOUD9_MAIN_TEAM_ID) return -1;
    if (b.team_id === CLOUD9_MAIN_TEAM_ID && a.team_id !== CLOUD9_MAIN_TEAM_ID) return 1;
    return a.name.localeCompare(b.name);
  });

  opponents.sort((a, b) => a.name.localeCompare(b.name) || a.team_id.localeCompare(b.team_id));

  return [...pinned, ...opponents];
}

export function pickMostPlayedMap(team: ManifestTeam, manifest: Manifest): string {
  if (team.maps.length === 0) {
    const allMaps = Object.keys(manifest.maps).sort();
    return allMaps[0] ?? '';
  }
  const sorted = [...team.maps].sort((a, b) => {
    const aRounds = team.map_rounds[a] ?? 0;
    const bRounds = team.map_rounds[b] ?? 0;
    if (bRounds !== aRounds) return bRounds - aRounds;
    return a.localeCompare(b);
  });
  return sorted[0] ?? '';
}

export function getDefaultFilters(manifest: Manifest): FilterState {
  const sortedTeams = sortTeamsForSelector(manifest.teams);
  const demoId = manifest.demo?.opponent_team_id ?? FALLBACK_DEMO_OPPONENT_ID;
  const demoOpponent = sortedTeams.find((t) => t.team_id === demoId);
  const firstOpponent = sortedTeams.find((t) => !isPinnedCloud9Team(t.team_id));
  const chosenTeam = demoOpponent ?? firstOpponent ?? sortedTeams[0];

  const teamId = chosenTeam?.team_id ?? '';
  const map = chosenTeam !== undefined ? pickMostPlayedMap(chosenTeam, manifest) : '';

  return {
    teamId,
    map,
    side: 'defender',
    layer: 'landing',
    abilityGroups: ['sentinel'],
    abilities: [],
    roundTypes: [],
    phase: 'all',
    tMin: 0,
    tMax: 100,
    minSample: manifest.min_sample_default > 0 ? manifest.min_sample_default : 8,
    includeLowSample: false,
  };
}

function sameStringSet(a: readonly string[], b: readonly string[]): boolean {
  if (a.length !== b.length) return false;
  const sa = [...a].sort();
  const sb = [...b].sort();
  for (let i = 0; i < sa.length; i += 1) {
    if (sa[i] !== sb[i]) return false;
  }
  return true;
}

function isRoundType(value: string): value is RoundType {
  return value === 'pistol' || value === 'eco' || value === 'half' || value === 'full';
}

const SAFE_TOKEN = /^[A-Za-z0-9_-]+$/;
const ABILITY_TOKEN = /^[A-Za-z0-9_'-]+$/;

export function isSafeToken(value: string): boolean {
  return SAFE_TOKEN.test(value);
}

function isAbilityToken(value: string): boolean {
  return ABILITY_TOKEN.test(value);
}

function decodeTokenList<T extends string>(
  raw: string | null,
  isValid: (s: string) => boolean,
  fallback: readonly T[],
): readonly T[] {
  if (raw === null) {
    return fallback;
  }
  const trimmed = raw.trim();
  if (trimmed === '' || trimmed === 'none') {
    return [];
  }
  const tokens = trimmed.split(',').map((s) => s.trim());
  const valid = tokens.filter((s): s is T => isValid(s));
  if (valid.length !== tokens.length) {
    return fallback;
  }
  return Array.from(new Set(valid)).sort();
}

export function encodeFilters(state: FilterState, defaults: FilterState): string {
  const params = new URLSearchParams();

  if (state.teamId && state.teamId !== defaults.teamId) {
    params.set('team', state.teamId);
  }
  if (state.map && state.map !== defaults.map) {
    params.set('map', state.map);
  }
  if (state.side !== defaults.side) {
    params.set('side', state.side);
  }
  if (state.layer !== defaults.layer) {
    params.set('layer', state.layer);
  }
  if (!sameStringSet(state.abilityGroups, defaults.abilityGroups)) {
    const sorted = [...state.abilityGroups].sort();
    params.set('groups', sorted.length > 0 ? sorted.join(',') : 'none');
  }
  if (!sameStringSet(state.abilities, defaults.abilities)) {
    const sorted = [...state.abilities].sort();
    params.set('abilities', sorted.length > 0 ? sorted.join(',') : 'none');
  }
  if (!sameStringSet(state.roundTypes, defaults.roundTypes)) {
    const sorted = [...state.roundTypes].sort();
    params.set('rt', sorted.length > 0 ? sorted.join(',') : 'none');
  }
  if (state.phase !== defaults.phase) {
    params.set('phase', state.phase);
  }
  if (state.tMin !== defaults.tMin) {
    params.set('tMin', String(state.tMin));
  }
  if (state.tMax !== defaults.tMax) {
    params.set('tMax', String(state.tMax));
  }
  if (state.playerId) {
    params.set('player', state.playerId);
  }
  if (state.agent) {
    params.set('agent', state.agent);
  }
  if (state.patch) {
    params.set('patch', state.patch);
  }
  if (state.event) {
    params.set('event', state.event);
  }
  if (state.year) {
    params.set('year', state.year);
  }
  if (state.opponent) {
    params.set('opp', state.opponent);
  }
  if (state.minSample !== defaults.minSample) {
    params.set('minSample', String(state.minSample));
  }
  if (state.includeLowSample !== defaults.includeLowSample) {
    params.set('lowSample', state.includeLowSample ? '1' : '0');
  }

  return params.toString();
}

export function decodeFilters(
  search: string,
  defaults: FilterState,
  manifest?: Manifest,
): FilterState {
  const cleaned = search.startsWith('?') ? search.slice(1) : search;
  const params = new URLSearchParams(cleaned);

  const teamRaw = params.get('team')?.trim() ?? '';
  const teamId =
    teamRaw !== '' &&
    isSafeToken(teamRaw) &&
    (manifest === undefined || manifest.teams.some((t) => t.team_id === teamRaw))
      ? teamRaw
      : defaults.teamId;

  const mapRaw = params.get('map')?.trim() ?? '';
  let map =
    mapRaw !== '' &&
    isSafeToken(mapRaw) &&
    (manifest === undefined || manifest.maps[mapRaw] !== undefined)
      ? mapRaw
      : defaults.map;
  if (manifest !== undefined) {
    const team = manifest.teams.find((t) => t.team_id === teamId);
    if (team !== undefined && team.maps.length > 0 && !team.maps.includes(map)) {
      map = pickMostPlayedMap(team, manifest);
    }
  }

  const sideRaw = params.get('side');
  const side: SideFilter =
    sideRaw === 'attacker' || sideRaw === 'defender' || sideRaw === 'all' ? sideRaw : defaults.side;

  const layerRaw = params.get('layer');
  const layer: LayerType = layerRaw === 'cast' || layerRaw === 'landing' ? layerRaw : defaults.layer;

  const abilityGroups = decodeTokenList(params.get('groups'), isAbilityGroup, defaults.abilityGroups);
  const abilities = decodeTokenList(params.get('abilities'), isAbilityToken, defaults.abilities);
  const roundTypes = decodeTokenList(params.get('rt'), isRoundType, defaults.roundTypes);

  const phaseRaw = params.get('phase');
  const phase: PhaseFilter =
    phaseRaw === 'pre' || phaseRaw === 'post' || phaseRaw === 'all' ? phaseRaw : defaults.phase;

  const tMinRaw = params.get('tMin');
  const tMaxRaw = params.get('tMax');
  let tMin = defaults.tMin;
  let tMax = defaults.tMax;
  if (tMinRaw !== null) {
    const n = Number(tMinRaw);
    if (Number.isFinite(n)) {
      tMin = Math.max(0, Math.min(100, Math.round(n / 10) * 10));
    }
  }
  if (tMaxRaw !== null) {
    const n = Number(tMaxRaw);
    if (Number.isFinite(n)) {
      tMax = Math.max(0, Math.min(100, Math.round(n / 10) * 10));
    }
  }
  if (tMin > tMax) {
    const swap = tMin;
    tMin = tMax;
    tMax = swap;
  }

  const playerId = params.get('player')?.trim() || undefined;
  const agent = params.get('agent')?.trim() || undefined;
  const patch = params.get('patch')?.trim() || undefined;
  const event = params.get('event')?.trim() || undefined;
  const year = params.get('year')?.trim() || undefined;
  const opponent = params.get('opp')?.trim() || undefined;

  let minSample = defaults.minSample;
  const minSampleRaw = params.get('minSample');
  if (minSampleRaw !== null) {
    const n = Number(minSampleRaw);
    if (Number.isFinite(n) && n >= 1) {
      minSample = Math.min(100, Math.round(n));
    }
  }

  const lowSampleRaw = params.get('lowSample');
  const includeLowSample =
    lowSampleRaw === '1' || lowSampleRaw === 'true'
      ? true
      : lowSampleRaw === '0' || lowSampleRaw === 'false'
        ? false
        : defaults.includeLowSample;

  return {
    teamId,
    map,
    side,
    layer,
    abilityGroups,
    abilities,
    roundTypes,
    phase,
    tMin,
    tMax,
    playerId,
    agent,
    patch,
    event,
    year,
    opponent,
    minSample,
    includeLowSample,
  };
}
