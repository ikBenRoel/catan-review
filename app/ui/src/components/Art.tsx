/** Resource symbols, drawn here so the page borrows nobody's artwork.
 *  One 24×24 glyph each, filled with currentColor. */

import type { CSSProperties } from "react";
import { RES } from "../format";
import type { Resource } from "../types";

export const GLYPHS: Record<Resource | "DESERT", React.ReactNode> = {
  WOOD: (
    <>
      <path d="M12 1.5 18.5 10H15l4.5 6.5h-5.2V22H9.7v-5.5H4.5L9 10H5.5Z" />
    </>
  ),
  BRICK: (
    <>
      <rect x="2" y="5" width="9.4" height="5.4" rx="1" />
      <rect x="12.6" y="5" width="9.4" height="5.4" rx="1" />
      <rect x="7.3" y="11.6" width="9.4" height="5.4" rx="1" />
      <rect x="2" y="11.6" width="4.1" height="5.4" rx="1" />
      <rect x="17.9" y="11.6" width="4.1" height="5.4" rx="1" />
      <rect x="2" y="18.2" width="20" height="2.6" rx="1" opacity=".55" />
    </>
  ),
  SHEEP: (
    <>
      <path d="M5.5 16.5a3.3 3.3 0 0 1-.2-6.5 4.2 4.2 0 0 1 7.3-2.4 4 4 0 0 1 6 3.2 2.9 2.9 0 0 1-.6 5.7Z" />
      <ellipse cx="19.6" cy="9.4" rx="2.4" ry="3" />
      <rect x="7.4" y="16" width="1.9" height="4.6" rx=".9" />
      <rect x="13.8" y="16" width="1.9" height="4.6" rx=".9" />
    </>
  ),
  WHEAT: (
    <>
      <rect x="11.2" y="7" width="1.6" height="15" rx=".8" />
      <ellipse cx="12" cy="4.6" rx="1.7" ry="3" />
      {[7.4, 11.6, 15.8].map((y) => (
        <g key={y}>
          <ellipse cx="9.4" cy={y} rx="1.6" ry="2.9" transform={`rotate(-32 9.4 ${y})`} />
          <ellipse cx="14.6" cy={y} rx="1.6" ry="2.9" transform={`rotate(32 14.6 ${y})`} />
        </g>
      ))}
    </>
  ),
  ORE: (
    <>
      <path d="M1.5 20.5 8.8 6.5l4.3 7.4 2.8-4.3 6.6 10.9Z" />
      <path d="m8.8 6.5 2.3 4-1.7-.8-1.4 1.6-1.1-1.3Z" fill="#fff" opacity=".8" />
    </>
  ),
  DESERT: (
    <>
      <rect x="10.4" y="4" width="3.2" height="17" rx="1.6" />
      <path d="M6 9.5a1.3 1.3 0 0 1 2.6 0v3h1.8V15H7.3A1.3 1.3 0 0 1 6 13.7ZM18 7.5a1.3 1.3 0 0 0-2.6 0v3h-1.8V13h2.4a2 2 0 0 0 2-2Z" />
    </>
  ),
};

export function ResIcon({ res, size = 16 }: { res: Resource; size?: number }) {
  return (
    <svg viewBox="0 0 24 24" width={size} height={size} fill="currentColor" aria-hidden="true">
      {GLYPHS[res]}
    </svg>
  );
}

/** A small resource card for sentences: colour, symbol, count. */
export function Chip({ res, n }: { res: Resource; n: number }) {
  return (
    <span className="chip" style={{ "--res": RES[res].fill } as CSSProperties} title={`${n} ${RES[res].name}`}>
      <ResIcon res={res} size={13} />
      {n > 1 && <b>{n}</b>}
    </span>
  );
}
