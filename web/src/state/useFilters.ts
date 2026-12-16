import { useCallback, useEffect, useState } from 'react';
import { decodeFilters, encodeFilters, type FilterState } from './filters';

export function useFilters(defaults: FilterState): readonly [
  FilterState,
  (updater: FilterState | ((prev: FilterState) => FilterState)) => void,
  () => void,
] {
  const [filters, setFiltersState] = useState<FilterState>(() =>
    decodeFilters(window.location.search, defaults),
  );

  const syncUrl = useCallback(
    (next: FilterState) => {
      const encoded = encodeFilters(next, defaults);
      const nextUrl = encoded
        ? `${window.location.pathname}?${encoded}${window.location.hash}`
        : `${window.location.pathname}${window.location.hash}`;
      window.history.replaceState(null, '', nextUrl);
    },
    [defaults],
  );

  const setFilters = useCallback(
    (updater: FilterState | ((prev: FilterState) => FilterState)) => {
      setFiltersState((prev) => {
        const next = typeof updater === 'function' ? updater(prev) : updater;
        syncUrl(next);
        return next;
      });
    },
    [syncUrl],
  );

  const resetFilters = useCallback(() => {
    setFiltersState(defaults);
    syncUrl(defaults);
  }, [defaults, syncUrl]);

  useEffect(() => {
    const onPopState = (): void => {
      setFiltersState(decodeFilters(window.location.search, defaults));
    };
    window.addEventListener('popstate', onPopState);
    return () => {
      window.removeEventListener('popstate', onPopState);
    };
  }, [defaults]);

  return [filters, setFilters, resetFilters];
}
