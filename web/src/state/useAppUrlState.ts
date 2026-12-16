import { useCallback, useEffect, useRef, useState } from 'react';
import type { Manifest } from '../data/types';
import { decodeAppUrlState, encodeAppUrlState, type AppUrlState } from './urlState';

export function useAppUrlState(defaults: AppUrlState, manifest?: Manifest): readonly [
  AppUrlState,
  (updater: AppUrlState | ((prev: AppUrlState) => AppUrlState)) => void,
  () => void,
] {
  const [state, setState] = useState<AppUrlState>(() =>
    decodeAppUrlState(window.location.search, defaults, manifest),
  );
  const stateRef = useRef<AppUrlState>(state);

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
      const next = typeof updater === 'function' ? updater(stateRef.current) : updater;
      stateRef.current = next;
      setState(next);
      syncUrl(next);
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
      const next = decodeAppUrlState(window.location.search, defaults, manifest);
      stateRef.current = next;
      setState(next);
    };
    window.addEventListener('popstate', onPopState);
    return () => {
      window.removeEventListener('popstate', onPopState);
    };
  }, [defaults, manifest]);

  return [state, updateState, resetFilters];
}