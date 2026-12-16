import type { ViewId } from '../components/Topbar';
import type { Manifest, OpWindowName, SideValue } from '../data/types';
import {
  CLOUD9_GC_TEAM_ID,
  CLOUD9_MAIN_TEAM_ID,
  decodeFilters,
  encodeFilters,
  getDefaultFilters,
  isSafeToken,
  type FilterState,
} from './filters';

export type ReportPageSize = 'a4' | 'letter';

export interface AppUrlState {
  readonly view: ViewId;
  readonly filters: FilterState;
  readonly opWindow: OpWindowName;
  readonly counterMap: string;
  readonly counterMinSupport: number;
  readonly reportMaps: readonly string[];
  readonly reportPageSize: ReportPageSize;
  readonly selfScoutTeamId: string;
  readonly selfScoutSide: SideValue;
}

export function isViewId(value: string): value is ViewId {
  return (
    value === 'atlas' ||
    value === 'op' ||
    value === 'report' ||
    value === 'counter' ||
    value === 'selfscout'
  );
}

export function isOpWindowName(value: string): value is OpWindowName {
  return value === 'freeze' || value === '0-20' || value === '20-40' || value === '40+';
}

export function pickDefaultSelfScoutTeamId(manifest: Manifest): string {
  const hasGc = manifest.teams.some((t) => t.team_id === CLOUD9_GC_TEAM_ID);
  if (hasGc) return CLOUD9_GC_TEAM_ID;
  const hasMain = manifest.teams.some((t) => t.team_id === CLOUD9_MAIN_TEAM_ID);
  if (hasMain) return CLOUD9_MAIN_TEAM_ID;
  return manifest.teams[0]?.team_id ?? '';
}

export function getDefaultAppUrlState(manifest: Manifest): AppUrlState {
  return {
    view: 'atlas',
    filters: getDefaultFilters(manifest),
    opWindow: '0-20',
    counterMap: 'all',
    counterMinSupport: 0.6,
    reportMaps: [],
    reportPageSize: 'a4',
    selfScoutTeamId: pickDefaultSelfScoutTeamId(manifest),
    selfScoutSide: 'defender',
  };
}

function sameList(a: readonly string[], b: readonly string[]): boolean {
  if (a.length !== b.length) return false;
  for (let i = 0; i < a.length; i += 1) {
    if (a[i] !== b[i]) return false;
  }
  return true;
}

export function encodeAppUrlState(state: AppUrlState, defaults: AppUrlState): string {
  const filterEncoded = encodeFilters(state.filters, defaults.filters);
  const params = new URLSearchParams(filterEncoded);

  if (state.view !== defaults.view) {
    params.set('view', state.view);
  }
  if (state.opWindow !== defaults.opWindow) {
    params.set('opWin', state.opWindow);
  }
  if (state.counterMap !== defaults.counterMap) {
    params.set('cMap', state.counterMap);
  }
  if (Math.abs(state.counterMinSupport - defaults.counterMinSupport) > 0.0001) {
    params.set('cMinSup', String(Math.round(state.counterMinSupport * 100)));
  }
  if (!sameList(state.reportMaps, defaults.reportMaps) && state.reportMaps.length > 0) {
    params.set('rMaps', state.reportMaps.join(','));
  }
  if (state.reportPageSize !== defaults.reportPageSize) {
    params.set('rPage', state.reportPageSize);
  }
  if (state.selfScoutTeamId && state.selfScoutTeamId !== defaults.selfScoutTeamId) {
    params.set('ssTeam', state.selfScoutTeamId);
  }
  if (state.selfScoutSide !== defaults.selfScoutSide) {
    params.set('ssSide', state.selfScoutSide);
  }

  return params.toString();
}

export function decodeAppUrlState(
  search: string,
  defaults: AppUrlState,
  manifest?: Manifest,
): AppUrlState {
  const cleaned = search.startsWith('?') ? search.slice(1) : search;
  const params = new URLSearchParams(cleaned);

  const filters = decodeFilters(search, defaults.filters, manifest);

  const viewRaw = params.get('view') ?? '';
  const view: ViewId = isViewId(viewRaw) ? viewRaw : defaults.view;

  const opWinRaw = params.get('opWin') ?? '';
  const opWindow: OpWindowName = isOpWindowName(opWinRaw) ? opWinRaw : defaults.opWindow;

  let counterMap = defaults.counterMap;
  const cMapRaw = params.get('cMap')?.trim() ?? '';
  if (
    cMapRaw === 'all' ||
    (cMapRaw !== '' &&
      isSafeToken(cMapRaw) &&
      (manifest === undefined || manifest.maps[cMapRaw] !== undefined))
  ) {
    counterMap = cMapRaw;
  }

  let counterMinSupport = defaults.counterMinSupport;
  const cMinSupRaw = params.get('cMinSup');
  if (cMinSupRaw !== null) {
    const parsed = Number(cMinSupRaw);
    if (Number.isFinite(parsed)) {
      const ratio = parsed > 1 ? parsed / 100 : parsed;
      counterMinSupport = Math.max(0.6, Math.min(0.95, Math.round(ratio * 100) / 100));
    }
  }

  const rMapsRaw = params.get('rMaps');
  let reportMaps: readonly string[] = defaults.reportMaps;
  if (rMapsRaw !== null && rMapsRaw.trim().length > 0) {
    const tokens = rMapsRaw.split(',').map((s) => s.trim());
    const valid = tokens.filter(
      (s) =>
        s.length > 0 &&
        isSafeToken(s) &&
        (manifest === undefined || manifest.maps[s] !== undefined),
    );
    if (valid.length === tokens.length) {
      reportMaps = Array.from(new Set(valid));
    }
  }

  const rPageRaw = params.get('rPage');
  const reportPageSize: ReportPageSize =
    rPageRaw === 'a4' || rPageRaw === 'letter' ? rPageRaw : defaults.reportPageSize;

  const ssTeamRaw = params.get('ssTeam')?.trim() ?? '';
  let selfScoutTeamId = defaults.selfScoutTeamId;
  if (ssTeamRaw !== '' && isSafeToken(ssTeamRaw)) {
    if (manifest === undefined) {
      if (ssTeamRaw === CLOUD9_MAIN_TEAM_ID || ssTeamRaw === CLOUD9_GC_TEAM_ID) {
        selfScoutTeamId = ssTeamRaw;
      }
    } else if (
      manifest.teams.some((t) => t.team_id === ssTeamRaw) &&
      (manifest.files.includes(`selfscout/${ssTeamRaw}.json.gz`) ||
        manifest.files.includes(`selfscout/${ssTeamRaw}.json`))
    ) {
      selfScoutTeamId = ssTeamRaw;
    }
  }

  const ssSideRaw = params.get('ssSide');
  const selfScoutSide: SideValue =
    ssSideRaw === 'attacker' || ssSideRaw === 'defender' ? ssSideRaw : defaults.selfScoutSide;

  return {
    view,
    filters,
    opWindow,
    counterMap,
    counterMinSupport,
    reportMaps,
    reportPageSize,
    selfScoutTeamId,
    selfScoutSide,
  };
}
