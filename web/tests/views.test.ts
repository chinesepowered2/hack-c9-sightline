import { describe, expect, it } from 'vitest';
import {
  buildReportPages,
  classifyEntropy,
  filterAndSortCounterCards,
  formatOpHeadline,
  groupCounterCardsByMap,
  parseCounterCardDetails,
  selectDefaultReportMaps,
} from '../src/data/analysis';
import type { CounterCard, Manifest, OpWindowStat } from '../src/data/types';
import {
  SchemaError,
  validateOpMapProfile,
  validateTeamCounterPlan,
  validateTeamPistolProfile,
  validateTeamSelfScout,
} from '../src/data/validators';
import {
  decodeAppUrlState,
  encodeAppUrlState,
  getDefaultAppUrlState,
  type AppUrlState,
} from '../src/state/urlState';
import { SYNTHETIC_MANIFEST } from './fixtures/synthetic';

describe('Op Profiler headline template', () => {
  it('emits the deterministic headline when top cluster has support >= 60% and n >= 10', () => {
    const win: OpWindowStat = {
      window: '0-20',
      n_stretches: 15,
      n_rounds: 14,
      n_matches: 4,
      mean_hold_s: 8.4,
      op_kills: 6,
      died_holding: 3,
      aggressive_count: 11,
      passive_count: 4,
      low_sample: false,
      callouts: [
        {
          cx: 100,
          cy: 200,
          callout: 'A site',
          n_stretches: 14,
          n_rounds: 11,
          n_matches: 4,
          share: 0.8,
          mean_hold_s: 9.1,
          op_kills: 5,
          died_holding: 2,
          aggression: 'aggressive_forward',
          top_holder: 'PlayerOp',
          top_agent: 'jett',
          low_sample: false,
        },
      ],
      clusters: [
        {
          cx: 100,
          cy: 200,
          callout: 'A site',
          n_stretches: 12,
          n_rounds: 11,
          n_matches: 4,
          share: 0.8,
          mean_hold_s: 9.1,
          op_kills: 5,
          died_holding: 2,
          aggression: 'aggressive_forward',
          top_holder: 'PlayerOp',
          top_agent: 'jett',
          low_sample: false,
        },
        {
          cx: -100,
          cy: 200,
          callout: 'Mid',
          n_stretches: 4,
          n_rounds: 4,
          n_matches: 2,
          share: 0.2,
          mean_hold_s: 6.2,
          op_kills: 1,
          died_holding: 1,
          aggression: 'passive_deep',
          top_holder: 'PlayerOp',
          top_agent: 'jett',
          low_sample: true,
        },
      ],
    };

    expect(formatOpHeadline('FlyQuest Red', win)).toBe(
      "FlyQuest Red's Operator is at A site in 80% of defensive rounds in the first 20 s (n=14 rounds)",
    );
  });

  it('falls back to no dominant tendency below 60% support or below n=10 rounds', () => {
    const lowShare: OpWindowStat = {
      window: '0-20',
      n_stretches: 15,
      n_rounds: 15,
      n_matches: 3,
      mean_hold_s: 5.0,
      op_kills: 2,
      died_holding: 2,
      aggressive_count: 5,
      passive_count: 10,
      low_sample: false,
      callouts: [
        {
          cx: 0,
          cy: 0,
          callout: 'Mid',
          n_stretches: 8,
          n_rounds: 8,
          n_matches: 3,
          share: 0.59,
          mean_hold_s: 5.0,
          op_kills: 2,
          died_holding: 2,
          aggression: 'passive_deep',
          top_holder: 'PlayerOp',
          top_agent: 'chamber',
          low_sample: false,
        },
      ],
      clusters: [
        {
          cx: 0,
          cy: 0,
          callout: 'Mid',
          n_stretches: 8,
          n_rounds: 8,
          n_matches: 3,
          share: 0.59,
          mean_hold_s: 5.0,
          op_kills: 2,
          died_holding: 2,
          aggression: 'passive_deep',
          top_holder: 'PlayerOp',
          top_agent: 'chamber',
          low_sample: false,
        },
      ],
    };
    expect(formatOpHeadline('FlyQuest Red', lowShare)).toBe(
      'no dominant early window tendency (n=15 rounds)',
    );

    const lowN: OpWindowStat = {
      ...lowShare,
      n_rounds: 9,
      clusters: [{ ...lowShare.clusters[0]!, share: 0.78 }],
      callouts: [{ ...lowShare.callouts[0]!, share: 0.78 }],
    };
    expect(formatOpHeadline('FlyQuest Red', lowN)).toBe('no dominant early window tendency (n=9 rounds)');
    expect(formatOpHeadline('FlyQuest Red', undefined)).toBe('no dominant early window tendency (n=0 rounds)');
  });
});

