import { useEffect, useRef, useState } from 'react';

export interface TimeSliderProps {
  readonly tMin: number;
  readonly tMax: number;
  readonly onChange: (nextMin: number, nextMax: number) => void;
}

export function TimeSlider({ tMin, tMax, onChange }: TimeSliderProps) {
  const [playing, setPlaying] = useState(false);
  const onChangeRef = useRef(onChange);
  const tMaxRef = useRef(tMax);

  useEffect(() => {
    onChangeRef.current = onChange;
  }, [onChange]);

  useEffect(() => {
    tMaxRef.current = tMax;
  }, [tMax]);

  useEffect(() => {
    if (!playing) return;
    const timer = window.setInterval(() => {
      const nextMax = tMaxRef.current >= 100 ? 10 : tMaxRef.current + 10;
      onChangeRef.current(0, nextMax);
      if (nextMax >= 100) {
        setPlaying(false);
      }
    }, 750);
    return () => {
      window.clearInterval(timer);
    };
  }, [playing]);

  const handlePlayToggle = (): void => {
    if (playing) {
      setPlaying(false);
      return;
    }
    if (tMax >= 100 || tMin > 0) {
      onChange(0, 10);
    }
    setPlaying(true);
  };

  const handleMinChange = (raw: number): void => {
    setPlaying(false);
    const clamped = Math.max(0, Math.min(100, raw));
    onChange(Math.min(clamped, tMax), tMax);
  };

  const handleMaxChange = (raw: number): void => {
    setPlaying(false);
    const clamped = Math.max(0, Math.min(100, raw));
    onChange(tMin, Math.max(clamped, tMin));
  };

  return (
    <div className="time-slider">
      <div className="time-slider-header">
        <span className="time-readout">
          {tMin}s to {tMax}s {tMin === 0 ? '(incl. freeze)' : ''}
        </span>
        <button
          type="button"
          className="btn-small"
          onClick={handlePlayToggle}
          aria-pressed={playing}
        >
          {playing ? 'Pause' : 'Play'}
        </button>
      </div>

      <div className="slider-row">
        <label className="slider-label" htmlFor="time-min-range">
          Start
        </label>
        <input
          id="time-min-range"
          type="range"
          min={0}
          max={100}
          step={10}
          value={tMin}
          onChange={(e) => handleMinChange(Number(e.target.value))}
        />
        <span className="slider-val">{tMin}s</span>
      </div>

      <div className="slider-row">
        <label className="slider-label" htmlFor="time-max-range">
          End
        </label>
        <input
          id="time-max-range"
          type="range"
          min={0}
          max={100}
          step={10}
          value={tMax}
          onChange={(e) => handleMaxChange(Number(e.target.value))}
        />
        <span className="slider-val">{tMax}s</span>
      </div>
    </div>
  );
}
