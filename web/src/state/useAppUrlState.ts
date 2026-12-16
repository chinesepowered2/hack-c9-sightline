import { useCallback, useEffect, useState } from 'react';
import { decodeAppUrlState, encodeAppUrlState, type AppUrlState } from './urlState';

export function useAppUrlState(defaults: AppUrlState): readonly [
  AppUrlState,
  (updater: AppUrlState | ((prev: AppUrlState) => AppUrlState)) => void,
  () => void,
] {
  const [state, setState] = useState<AppUrlState>(() =>
    decodeAppUrlState(window.location.search, defaults),
  );

  const syncUrl = useCallback(
    (next: AppUrlState) => {
      const encoded = encodeAppUrlState(next, defaults);
      const nextUrl = encoded
        ? `${window.location.pathname}?${encoded}${window.location.hash}`
        : `${window.location.pathname}${window.location.hash}`;
      window.history.replaceState(null, '', nextUrl);
    },
    [defaults],
  );

  const updateState = useCallback(
    (updater: AppUrlState | ((prev: AppUrlState) => AppUrlState)) => {
      setState((prev) => {
        const next = typeof updater === 'function' ? updater(prev) : updater;
        syncUrl(next);
        return next;
      });
    },
    [syncUrl],
  );

  const resetFilters = useCallback(() => {
    updateState((prev) => ({
      ...prev,
      filters: defaults.filters,
    }));
  }, [defaults.filters, updateState]);

  useEffect(() => {
    const onPopState = (): void => {
      setState(decodeAppUrlState(window.location.search, defaults));
    };
    window.addEventListener('popstate', onPopState);
    return () => {
      window.removeEventListener('popstate', onPopState);
    };
  }, [defaults]);

  return [state, updateState, resetFilters];
}
