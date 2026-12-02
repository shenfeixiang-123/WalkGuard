import type { LatLng } from '@/utils/geo'

export interface Fix {
  point: LatLng
  accuracy: number
  speed: number | null
}

const toFix = (p: GeolocationPosition): Fix => ({
  point: [p.coords.latitude, p.coords.longitude],
  accuracy: p.coords.accuracy,
  speed: p.coords.speed,
})

/** One position, or null if the browser can't / won't give one in time. */
export function currentPosition(timeoutMs = 6000): Promise<Fix | null> {
  return new Promise((resolve) => {
    if (!('geolocation' in navigator)) return resolve(null)
    navigator.geolocation.getCurrentPosition(
      (p) => resolve(toFix(p)),
      () => resolve(null),
      { enableHighAccuracy: true, timeout: timeoutMs, maximumAge: 30_000 },
    )
  })
}

/** Follow the device; returns a stop function. */
export function watchPosition(onFix: (fix: Fix) => void, onError: () => void): () => void {
  if (!('geolocation' in navigator)) {
    onError()
    return () => {}
  }
  const id = navigator.geolocation.watchPosition((p) => onFix(toFix(p)), onError, {
    enableHighAccuracy: true,
    maximumAge: 5000,
  })
  return () => navigator.geolocation.clearWatch(id)
}
