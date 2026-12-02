// Same maths as backend/app/services/geo.py, for the live map and the demo walk.
export type LatLng = [number, number]

export interface MapRoute {
  id: string
  points: LatLng[]
  active?: boolean
  color?: string
  /** Draw above every other line (e.g. the path already walked). */
  top?: boolean
}

const R = 6_371_000

export function haversine(a: LatLng, b: LatLng): number {
  const toRad = (d: number) => (d * Math.PI) / 180
  const dLat = toRad(b[0] - a[0])
  const dLng = toRad(b[1] - a[1])
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(toRad(a[0])) * Math.cos(toRad(b[0])) * Math.sin(dLng / 2) ** 2
  return 2 * R * Math.asin(Math.sqrt(h))
}

export function pathLength(points: LatLng[]): number {
  let total = 0
  for (let i = 0; i < points.length - 1; i++) total += haversine(points[i], points[i + 1])
  return total
}

export function pointAt(points: LatLng[], distance: number): LatLng {
  if (distance <= 0 || points.length < 2) return points[0]
  let walked = 0
  for (let i = 0; i < points.length - 1; i++) {
    const seg = haversine(points[i], points[i + 1])
    if (walked + seg >= distance && seg > 0) {
      const t = (distance - walked) / seg
      return [points[i][0] + t * (points[i + 1][0] - points[i][0]), points[i][1] + t * (points[i + 1][1] - points[i][1])]
    }
    walked += seg
  }
  return points[points.length - 1]
}

/** Birmingham and the surrounding West Midlands, roughly — is the device location useful for the demo? */
export function inServiceArea([lat, lng]: LatLng): boolean {
  return lat > 52.35 && lat < 52.62 && lng > -2.1 && lng < -1.7
}
