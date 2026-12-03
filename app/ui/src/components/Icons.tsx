/** Small game pieces for the panels, drawn in the board's style: solid
 *  shapes with the same dark outline as the pieces on the board. */

const INK = "#2b241c";

export function CardBack({ size = 18 }: { size?: number }) {
  return (
    <svg viewBox="0 0 16 20" width={size * 0.8} height={size} aria-hidden="true">
      <rect x="1" y="1" width="14" height="18" rx="2" fill="#c98f4e" stroke={INK} strokeWidth="1.5" />
      <path d="M8 5.2 11 7v3.6L8 12.4 5 10.6V7Z" fill="#f3e3bd" />
    </svg>
  );
}

export function DevBack({ size = 18 }: { size?: number }) {
  return (
    <svg viewBox="0 0 16 20" width={size * 0.8} height={size} aria-hidden="true">
      <rect x="1" y="1" width="14" height="18" rx="2" fill="#2f5b4e" stroke={INK} strokeWidth="1.5" />
      <path d="m8 5 1.1 2.6 2.8.2-2.1 1.8.7 2.7L8 10.8l-2.5 1.5.7-2.7-2.1-1.8 2.8-.2Z" fill="#f3e3bd" />
    </svg>
  );
}

export function Knight({ size = 18 }: { size?: number }) {
  return (
    <svg viewBox="0 0 20 20" width={size} height={size} aria-hidden="true">
      <path d="M10 1.5 17 4v5.2c0 4.3-3 7.4-7 9.3-4-1.9-7-5-7-9.3V4Z" fill="#9aa2ab" stroke={INK} strokeWidth="1.5" strokeLinejoin="round" />
      <path d="M10 4.5v11M6 8h8" stroke={INK} strokeWidth="1.6" strokeLinecap="round" />
    </svg>
  );
}

export function Road({ size = 18 }: { size?: number }) {
  return (
    <svg viewBox="0 0 20 20" width={size} height={size} aria-hidden="true">
      <path d="M3.5 15.5 16.5 4.5" stroke={INK} strokeWidth="6.5" strokeLinecap="round" />
      <path d="M3.5 15.5 16.5 4.5" stroke="#c98f4e" strokeWidth="3.5" strokeLinecap="round" />
    </svg>
  );
}

export function House({ fill, size = 20 }: { fill: string; size?: number }) {
  return (
    <svg viewBox="-10 -12 20 22" width={size} height={size} aria-hidden="true">
      <path d="M-8 8.5V-2L0-10l8 8v10.5Z" fill={fill} stroke={INK} strokeWidth="2" strokeLinejoin="round" />
    </svg>
  );
}
