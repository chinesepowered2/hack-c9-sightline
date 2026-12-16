import type { AbilityGroup } from './types';

export const ABILITY_GROUP_ORDER: readonly AbilityGroup[] = [
  'sentinel',
  'recon',
  'smokes',
  'stalls',
  'flashes',
  'other',
];

export const ABILITY_GROUP_LABELS: Readonly<Record<AbilityGroup, string>> = {
  sentinel: 'Sentinel',
  recon: 'Recon',
  smokes: 'Smokes',
  stalls: 'Stalls',
  flashes: 'Flashes',
  other: 'Other',
};

const SENTINEL_ABILITIES: ReadonlySet<string> = new Set([
  'alarmbot',
  'turret',
  'lockdown',
  'trapwire',
  'cyber-cage',
  'trademark',
  'sonic-sensor',
  'barrier-mesh',
  'gravnet',
  'annihilation',
  'razorvine',
  'shear',
  'arc-rose',
  'steel-garden',
  'chokehold',
  'interceptor',
]);

const RECON_ABILITIES: ReadonlySet<string> = new Set([
  'recon-bolt',
  'owl-drone',
  'haunt',
  'prowler',
  'wingman',
  'spycam',
  'stealth-drone',
  'seekers',
  'neural-theft',
  'thrash',
  'trailblazer',
  'zero-point',
]);

const SMOKE_ABILITIES: ReadonlySet<string> = new Set([
  'stars',
  'dark-cover',
  'sky-smoke',
  'cloudburst',
  'poison-cloud',
  'nebula-dissipate',
  "viper's-pit",
  'toxic-screen',
  'cove',
  'ruse',
  'blaze',
  'fast-lane',
  'cascade',
  'high-tide',
  'contingency',
  'waveform',
]);

const STALL_ABILITIES: ReadonlySet<string> = new Set([
  'slow-orb',
  'barrier-orb',
  'seize',
  'nightfall',
  'meddle',
  'fault-line',
  'nova-pulse',
  'gravity-well',
  'relay-bolt',
  'special-delivery',
  'undercut',
  'saturate',
  'm-pulse',
  'bassquake',
  'storm-surge',
  'mosh-pit',
  'snake-bite',
  'hot-hands',
  'incendiary',
  'paint-shells',
  'aftershock',
  'nanoswarm',
  'frag-ment',
  'shock-bolt',
  'guided-salvo',
  'boom-bot',
  "hunter's-fury",
  'showstopper',
  'rolling-thunder',
  'orbital-strike',
  'armageddon',
  'null-cmd',
]);

const FLASH_ABILITIES: ReadonlySet<string> = new Set([
  'curveball',
  'dizzy',
  'flash-drive',
  'flashpoint',
  'guiding-light',
  'paranoia',
  'leer',
  'blindside',
]);

export function getAbilityGroup(ability: string): AbilityGroup {
  const key = ability.trim().toLowerCase();
  if (SENTINEL_ABILITIES.has(key)) return 'sentinel';
  if (RECON_ABILITIES.has(key)) return 'recon';
  if (SMOKE_ABILITIES.has(key)) return 'smokes';
  if (STALL_ABILITIES.has(key)) return 'stalls';
  if (FLASH_ABILITIES.has(key)) return 'flashes';
  return 'other';
}

export function isAbilityGroup(value: string): value is AbilityGroup {
  return (
    value === 'sentinel' ||
    value === 'recon' ||
    value === 'smokes' ||
    value === 'stalls' ||
    value === 'flashes' ||
    value === 'other'
  );
}

export function formatAbilityLabel(ability: string): string {
  return ability
    .split('-')
    .map((part) => (part.length > 0 ? part[0]!.toUpperCase() + part.slice(1) : part))
    .join(' ');
}
