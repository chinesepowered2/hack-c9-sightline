import type {
  Manifest,
  MapBundle,
  OpMapProfile,
  TeamCounterPlan,
  TeamMapBundle,
  TeamPistolProfile,
  TeamSelfScout,
} from './types';
import {
  validateManifest,
  validateMapCallouts,
  validateMapDensity,
  validateOpMapProfile,
  validateTeamCounterPlan,
  validateTeamMapBundle,
  validateTeamPistolProfile,
  validateTeamSelfScout,
} from './validators';

export function buildDataUrl(relativePath: string): string {
  const base = import.meta.env.BASE_URL ?? './';
  const normalizedBase = base.endsWith('/') ? base : `${base}/`;
  const cleanRel = relativePath.startsWith('/') ? relativePath.slice(1) : relativePath;
  return `${normalizedBase}data/${cleanRel}`;
}

async function fetchRaw(relativePath: string): Promise<unknown> {
  const url = buildDataUrl(relativePath);
  const response = await fetch(url);
  if (!response.ok) {
    throw new Error(`Failed to fetch ${relativePath}: HTTP ${response.status}`);
  }
  const buf = await response.arrayBuffer();
  const bytes = new Uint8Array(buf);
  if (bytes.length >= 2 && bytes[0] === 0x1f && bytes[1] === 0x8b) {
    const stream = new Blob([buf]).stream().pipeThrough(new DecompressionStream('gzip'));
    const text = await new Response(stream).text();
    const parsed: unknown = JSON.parse(text);
    return parsed;
  }
  const parsed: unknown = JSON.parse(new TextDecoder().decode(bytes));
  return parsed;
}

async function fetchJson(relativePath: string): Promise<unknown> {
  if (relativePath === 'manifest.json') {
    return fetchRaw(relativePath);
  }
  const manifest = await loadManifest();
  const suffix = manifest.compression === 'gzip' && relativePath.endsWith('.json') ? '.gz' : '';
  return fetchRaw(`${relativePath}${suffix}`);
}

let manifestCache: Promise<Manifest> | null = null;
const mapBundleCache = new Map<string, Promise<MapBundle>>();
const teamMapCache = new Map<string, Promise<TeamMapBundle>>();
const opProfileCache = new Map<string, Promise<OpMapProfile>>();
const pistolCache = new Map<string, Promise<TeamPistolProfile>>();
const counterCache = new Map<string, Promise<TeamCounterPlan>>();
const selfScoutCache = new Map<string, Promise<TeamSelfScout>>();

export function clearLoaderCaches(): void {
  manifestCache = null;
  mapBundleCache.clear();
  teamMapCache.clear();
  opProfileCache.clear();
  pistolCache.clear();
  counterCache.clear();
  selfScoutCache.clear();
}

export function loadManifest(): Promise<Manifest> {
  if (manifestCache === null) {
    manifestCache = fetchRaw('manifest.json').then(validateManifest).catch((err: unknown) => {
      manifestCache = null;
      throw err;
    });
  }
  return manifestCache;
}

export function loadMapBundle(mapName: string): Promise<MapBundle> {
  const existing = mapBundleCache.get(mapName);
  if (existing !== undefined) {
    return existing;
  }
  const pending = Promise.all([
    fetchJson(`maps/${encodeURIComponent(mapName)}/density.json`).then(validateMapDensity),
    fetchJson(`maps/${encodeURIComponent(mapName)}/callouts.json`).then(validateMapCallouts),
  ])
    .then(([density, callouts]) => ({ density, callouts }))
    .catch((err: unknown) => {
      mapBundleCache.delete(mapName);
      throw err;
    });
  mapBundleCache.set(mapName, pending);
  return pending;
}

export function loadTeamMapBundle(teamId: string, mapName: string): Promise<TeamMapBundle> {
  const key = `${teamId}:${mapName}`;
  const existing = teamMapCache.get(key);
  if (existing !== undefined) {
    return existing;
  }
  const pending = fetchJson(`teams/${encodeURIComponent(teamId)}/maps/${encodeURIComponent(mapName)}.json`)
    .then(validateTeamMapBundle)
    .catch((err: unknown) => {
      teamMapCache.delete(key);
      throw err;
    });
  teamMapCache.set(key, pending);
  return pending;
}

export function loadOpMapProfile(teamId: string, mapName: string): Promise<OpMapProfile> {
  const key = `${teamId}:${mapName}`;
  const existing = opProfileCache.get(key);
  if (existing !== undefined) {
    return existing;
  }
  const pending = fetchJson(`teams/${encodeURIComponent(teamId)}/op/${encodeURIComponent(mapName)}.json`)
    .then(validateOpMapProfile)
    .catch((err: unknown) => {
      opProfileCache.delete(key);
      throw err;
    });
  opProfileCache.set(key, pending);
  return pending;
}

export function loadTeamPistolProfile(teamId: string): Promise<TeamPistolProfile> {
  const existing = pistolCache.get(teamId);
  if (existing !== undefined) {
    return existing;
  }
  const pending = fetchJson(`teams/${encodeURIComponent(teamId)}/pistol.json`)
    .then(validateTeamPistolProfile)
    .catch((err: unknown) => {
      pistolCache.delete(teamId);
      throw err;
    });
  pistolCache.set(teamId, pending);
  return pending;
}

export function loadTeamCounterPlan(teamId: string): Promise<TeamCounterPlan> {
  const existing = counterCache.get(teamId);
  if (existing !== undefined) {
    return existing;
  }
  const pending = fetchJson(`counter/${encodeURIComponent(teamId)}.json`)
    .then(validateTeamCounterPlan)
    .catch((err: unknown) => {
      counterCache.delete(teamId);
      throw err;
    });
  counterCache.set(teamId, pending);
  return pending;
}

export function loadTeamSelfScout(teamId: string): Promise<TeamSelfScout> {
  const existing = selfScoutCache.get(teamId);
  if (existing !== undefined) {
    return existing;
  }
  const pending = fetchJson(`selfscout/${encodeURIComponent(teamId)}.json`)
    .then(validateTeamSelfScout)
    .catch((err: unknown) => {
      selfScoutCache.delete(teamId);
      throw err;
    });
  selfScoutCache.set(teamId, pending);
  return pending;
}