describe('Self-scout entropy label boundaries', () => {
  it('classifies normalized entropy across exact boundaries', () => {
    expect(classifyEntropy(null).label).toBe('insufficient data');
    expect(classifyEntropy(0).label).toBe('readable');
    expect(classifyEntropy(0.349).label).toBe('readable');
    expect(classifyEntropy(0.35).label).toBe('mixed');
    expect(classifyEntropy(0.699).label).toBe('mixed');
    expect(classifyEntropy(0.7).label).toBe('varied');
    expect(classifyEntropy(1.0).label).toBe('varied');
  });
});

describe('Report page-split and default map selection', () => {
  it('selects top 3 most-played maps by default and assigns page breaks after page 1', () => {
    const manifestWithFourMaps: Manifest = {
      ...SYNTHETIC_MANIFEST,
      maps: {
        haven: { bounds: SYNTHETIC_MANIFEST.maps['haven']!.bounds, width_bins: 48, density_bins: 64, n_rounds: 120, n_matches: 6 },
        bind: { bounds: SYNTHETIC_MANIFEST.maps['haven']!.bounds, width_bins: 48, density_bins: 64, n_rounds: 90, n_matches: 4 },
        pearl: { bounds: SYNTHETIC_MANIFEST.maps['haven']!.bounds, width_bins: 48, density_bins: 64, n_rounds: 40, n_matches: 2 },
        lotus: { bounds: SYNTHETIC_MANIFEST.maps['haven']!.bounds, width_bins: 48, density_bins: 64, n_rounds: 15, n_matches: 1 },
      },
      teams: [
        {
          team_id: '52324',
          name: 'FlyQuest Red',
          seasons: ['2026'],
          n_matches: 10,
          n_rounds: 200,
          maps: ['lotus', 'pearl', 'bind', 'haven'],
          map_rounds: { lotus: 80, pearl: 50, bind: 40, haven: 30 },
        },
      ],
    };

    const team = manifestWithFourMaps.teams[0]!;
    const defaults = selectDefaultReportMaps(team, 3);
    expect(defaults).toEqual(['lotus', 'pearl', 'bind']);

    const pages = buildReportPages(['haven', 'bind', 'haven', 'pearl']);
    expect(pages).toEqual([
      { map: 'haven', pageNumber: 1, totalPages: 3, pageBreakBefore: false },
      { map: 'bind', pageNumber: 2, totalPages: 3, pageBreakBefore: true },
      { map: 'pearl', pageNumber: 3, totalPages: 3, pageBreakBefore: true },
    ]);
  });
});

