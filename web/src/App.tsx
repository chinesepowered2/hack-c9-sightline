import { useEffect, useMemo, useState } from 'react';
import { AttributionFooter, Topbar, type ViewId } from './components/Topbar';
import { loadManifest } from './data/loaders';
import type { Manifest } from './data/types';
import { getDefaultFilters } from './state/filters';
import { useFilters } from './state/useFilters';
import { Atlas } from './views/Atlas';

interface ShellProps {
  readonly manifest: Manifest;
}

function SightlineShell({ manifest }: ShellProps) {
  const defaults = useMemo(() => getDefaultFilters(manifest), [manifest]);
  const [filters, setFilters, resetFilters] = useFilters(defaults);
  const [activeView, setActiveView] = useState<ViewId>('atlas');

  const summary = `${manifest.counts.teams} teams | ${manifest.counts.maps} maps | v${manifest.code_version}`;

  return (
    <div className="app-shell">
      <Topbar
        activeView={activeView}
        onSelectView={setActiveView}
        datasetSummary={summary}
      />

      {activeView === 'atlas' ? (
        <Atlas
          manifest={manifest}
          filters={filters}
          onChangeFilters={setFilters}
          onResetFilters={resetFilters}
        />
      ) : (
        <main className="placeholder-view">
          <h1>Coming in this build</h1>
          <p>Switch back to Atlas to inspect utility heatmaps and setup fingerprints.</p>
        </main>
      )}

      <AttributionFooter />
    </div>
  );
}

export function App() {
  const [manifest, setManifest] = useState<Manifest | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    loadManifest()
      .then((m) => {
        if (!cancelled) setManifest(m);
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : String(err));
        }
      });
    return () => {
      cancelled = true;
    };
  }, []);

  if (error !== null) {
    return (
      <div className="app-shell">
        <main className="fatal-error" role="alert">
          <h1>Sightline data error</h1>
          <p>Could not load or validate manifest.json from static data directory.</p>
          <pre className="error-detail">{error}</pre>
        </main>
        <AttributionFooter />
      </div>
    );
  }

  if (manifest === null) {
    return (
      <div className="app-shell">
        <main className="loading-screen">
          <p>Loading Sightline scouting manifest...</p>
        </main>
      </div>
    );
  }

  return <SightlineShell manifest={manifest} />;
}
