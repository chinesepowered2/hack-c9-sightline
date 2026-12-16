import { describe, expect, it } from 'vitest';
import { getAbilityGroup } from '../src/data/abilities';
import type { AbilityGroup } from '../src/data/types';

const EXPORT_ABILITY_GROUPS: Readonly<Record<string, AbilityGroup>> = {
  'aftershock': 'stalls',
  'alarmbot': 'sentinel',
  'annihilation': 'sentinel',
  'arc-rose': 'sentinel',
  'armageddon': 'stalls',
  'barrier-mesh': 'sentinel',
  'barrier-orb': 'stalls',
  'bassquake': 'stalls',
  'blast-pack': 'other',
  'blaze': 'smokes',
  'blindside': 'flashes',
  'boom-bot': 'stalls',
  'cascade': 'smokes',
  'chokehold': 'sentinel',
  'cloudburst': 'smokes',
  'contingency': 'smokes',
  'convergent-paths': 'other',
  'cove': 'smokes',
  'crosscut': 'other',
  'curveball': 'flashes',
  'cyber-cage': 'sentinel',
  'dark-cover': 'smokes',
  'devour': 'other',
  'dimensional-drift': 'other',
  'dizzy': 'flashes',
  'double-tap': 'other',
  'fakeout': 'other',
  'fast-lane': 'smokes',
  'fault-line': 'stalls',
  'flash-drive': 'flashes',
  'flashpoint': 'flashes',
  'frag-ment': 'stalls',
  'from-the-shadows': 'other',
  'gatecrash': 'other',
  'gravity-well': 'stalls',
  'gravnet': 'sentinel',
  'guided-salvo': 'stalls',
  'guiding-light': 'flashes',
  'harmonize': 'other',
  'haunt': 'recon',
  'headhunter': 'other',
  'healing-orb': 'other',
  'high-gear': 'other',
  'high-tide': 'smokes',
  'hot-hands': 'stalls',
  "hunter's-fury": 'stalls',
  'incendiary': 'stalls',
  'interceptor': 'sentinel',
  'kill-contract': 'other',
  'leer': 'flashes',
  'light-speed': 'other',
  'lockdown': 'sentinel',
  'm-pulse': 'stalls',
  'meddle': 'stalls',
  'mosh-pit': 'stalls',
  'nanoswarm': 'stalls',
  'nebula-dissipate': 'smokes',
  'neural-theft': 'recon',
  'nightfall': 'stalls',
  'not-dead-yet': 'other',
  'nova-pulse': 'stalls',
  'null-cmd': 'stalls',
  'orbital-strike': 'stalls',
  'owl-drone': 'recon',
  'paint-shells': 'stalls',
  'paranoia': 'flashes',
  'pick-me-up': 'other',
  'poison-cloud': 'smokes',
  'prowler': 'recon',
  'razorvine': 'sentinel',
  'reckoning': 'other',
  'recon-bolt': 'recon',
  'refract': 'other',
  'regrowth': 'other',
  'relay-bolt': 'stalls',
  'rendezvous': 'other',
  'resurrection': 'other',
  'rolling-thunder': 'stalls',
  'ruse': 'smokes',
  'saturate': 'stalls',
  'seekers': 'recon',
  'seize': 'stalls',
  'shear': 'sentinel',
  'shock-bolt': 'stalls',
  'showstopper': 'stalls',
  'shrouded-step': 'other',
  'sky-smoke': 'smokes',
  'slow-orb': 'stalls',
  'snake-bite': 'stalls',
  'sonic-sensor': 'sentinel',
  'special-delivery': 'stalls',
  'spycam': 'recon',
  'stars': 'smokes',
  'stealth-drone': 'recon',
  'steel-garden': 'sentinel',
  'stim-beacon': 'other',
  'storm-surge': 'stalls',
  'tailwind': 'other',
  'thrash': 'recon',
  'tour-de-force': 'other',
  'toxic-screen': 'smokes',
  'trademark': 'sentinel',
  'trailblazer': 'recon',
  'trapwire': 'sentinel',
  'turret': 'sentinel',
  'undercut': 'stalls',
  'updraft': 'other',
  "viper's-pit": 'smokes',
  'waveform': 'smokes',
  'wingman': 'recon',
  'zero-point': 'recon',
};

describe('ability group classification', () => {
  it('covers every ability id present in the exported team files', () => {
    expect(Object.keys(EXPORT_ABILITY_GROUPS)).toHaveLength(111);
    for (const [id, group] of Object.entries(EXPORT_ABILITY_GROUPS)) {
      expect(getAbilityGroup(id), id).toBe(group);
    }
  });

  it('keeps the reviewed misclassifications fixed', () => {
    expect(getAbilityGroup('shock-bolt')).toBe('stalls');
    expect(getAbilityGroup('guided-salvo')).toBe('stalls');
    expect(getAbilityGroup('seize')).toBe('stalls');
    expect(getAbilityGroup('boom-bot')).toBe('stalls');
    expect(getAbilityGroup('hot-hands')).toBe('stalls');
    expect(getAbilityGroup('dizzy')).toBe('flashes');
    expect(getAbilityGroup('paranoia')).toBe('flashes');
    expect(getAbilityGroup('trailblazer')).toBe('recon');
    expect(getAbilityGroup('stim-beacon')).toBe('other');
  });

  it('normalizes case and keeps unknown abilities selectable as other', () => {
    expect(getAbilityGroup("HUNTER'S-FURY")).toBe('stalls');
    expect(getAbilityGroup('  Recon-Bolt  ')).toBe('recon');
    expect(getAbilityGroup('brand-new-ability')).toBe('other');
  });
});
