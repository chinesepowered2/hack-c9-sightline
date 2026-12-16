export type ViewId = 'atlas' | 'op' | 'report' | 'counter' | 'selfscout';

export interface ViewTabConfig {
  readonly id: ViewId;
  readonly label: string;
  readonly enabled: boolean;
  readonly placeholderNote: string;
}

export const VIEW_TABS: readonly ViewTabConfig[] = [
  { id: 'atlas', label: 'Atlas', enabled: true, placeholderNote: '' },
  { id: 'op', label: 'Op Profiler', enabled: true, placeholderNote: '' },
  { id: 'report', label: 'Report', enabled: true, placeholderNote: '' },
  { id: 'counter', label: 'Counter', enabled: true, placeholderNote: '' },
  { id: 'selfscout', label: 'Self-scout', enabled: true, placeholderNote: '' },
];

export interface TopbarProps {
  readonly activeView: ViewId;
  readonly onSelectView: (view: ViewId) => void;
  readonly datasetSummary: string;
  readonly onOpenAbout?: () => void;
}

export function Topbar({ activeView, onSelectView, datasetSummary, onOpenAbout }: TopbarProps) {
  const visibleTabs = VIEW_TABS.filter((tab) => tab.enabled);

  return (
    <header className="topbar">
      <div className="topbar-brand">
        <span className="brand-mark" aria-hidden="true" />
        <div className="brand-text">
          <span className="brand-name">Sightline</span>
          <span className="brand-sub">VALORANT Tactical Scouting</span>
        </div>
      </div>

      <nav className="topbar-nav" aria-label="Primary views">
        {visibleTabs.map((tab) => {
          const isActive = tab.id === activeView;
          return (
            <button
              key={tab.id}
              type="button"
              className={isActive ? 'nav-tab nav-tab-active' : 'nav-tab'}
              aria-current={isActive ? 'page' : undefined}
              onClick={() => onSelectView(tab.id)}
            >
              {tab.label}
            </button>
          );
        })}
      </nav>

      <div className="topbar-meta">
        {onOpenAbout !== undefined ? (
          <button type="button" className="btn-small" onClick={onOpenAbout}>
            About &amp; method
          </button>
        ) : null}
        <span className="meta-pill">{datasetSummary}</span>
      </div>
    </header>
  );
}

export function AttributionFooter() {
  return (
    <footer className="app-footer">
      <span>Match data is provided by GRID. This project is not endorsed by Riot Games.</span>
      <span className="footer-sep">|</span>
      <span>Offline static aggregates only, zero external requests.</span>
    </footer>
  );
}
