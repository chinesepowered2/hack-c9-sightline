import { useEffect, useMemo, useState } from 'react';
import { AboutModal } from './components/AboutModal';
import { AttributionFooter, Topbar } from './components/Topbar';
import { loadManifest } from './data/loaders';
import type { Manifest } from './data/types';
import { getDefaultAppUrlState } from './state/urlState';
import { useAppUrlState } from './state/useAppUrlState';
import { Atlas } from './views/Atlas';
import { Counter } from './views/Counter';
import { OpProfiler } from './views/OpProfiler';
import { Report } from './views/Report';
import { SelfScout } from './views/SelfScout';

interface ShellProps {
  readonly manifest: Manifest;
}

function SightlineShell({ manifest }: ShellProps) {
  const defaults = useMemo(() => getDefaultAppUrlState(manifest), [manifest]);
  const [urlState, setUrlState, resetFilters] = useAppUrlState(defaults);
  const [aboutOpen, setAboutOpen] = useState<boolean>(false);

  const summary = `${manifest.counts.teams} teams | ${manifest.counts.maps} maps | v${manifest.code_version}`;

  const handleChangeFilters = (
    updater: (prev: typeof urlState.filters) => typeof urlState.filters,
  ): void => {
    setUrlState((prev) => ({
      ...prev,
      filters: updater(prev.filters),
    }));
  };

  return (
    <div className="app-shell">
      <Topbar
        activeView={urlState.view}
        onSelectView={(view) => setUrlState((prev) => ({ ...prev, view }))}
        datasetSummary={summary}
        onOpenAbout={() => setAboutOpen(true)}
      />

      {urlState.view === 'atlas' ? (
        <Atlas
          manifest={manifest}
          filters={urlState.filters}
          onChangeFilters={handleChangeFilters}
          onResetFilters={resetFilters}
        />
      ) : null}

      {urlState.view === 'op' ? (
        <OpProfiler
          manifest={manifest}
          filters={urlState.filters}
          activeWindow={urlState.opWindow}
          onChangeWindow={(opWindow) => setUrlState((prev) => ({ ...prev, opWindow }))}
          onChangeFilters={handleChangeFilters}
        />
      ) : null}

      {urlState.view === 'report' ? (
        <Report
          manifest={manifest}
          filters={urlState.filters}
          selectedMaps={urlState.reportMaps}
          pageSize={urlState.reportPageSize}
          onChangeMaps={(reportMaps) => setUrlState((prev) => ({ ...prev, reportMaps }))}
          onChangePageSize={(reportPageSize) => setUrlState((prev) => ({ ...prev, reportPageSize }))}
          onChangeFilters={handleChangeFilters}
        />
      ) : null}

      {urlState.view === 'counter' ? (
        <Counter
          manifest={manifest}
          filters={urlState.filters}
          selectedMap={urlState.counterMap}
          minSupport={urlState.counterMinSupport}
          onChangeMap={(counterMap) => setUrlState((prev) => ({ ...prev, counterMap }))}
          onChangeMinSupport={(counterMinSupport) =>
            setUrlState((prev) => ({ ...prev, counterMinSupport }))
          }
          onChangeFilters={handleChangeFilters}
        />
      ) : null}

      {urlState.view === 'selfscout' ? (
        <SelfScout
          manifest={manifest}
          filters={urlState.filters}
          selfScoutTeamId={urlState.selfScoutTeamId}
          selfScoutSide={urlState.selfScoutSide}
          onChangeSelfScoutTeam={(selfScoutTeamId) =>
            setUrlState((prev) => ({ ...prev, selfScoutTeamId }))
          }
          onChangeSelfScoutSide={(selfScoutSide) =>
            setUrlState((prev) => ({ ...prev, selfScoutSide }))
          }
          onChangeFilters={handleChangeFilters}
          onResetFilters={resetFilters}
        />
      ) : null}

      <AttributionFooter />

      <AboutModal
        open={aboutOpen}
        onClose={() => setAboutOpen(false)}
        codeVersion={manifest.code_version}
        generatedAt={manifest.generated_at}
      />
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
