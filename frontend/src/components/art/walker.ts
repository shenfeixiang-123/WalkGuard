// The walking figure from the illustrations, as an SVG string (feet at the bottom centre).
const FIGURE = `<g transform="translate(0,0) scale(1,1)"><path d="M0 -22 L-7 -1" stroke="#2A3480" stroke-width="5.5" stroke-linecap="round"/><path d="M1 -22 L8 -2" stroke="#2A3480" stroke-width="5.5" stroke-linecap="round"/><ellipse cx="-8" cy="0" rx="4.5" ry="2.4" fill="#2D2A3A"/><ellipse cx="9.5" cy="-1" rx="4.5" ry="2.4" fill="#2D2A3A"/><rect x="-15" y="-41" width="9" height="16" rx="3.5" fill="#F5C451"/><rect x="-8" y="-43" width="16" height="23" rx="7" fill="#F2795B"/><path d="M5 -37 L11 -26" stroke="#F2795B" stroke-width="5" stroke-linecap="round"/><circle cx="11.5" cy="-25" r="2.4" fill="#F3C9A5"/><rect x="-2.5" y="-47" width="5" height="5" fill="#F3C9A5"/><circle cx="0" cy="-53" r="8" fill="#F3C9A5"/><path d="M-8 -53 A8 8 0 0 1 8 -55 L8 -57 A8.5 8.5 0 0 0 -8.5 -55 Z" fill="#2D2A3A"/><path d="M-8.5 -54 A8.6 8.6 0 0 1 8.2 -56 C 4 -60, -6 -61, -8.5 -54 Z" fill="#2D2A3A"/><circle cx="-8.5" cy="-53" r="4.5" fill="#2D2A3A"/></g>`

export function walkerSvg(size = 34): string {
  const w = Math.round(size * 0.48)
  return `<svg width="${w}" height="${size}" viewBox="-15 -62 30 66" aria-hidden="true">${FIGURE}</svg>`
}
