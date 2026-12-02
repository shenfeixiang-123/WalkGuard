// Illustrated avatar options, shared by UserAvatar and the avatar editor.
// A user's `avatar` is: null → default face (picked from their initial + colour, so existing avatars never change),
// 'face:skin,hair,style' → a face they customised, or 'photo:<user_id>/<token>' → an uploaded photo.

export const SKINS = ['#F3C9A5', '#E8B48F', '#B97A52', '#8A5A3C', '#F6D5BC'] as const
export const HAIRS = ['#2D2A3A', '#6B3F2A', '#B5763E', '#5A4A4A', '#1E1B2E', '#C98B4E'] as const
export const STYLE_COUNT = 4 // 0 short · 1 ponytail · 2 bun · 3 long
export const AVATAR_COLORS = ['#3442B8', '#F2795B', '#7C66D9', '#3E9A77', '#7AA9E6', '#F59A52', '#D6457A', '#1E9E90'] as const

export interface Face {
  skin: number
  hair: number
  style: number
}

export function defaultFace(initial: string, color: string): Face {
  const ch = (initial || '?').toUpperCase()
  let h = 7
  for (const c of ch + color) h = (h * 31 + c.charCodeAt(0)) >>> 0
  return { skin: h % SKINS.length, hair: (h >>> 3) % HAIRS.length, style: ((h >>> 6) & 1) === 1 ? 1 : 0 }
}

export function parseFace(avatar: string | null | undefined): Face | null {
  const m = /^face:(\d),(\d),(\d)$/.exec(avatar ?? '')
  if (!m) return null
  const [skin, hair, style] = [Number(m[1]), Number(m[2]), Number(m[3])]
  if (skin >= SKINS.length || hair >= HAIRS.length || style >= STYLE_COUNT) return null
  return { skin, hair, style }
}

export const faceValue = (f: Face) => `face:${f.skin},${f.hair},${f.style}`

export function photoUrl(avatar: string | null | undefined): string | null {
  return avatar && /^photo:\d+\/[\w-]+$/.test(avatar) ? `/api/avatars/${avatar.slice(6)}` : null
}
