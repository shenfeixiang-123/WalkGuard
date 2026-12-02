// Sunrise / sunset for a place and day (same "Almanac for Computers" method as the backend's sun.py),
// used to switch the appearance automatically.

const ZENITH = 90.833 // official sunrise/sunset: centre of the sun 50′ below the horizon
const rad = (d: number) => (d * Math.PI) / 180
const deg = (r: number) => (r * 180) / Math.PI
const mod = (a: number, n: number) => ((a % n) + n) % n

function dayOfYear(d: Date) {
  return Math.floor((Date.UTC(d.getFullYear(), d.getMonth(), d.getDate()) - Date.UTC(d.getFullYear(), 0, 0)) / 86_400_000)
}

function event(day: Date, lat: number, lng: number, rising: boolean): Date | null {
  const n = dayOfYear(day)
  const lngHour = lng / 15
  const t = n + ((rising ? 6 : 18) - lngHour) / 24
  const m = 0.9856 * t - 3.289
  const l = mod(m + 1.916 * Math.sin(rad(m)) + 0.02 * Math.sin(rad(2 * m)) + 282.634, 360)
  let ra = mod(deg(Math.atan(0.91764 * Math.tan(rad(l)))), 360)
  ra = (ra + Math.floor(l / 90) * 90 - Math.floor(ra / 90) * 90) / 15
  const sinDec = 0.39782 * Math.sin(rad(l))
  const cosDec = Math.cos(Math.asin(sinDec))
  const cosH = (Math.cos(rad(ZENITH)) - sinDec * Math.sin(rad(lat))) / (cosDec * Math.cos(rad(lat)))
  if (cosH < -1 || cosH > 1) return null // polar day / night
  const h = (rising ? 360 - deg(Math.acos(cosH)) : deg(Math.acos(cosH))) / 15
  const ut = mod(h + ra - 0.06571 * t - 6.622 - lngHour, 24)
  return new Date(Date.UTC(day.getFullYear(), day.getMonth(), day.getDate()) + ut * 3_600_000)
}

export function sunTimes(day: Date, lat: number, lng: number) {
  return { sunrise: event(day, lat, lng, true), sunset: event(day, lat, lng, false) }
}

/** Is it dark (before today's sunrise or after today's sunset) at this place right now? */
export function isDarkNow(lat: number, lng: number, now = new Date()): boolean {
  const { sunrise, sunset } = sunTimes(now, lat, lng)
  if (!sunrise || !sunset) return false
  return now < sunrise || now >= sunset
}

/** When the next sunrise or sunset happens (to switch exactly then). */
export function nextSunChange(lat: number, lng: number, now = new Date()): Date | null {
  const today = sunTimes(now, lat, lng)
  const tomorrow = sunTimes(new Date(now.getTime() + 86_400_000), lat, lng)
  return [today.sunrise, today.sunset, tomorrow.sunrise].filter((d): d is Date => !!d && d > now).sort((a, b) => +a - +b)[0] ?? null
}