describe('Counter card filtering, sorting, and grouping', () => {
  const sampleCards: readonly CounterCard[] = [
    {
      id: 'c1',
      kind: 'trap_setup',
      map: 'pearl',
      side: 'defender',
      title: 'Clear B site turret (70%)',
      text: 'Clear B site turret (70%: 14/20 defender rounds); utility answer: Sova Shock Bolt.',
      support: 0.7,
      numerator: 14,
      denominator: 20,
      n_matches: 3,
      patches: ['12.11'],
      callout: 'B site',
      low_sample: false,
    },
    {
      id: 'c2',
      kind: 'trap_setup',
      map: 'haven',
      side: 'defender',
      title: 'Clear Mid alarmbot (92%)',
      text: 'Clear Mid alarmbot (92%: 11/12 defender rounds); utility answer: Raze Paint Shells.',
      support: 0.917,
      numerator: 11,
      denominator: 12,
      n_matches: 2,
      patches: ['12.11'],
      callout: 'Mid',
      low_sample: false,
    },
    {
      id: 'c3',
      kind: 'op_setup_window',
      map: 'haven',
      side: 'defender',
      title: 'Op early A long (55%)',
      text: 'Below floor card.',
      support: 0.55,
      numerator: 11,
      denominator: 20,
      n_matches: 2,
      patches: ['12.11'],
      callout: 'A long',
      low_sample: false,
    },
  ];

  it('enforces >= 60% floor, filters by map, sorts by support desc, and parses suggested answer', () => {
    const allFiltered = filterAndSortCounterCards(sampleCards, {
      map: 'all',
      minSupport: 0.4,
      minRounds: 10,
    });
    expect(allFiltered.map((c) => c.id)).toEqual(['c2', 'c1']);

    const havenOnly = filterAndSortCounterCards(sampleCards, {
      map: 'haven',
      minSupport: 0.8,
      minRounds: 10,
    });
    expect(havenOnly.map((c) => c.id)).toEqual(['c2']);

    const grouped = groupCounterCardsByMap(allFiltered);
    expect(grouped.map((g) => g.map)).toEqual(['haven', 'pearl']);

    const parsed = parseCounterCardDetails(sampleCards[1]!);
    expect(parsed.conditionText).toContain('Clear Mid alarmbot');
    expect(parsed.suggestedAnswer).toContain('Raze Paint Shells');
  });

  it('parses op and pistol templates into condition and actionable answer', () => {
    const base: CounterCard = {
      id: 'op1',
      kind: 'op_setup_window',
      map: 'lotus',
      side: 'defender',
      title: 'Deny B site Op in 0-20 s (92%)',
      text:
        'Their Op (Zellsis on vyse) holds B site in 92% of 0-20 s rounds ' +
        '(11/12 rounds, 24/35 stretches, passive deep): smoke B site or wait out the timing.',
      support: 0.917,
      numerator: 11,
      denominator: 12,
      n_matches: 7,
      patches: ['10.01'],
      callout: 'B site',
      low_sample: false,
    };
    const plain = parseCounterCardDetails(base);
    expect(plain.conditionText).toContain('11/12 rounds');
    expect(plain.suggestedAnswer).toBe('smoke B site or wait out the timing.');

    const rotating: CounterCard = {
      ...base,
      text:
        'Their Op (Zellsis on vyse) holds B site in 67% of 0-20 s rounds ' +
        '(12/18 rounds, 14/20 stretches, passive deep): smoke B site or wait out the timing; ' +
        'then shifts to Mid (67% of 15 rounds in 20-40 s).',
    };
    const rot = parseCounterCardDetails(rotating);
    expect(rot.suggestedAnswer).toBe('smoke B site or wait out the timing');
    expect(rot.conditionText).toContain('then shifts to Mid (67% of 15 rounds in 20-40 s).');

    const pistol: CounterCard = {
      ...base,
      id: 'p1',
      kind: 'pistol_pattern',
      text:
        'On lotus defender pistol, they convert 64% of rounds (9/14 rounds): ' +
        'default slower and clear retake utility.',
    };
    const p = parseCounterCardDetails(pistol);
    expect(p.suggestedAnswer).toBe('default slower and clear retake utility.');
    expect(p.conditionText).toContain('9/14 rounds');
  });
});

