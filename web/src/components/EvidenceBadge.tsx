export interface EvidenceBadgeProps {
  readonly nRounds: number;
  readonly denomRounds?: number;
  readonly denomLabel?: string;
  readonly nMatches: number;
  readonly minSample: number;
  readonly patches?: readonly string[];
  readonly lowSampleOverride?: boolean;
  readonly label?: string;
}

export function formatPatchRange(patches: readonly string[]): string {
  if (patches.length === 0) return '';
  if (patches.length === 1) return `patch ${patches[0]}`;
  return `patches ${patches[0]} to ${patches[patches.length - 1]}`;
}

export function EvidenceBadge({
  nRounds,
  denomRounds,
  denomLabel,
  nMatches,
  minSample,
  patches = [],
  lowSampleOverride,
  label,
}: EvidenceBadgeProps) {
  const isLow = lowSampleOverride ?? (nRounds < minSample || (denomRounds ?? nRounds) < minSample);
  const patchText = formatPatchRange(patches);
  const matchWord = nMatches === 1 ? 'match' : 'matches';
  const countsText =
    denomRounds !== undefined
      ? `n = ${nRounds}/${denomRounds} ${denomLabel ?? 'rounds'}`
      : `n = ${nRounds} rounds`;

  return (
    <div className="evidence-badge" role="status">
      {label ? <span className="evidence-label">{label}</span> : null}
      <span className="evidence-counts">
        {countsText}, {nMatches} {matchWord}
      </span>
      {patchText ? <span className="evidence-patches">{patchText}</span> : null}
      {isLow ? (
        <span className="badge-low-sample" title={`Below minimum sample threshold (${minSample} rounds)`}>
          Low sample (&lt;{minSample})
        </span>
      ) : null}
    </div>
  );
}
