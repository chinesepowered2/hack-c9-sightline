import type {
  CounterCard,
  ManifestTeam,
  OpWindowCluster,
  OpWindowStat,
} from './types';

export const COUNTER_SUPPORT_FLOOR = 0.6;
export const OP_HEADLINE_MIN_SUPPORT = 0.6;
export const OP_HEADLINE_MIN_ROUNDS = 10;

export function pickTopWindowCallout(windowStat: OpWindowStat | undefined): OpWindowCluster | null {
  if (windowStat === undefined || windowStat.callouts.length === 0) {
    return null;
  }
  const sorted = [...windowStat.callouts].sort((a, b) => {
    if (b.share !== a.share) return b.share - a.share;
    if (b.n_stretches !== a.n_stretches) return b.n_stretches - a.n_stretches;
    return a.callout.localeCompare(b.callout);
  });
  return sorted[0] ?? null;
}

export function formatOpHeadline(teamName: string, earlyWindow: OpWindowStat | undefined): string {
  const n = earlyWindow?.n_rounds ?? 0;
  const top = pickTopWindowCallout(earlyWindow);
  if (
    top !== null &&
    top.share >= OP_HEADLINE_MIN_SUPPORT &&
    n >= OP_HEADLINE_MIN_ROUNDS &&
    top.n_rounds >= OP_HEADLINE_MIN_ROUNDS
  ) {
    const pct = Math.round(top.share * 100);
    return `${teamName}'s Operator is at ${top.callout} in ${pct}% of defensive rounds in the first 20 s (n=${n} rounds)`;
  }
  return `no dominant early window tendency (n=${n} rounds)`;
}

export type EntropyBand = 'readable' | 'mixed' | 'varied' | 'insufficient';

export interface EntropyClassification {
  readonly band: EntropyBand;
  readonly label: string;
  readonly summary: string;
}

export function classifyEntropy(entropyNorm: number | null): EntropyClassification {
  if (entropyNorm === null || !Number.isFinite(entropyNorm)) {
    return {
      band: 'insufficient',
      label: 'insufficient data',
      summary: 'No recurring early-setup clusters observed on this map and side.',
    };
  }
  if (entropyNorm < 0.35) {
    return {
      band: 'readable',
      label: 'readable',
      summary: 'Low normalized entropy (< 0.35): opponents can anticipate default utility setups.',
    };
  }
  if (entropyNorm < 0.7) {
    return {
      band: 'mixed',
      label: 'mixed',
      summary: 'Moderate normalized entropy (0.35 to 0.69): primary setups exist with some variation.',
    };
  }
  return {
    band: 'varied',
    label: 'varied',
    summary: 'High normalized entropy (>= 0.70): setup choices are well distributed across rounds.',
  };
}

export interface ReportPageDescriptor {
  readonly map: string;
  readonly pageNumber: number;
  readonly totalPages: number;
  readonly pageBreakBefore: boolean;
}

export function sortTeamMapsByPlayCount(team: ManifestTeam): readonly string[] {
  return [...team.maps].sort((a, b) => {
    const aRounds = team.map_rounds[a] ?? 0;
    const bRounds = team.map_rounds[b] ?? 0;
    if (bRounds !== aRounds) return bRounds - aRounds;
    return a.localeCompare(b);
  });
}

export function selectDefaultReportMaps(team: ManifestTeam, maxDefault = 3): readonly string[] {
  const ordered = sortTeamMapsByPlayCount(team);
  return ordered.slice(0, Math.max(1, maxDefault));
}

export function buildReportPages(selectedMaps: readonly string[]): readonly ReportPageDescriptor[] {
  const deduped: string[] = [];
  for (const m of selectedMaps) {
    if (m && !deduped.includes(m)) {
      deduped.push(m);
    }
  }
  const totalPages = deduped.length;
  return deduped.map((map, idx) => ({
    map,
    pageNumber: idx + 1,
    totalPages,
    pageBreakBefore: idx > 0,
  }));
}