describe('Counter card round and low-sample gates', () => {
  const gateCard: CounterCard = {
    id: 'g1',
    kind: 'trap_setup',
    map: 'haven',
    side: 'defender',
    title: 'Tiny sample turret (80%)',
    text: 'Clear Mid turret (80%: 2/3 defender rounds); utility answer: Sova Shock Bolt.',
    support: 0.8,
    numerator: 2,
    denominator: 3,
    n_matches: 1,
    patches: ['12.11'],
    callout: 'Mid',
    low_sample: false,
  };

  it('filters out support 0.8 with denominator 3 under a 10-round gate', () => {
    const kept = filterAndSortCounterCards([gateCard], { map: 'all', minSupport: 0.6, minRounds: 10 });
    expect(kept).toHaveLength(0);
  });

  it('filters out low_sample cards even with high support and rounds', () => {
    const flagged: CounterCard = { ...gateCard, id: 'g2', support: 0.9, numerator: 18, denominator: 20, low_sample: true };
    const kept = filterAndSortCounterCards([flagged], { map: 'all', minSupport: 0.6, minRounds: 10 });
    expect(kept).toHaveLength(0);
  });

  it('honors a stricter plan min_support over the requested slider value', () => {
    const okCard: CounterCard = { ...gateCard, id: 'g3', support: 0.8, numerator: 16, denominator: 20 };
    const kept = filterAndSortCounterCards([okCard], {
      map: 'all',
      minSupport: 0.6,
      minRounds: 10,
      planMinSupport: 0.9,
    });
    expect(kept).toHaveLength(0);
    const keptDefault = filterAndSortCounterCards([okCard], { map: 'all', minSupport: 0.6, minRounds: 10 });
    expect(keptDefault.map((c) => c.id)).toEqual(['g3']);
  });
});

describe('Deep-link URL codec for all views', () => {
  it('omits defaults and roundtrips view-specific parameters across all views', () => {
    const defaults = getDefaultAppUrlState(SYNTHETIC_MANIFEST);
    expect(encodeAppUrlState(defaults, defaults)).toBe('');
    expect(decodeAppUrlState('', defaults)).toEqual(defaults);

    const custom: AppUrlState = {
      view: 'report',
      filters: {
        ...defaults.filters,
        teamId: '100',
        map: 'pearl',
        layer: 'cast',
        tMax: 20,
      },
      opWindow: '20-40',
      counterMap: 'haven',
      counterMinSupport: 0.75,
      reportMaps: ['haven', 'pearl'],
      reportPageSize: 'letter',
      selfScoutTeamId: '79',
      selfScoutSide: 'attacker',
    };

    const encoded = encodeAppUrlState(custom, defaults);
    expect(encoded).toContain('view=report');
    expect(encoded).toContain('opWin=20-40');
    expect(encoded).toContain('cMinSup=75');
    expect(encoded).toContain('rPage=letter');
    expect(encoded).toContain('ssTeam=79');

    const decoded = decodeAppUrlState(`?${encoded}`, defaults);
    expect(decoded).toEqual(custom);
  });

  it('normalizes invalid view and clamps counter min support to >= 0.60', () => {
    const defaults = getDefaultAppUrlState(SYNTHETIC_MANIFEST);
    const decoded = decodeAppUrlState('?view=unknown&opWin=99&cMinSup=30&rPage=tabloid&ssTeam=999', defaults);
    expect(decoded.view).toBe('atlas');
    expect(decoded.opWindow).toBe('0-20');
    expect(decoded.counterMinSupport).toBe(0.6);
    expect(decoded.reportPageSize).toBe('a4');
    expect(decoded.selfScoutTeamId).toBe(defaults.selfScoutTeamId);
  });
});

