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
  'trapwire',
  'spycam',
  'alarmbot',
  'turret',
  'nanoswarm',
  'trademark',
  'sonic-sensor',
  'barrier-mesh',
  'razorvine',
  'shear',
  'lockdown',
  'stim-beacon',
  'boom-bot',
  'trailblazer',
]);

const RECON_ABILITIES: ReadonlySet<string> = new Set([
  'recon-bolt',
  'shock-bolt',
  'owl-drone',
  'haunt',
  'prowler',
  'stealth-drone',
  'wingman',
  'zero-point',
  'dizzy',
]);

const SMOKE_ABILITIES: ReadonlySet<string> = new Set([
  'stars',
  'dark-cover',
  'sky-smoke',
  'cloudburst',
  'poison-cloud',
  'cyber-cage',
  'cove',
  'ruse',
]);

const STALL_ABILITIES: ReadonlySet<string> = new Set([
  'slow-orb',
  'gravnet',
  'mosh-pit',
  'snake-bite',
  'hot-hands',
  'incendiary',
  'paint-shells',
  'aftershock',
  'meddle',
  'barrier-orb',
]);

const FLASH_ABILITIES: ReadonlySet<string> = new Set([
  'curveball',
  'arc-rose',
  'flash-drive',
  'relay-bolt',
  'nova-pulse',
  'seize',
  'gravity-well',
  'guided-salvo',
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
