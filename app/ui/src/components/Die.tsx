import { useEffect, useState } from "react";

const SPOTS: Record<number, number[]> = { 1: [4], 2: [2, 6], 3: [2, 4, 6], 4: [0, 2, 6, 8], 5: [0, 2, 4, 6, 8], 6: [0, 2, 3, 5, 6, 8] };

/** ``rolling``: ms to tumble through other faces before showing ``value``. */
export function Die({ value, size = 28, rolling = 0 }: { value: number; size?: number; rolling?: number }) {
  const [face, setFace] = useState(rolling ? 1 + Math.floor(Math.random() * 6) : value);
  useEffect(() => {
    if (!rolling) return setFace(value);
    const flip = setInterval(() => setFace((f) => 1 + ((f + Math.floor(Math.random() * 5)) % 6)), 75);
    const land = setTimeout(() => {
      clearInterval(flip);
      setFace(value);
    }, rolling);
    return () => {
      clearInterval(flip);
      clearTimeout(land);
    };
  }, [value, rolling]);
  return (
    <svg width={size} height={size} viewBox="0 0 28 28" role="img" aria-label={`die showing ${value}`} className="die">
      <rect x="0.5" y="0.5" width="27" height="27" rx="6" fill="#f4efe2" stroke="rgba(0,0,0,.25)" />
      {SPOTS[face].map((k) => (
        <circle key={k} cx={7 + (k % 3) * 7} cy={7 + Math.floor(k / 3) * 7} r="2.4" fill="#23252a" />
      ))}
    </svg>
  );
}
