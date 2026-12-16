import { useEffect, useRef } from 'react';

export interface AboutModalProps {
  readonly open: boolean;
  readonly onClose: () => void;
  readonly codeVersion: string;
  readonly generatedAt: string;
}

export function AboutModal({ open, onClose, codeVersion, generatedAt }: AboutModalProps) {
  const closeBtnRef = useRef<HTMLButtonElement | null>(null);
  const dialogRef = useRef<HTMLDivElement | null>(null);
  const onCloseRef = useRef(onClose);

  useEffect(() => {
    onCloseRef.current = onClose;
  }, [onClose]);

  useEffect(() => {
    if (!open) return;
    const opener = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    closeBtnRef.current?.focus();
    const onKeyDown = (event: KeyboardEvent): void => {
      if (event.key === 'Escape') {
        onCloseRef.current();
        return;
      }
      if (event.key !== 'Tab') return;
      const dialog = dialogRef.current;
      if (dialog === null) return;
      const focusables = Array.from(
        dialog.querySelectorAll<HTMLElement>(
          'button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])',
        ),
      ).filter((el) => !el.hasAttribute('disabled'));
      const first = focusables[0];
      const last = focusables[focusables.length - 1];
      if (first === undefined || last === undefined) return;
      const active = document.activeElement;
      if (event.shiftKey) {
        if (active === first || !dialog.contains(active)) {
          event.preventDefault();
          last.focus();
        }
      } else if (active === last || !dialog.contains(active)) {
        event.preventDefault();
        first.focus();
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => {
      window.removeEventListener('keydown', onKeyDown);
      opener?.focus();
    };
  }, [open]);

  if (!open) {
    return null;
  }

  return (
    <div
      className="modal-backdrop"
      role="presentation"
      onClick={(event) => {
        if (event.target === event.currentTarget) {
          onClose();
        }
      }}
    >
      <div
        ref={dialogRef}
        className="modal-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby="about-method-title"
      >
        <div className="modal-header">
          <h2 id="about-method-title" className="modal-title">
            About Sightline and Methodology
          </h2>
          <button
            ref={closeBtnRef}
            type="button"
            className="btn-small"
            onClick={onClose}
            aria-label="Close About and method dialog"
          >
            Close
          </button>
        </div>

        <div className="modal-body">
          <section className="method-section">
            <h3>1. Data scope and replay</h3>
            <p>
              Built from official GRID VALORANT live-data feeds and 3D ability kinematics supplements.
              Streams are replayed in sequenceNumber order with reversal events undone, game rollbacks
              dropped, and invalid feed sessions excluded. Teams are joined on numeric team ID, never
              names. VCT Americas 2025 movement is sampled at 1 Hz (Game Changers 2026 is 5 Hz), so
              2025 views are explicitly labeled 2025 season and weighted down by a 0.6 confidence factor.
            </p>
          </section>

          <section className="method-section">
            <h3>2. Utility landing-spot estimator</h3>
            <p>
              Casts join 1:1 with 3D kinematics frames. Placeable utility (trapwires, alarm bots,
              turrets, cameras, walls) intersects the aim ray with the floor plane z=0 capped by max
              placement range. Thrown and arced utility uses a projectile model (g=1500 cm/s^2) with
              launch speeds validated against ability damage events (holdout median error 5.8 m to 9.7 m
              on molly-family abilities). Every estimate carries a confidence score in [0, 1]; bins below
              0.50 mean confidence show a dashed ring.
            </p>
          </section>

          <section className="method-section">
            <h3>3. Operator stretches, aggression, and hand-offs</h3>
            <p>
              Operator and Odin possession is read directly from merged GRID inventory checkpoints.
              Consecutive holding ticks for the same player separated by at most 3 s are merged into
              defense stretches and bucketed into 0-20 s, 20-40 s, and 40 s+ windows. A stretch is
              classified as aggressive_forward when net displacement is at most 1500 cm and its mean
              position is closer to the attacker freeze centroid than the defender freeze centroid;
              otherwise passive_deep. Teammate hand-offs capture same-round stretch pairs with gap at
              most 15 s.
            </p>
          </section>

          <section className="method-section">
            <h3>4. Evidence, counter plan, and self-scout entropy</h3>
            <p>
              Every number displays its denominator (rounds and matches). Default minimum sample is 8
              rounds, adjustable; tendencies below threshold show a Low sample badge instead of hiding
              silently. Counter-plan cards are 100% deterministic rules requiring support at least 60%
              and at least 10 rounds. Self-scout predictability uses normalized Shannon entropy over
              recurring setup cluster shares: readable (&lt; 0.35), mixed (0.35 to 0.69), varied (&gt;= 0.70).
            </p>
          </section>

          <section className="method-section">
            <h3>5. Offline aggregates and attribution</h3>
            <p>
              Only precomputed aggregates (binned grids, counts, cluster centers with support at least 4)
              ship to the browser. No raw event rows, no analytics, no runtime external requests.
              Build version v{codeVersion}, generated {generatedAt.slice(0, 10)}.
            </p>
            <p className="method-attribution">
              Match data is provided by GRID. This project is not endorsed by Riot Games.
            </p>
          </section>
        </div>
      </div>
    </div>
  );
}