describe('Additional schema validators', () => {
  it('validates op, pistol, counter, and selfscout payloads and rejects malformed records', () => {
    const op = validateOpMapProfile({
      team_id: '52324',
      team_name: 'FlyQuest Red',
      map: 'haven',
      width_bins: 48,
      bounds: { min_x: -100, max_x: 100, min_y: -100, max_y: 100 },
      raw_stretches: 2,
      merged_stretches: 2,
      buy_rates: [],
      player_buy_rates: [],
      holders: [],
      windows: [],
      handoffs: [],
    });
    expect(op.map).toBe('haven');

    const pistol = validateTeamPistolProfile({
      team_id: '52324',
      team_name: 'FlyQuest Red',
      maps: {},
    });
    expect(pistol.team_id).toBe('52324');

    const counter = validateTeamCounterPlan({
      team_id: '52324',
      team_name: 'FlyQuest Red',
      min_support: 0.6,
      min_rounds: 10,
      cards: [],
    });
    expect(counter.min_support).toBe(0.6);

    const selfscout = validateTeamSelfScout({
      team_id: '3429',
      team_name: 'Cloud9 GC',
      seasons: ['2026'],
      maps: {},
    });
    expect(selfscout.seasons).toEqual(['2026']);

    expect(() => validateOpMapProfile({ team_id: 123 })).toThrow(SchemaError);
  });

  it('enforces counter card kind union and ratio invariants', () => {
    const rawCard = {
      id: 'k1',
      kind: 'trap_setup',
      map: 'haven',
      side: 'defender',
      title: 'Clear Mid alarmbot (92%)',
      text: 'Clear Mid alarmbot (92%: 11/12 defender rounds); utility answer: Raze Paint Shells.',
      support: 0.917,
      numerator: 11,
      denominator: 12,
      n_matches: 2,
      patches: ['12.11'],
      callout: 'Mid',
      low_sample: false,
    };
    const rawPlan = {
      team_id: '52324',
      team_name: 'FlyQuest Red',
      min_support: 0.6,
      min_rounds: 10,
      cards: [rawCard],
    };
    expect(validateTeamCounterPlan(rawPlan).cards[0]?.kind).toBe('trap_setup');

    expect(() =>
      validateTeamCounterPlan({ ...rawPlan, cards: [{ ...rawCard, kind: 'op_early' }] }),
    ).toThrow(SchemaError);
    expect(() =>
      validateTeamCounterPlan({ ...rawPlan, cards: [{ ...rawCard, support: 1.2 }] }),
    ).toThrow(SchemaError);
    expect(() =>
      validateTeamCounterPlan({ ...rawPlan, cards: [{ ...rawCard, support: -0.1 }] }),
    ).toThrow(SchemaError);
    expect(() =>
      validateTeamCounterPlan({ ...rawPlan, cards: [{ ...rawCard, numerator: 13 }] }),
    ).toThrow(SchemaError);
    expect(() =>
      validateTeamCounterPlan({ ...rawPlan, cards: [{ ...rawCard, denominator: -1 }] }),
    ).toThrow(SchemaError);
    expect(() =>
      validateTeamCounterPlan({ ...rawPlan, cards: [{ ...rawCard, denominator: 2.5 }] }),
    ).toThrow(SchemaError);
    expect(() => validateTeamCounterPlan({ ...rawPlan, min_rounds: 1.5 })).toThrow(SchemaError);
  });
});

describe('app URL hardening', () => {
  it('validates counterMap, reportMaps and selfScoutTeamId against the manifest', () => {
    const manifest = {
      ...SYNTHETIC_MANIFEST,
      files: [...SYNTHETIC_MANIFEST.files, 'selfscout/900.json.gz'],
    };
    const defaults = getDefaultAppUrlState(SYNTHETIC_MANIFEST);

    const good = decodeAppUrlState('?cMap=pearl&rMaps=haven,pearl&ssTeam=900', defaults, manifest);
    expect(good.counterMap).toBe('pearl');
    expect(good.reportMaps).toEqual(['haven', 'pearl']);
    expect(good.selfScoutTeamId).toBe('900');

    const bad = decodeAppUrlState(
      `?cMap=${encodeURIComponent('../x')}&rMaps=haven,${encodeURIComponent('../y')}&ssTeam=52324`,
      defaults,
      manifest,
    );
    expect(bad.counterMap).toBe(defaults.counterMap);
    expect(bad.reportMaps).toEqual(defaults.reportMaps);
    expect(bad.selfScoutTeamId).toBe(defaults.selfScoutTeamId);
  });

  it('keeps cMap=all and falls back for unknown map ids', () => {
    const defaults = getDefaultAppUrlState(SYNTHETIC_MANIFEST);
    expect(decodeAppUrlState('?cMap=all', defaults, SYNTHETIC_MANIFEST).counterMap).toBe('all');
    expect(decodeAppUrlState('?cMap=nope', defaults, SYNTHETIC_MANIFEST).counterMap).toBe('all');
    expect(decodeAppUrlState('?rMaps=haven,nope', defaults, SYNTHETIC_MANIFEST).reportMaps).toEqual(
      defaults.reportMaps,
    );
  });
});