export interface CounterFilterOptions {
  readonly map: string;
  readonly minSupport: number;
  readonly minRounds: number;
  readonly planMinSupport?: number;
}

export function sortCounterCards(cards: readonly CounterCard[]): readonly CounterCard[] {
  return [...cards].sort((a, b) => {
    if (b.support !== a.support) return b.support - a.support;
    if (b.denominator !== a.denominator) return b.denominator - a.denominator;
    if (b.numerator !== a.numerator) return b.numerator - a.numerator;
    return a.id.localeCompare(b.id);
  });
}

export function filterAndSortCounterCards(
  cards: readonly CounterCard[],
  options: CounterFilterOptions,
): readonly CounterCard[] {
  const effectiveFloor = Math.max(
    COUNTER_SUPPORT_FLOOR,
    options.planMinSupport ?? COUNTER_SUPPORT_FLOOR,
    options.minSupport,
  );
  const filtered = cards.filter((card) => {
    if (options.map !== 'all' && card.map !== options.map) {
      return false;
    }
    if (card.low_sample || card.denominator < options.minRounds) {
      return false;
    }
    return card.support >= effectiveFloor;
  });
  return sortCounterCards(filtered);
}

export interface CounterMapGroup {
  readonly map: string;
  readonly cards: readonly CounterCard[];
}

export function groupCounterCardsByMap(cards: readonly CounterCard[]): readonly CounterMapGroup[] {
  const byMap = new Map<string, CounterCard[]>();
  for (const card of cards) {
    const bucket = byMap.get(card.map);
    if (bucket !== undefined) {
      bucket.push(card);
    } else {
      byMap.set(card.map, [card]);
    }
  }
  const mapNames = Array.from(byMap.keys()).sort((a, b) => {
    const aTop = byMap.get(a)?.[0]?.support ?? 0;
    const bTop = byMap.get(b)?.[0]?.support ?? 0;
    if (bTop !== aTop) return bTop - aTop;
    return a.localeCompare(b);
  });
  return mapNames.map((map) => ({
    map,
    cards: sortCounterCards(byMap.get(map) ?? []),
  }));
}

export interface ParsedCounterSuggestion {
  readonly conditionText: string;
  readonly suggestedAnswer: string;
}

export function parseCounterCardDetails(card: CounterCard): ParsedCounterSuggestion {
  const adviceIdx = card.text.indexOf('): ');
  if (card.kind === 'op_setup_window' && adviceIdx >= 0) {
    let conditionText = card.text.slice(0, adviceIdx + 1);
    let suggestedAnswer = card.text.slice(adviceIdx + 3).trim();
    const rotIdx = suggestedAnswer.indexOf('; then shifts');
    if (rotIdx >= 0) {
      conditionText = `${conditionText} ${suggestedAnswer.slice(rotIdx + 2)}`;
      suggestedAnswer = suggestedAnswer.slice(0, rotIdx).trim();
    }
    return {
      conditionText,
      suggestedAnswer:
        suggestedAnswer.length > 0
          ? suggestedAnswer
          : `Smoke ${card.callout ?? 'the angle'} or wait out the timing.`,
    };
  }
  if (adviceIdx >= 0) {
    const suggestedAnswer = card.text.slice(adviceIdx + 3).trim();
    if (suggestedAnswer.length > 0) {
      return { conditionText: card.text.slice(0, adviceIdx + 1), suggestedAnswer };
    }
  }
  const splitIdx = card.text.indexOf(';');
  if (splitIdx >= 0) {
    const conditionText = card.text.slice(0, splitIdx).trim();
    const suggestedAnswer = card.text.slice(splitIdx + 1).trim();
    return {
      conditionText,
      suggestedAnswer: suggestedAnswer.length > 0 ? suggestedAnswer : 'Apply utility clear or timing delay.',
    };
  }
  return {
    conditionText: card.text,
    suggestedAnswer:
      card.kind === 'op_setup_window'
        ? `Smoke ${card.callout ?? 'the angle'} or wait out the timing.`
        : 'Pre-clear with utility before committing to the site execute.',
  };
}
