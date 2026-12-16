import type { Manifest, MapBundle, TeamMapBundle } from './types';
import {
  validateManifest,
  validateMapCallouts,
  validateMapDensity,
  validateTeamMapBundle,
} from './validators';

export function buildDataUrl(relativePath: string): string {
  const base = import.meta.env.BASE_URL ?? './';
  const normalizedBase = base.endsWith('/') ? base : `${base}/`;
  const cleanRel = relativePath.startsWith('/') ? relativePath.slice(1) : relativePath;
  return `${normalizedBase}data/${cleanRel}`;
}

async function fetchJson(relativePath: string): Promise<unknown> {
  const url = buildDataUrl(relativePath);
  const response = await fetch(url);
  if (!response.ok) {
    throw new Error(`Failed to fetch ${relativePath}: HTTP ${response.status}`);
  }
  const parsed: unknown = await response.json();
  return parsed;
}

let manifestCache: Promise<Manifest> | null = null;
const mapBundleCache = new Map<string, Promise<MapBundle>>();
const teamMapCache = new Map<string, Promise<TeamMapBundle>>();

export function clearLoaderCaches(): void {
  manifestCache = null;
  mapBundleCache.clear();
  teamMapCache.clear();
}

export function loadManifest(): Promise<Manifest> {
  if (manifestCache === null) {
    manifestCache = fetchJson('manifest.json').then(validateManifest).catch((err: unknown) => {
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
    fetchJson(`maps/${mapName}/density.json`).then(validateMapDensity),
    fetchJson(`maps/${mapName}/callouts.json`).then(validateMapCallouts),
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
  const pending = fetchJson(`teams/${teamId}/maps/${mapName}.json`)
    .then(validateTeamMapBundle)
    .catch((err: unknown) => {
      teamMapCache.delete(key);
      throw err;
    });
  teamMapCache.set(key, pending);
  return pending;
}
