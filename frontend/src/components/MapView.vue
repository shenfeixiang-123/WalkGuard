<script setup lang="ts">
// Vector map (MapLibre GL + OpenFreeMap tiles) in the app's own colours, with route lines,
// crime cells and the illustrated markers. Same props/events as before, so pages didn't change.
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { LngLatBounds, Map as MlMap, Marker, NavigationControl, Popup } from 'maplibre-gl'
import type { GeoJSONSource, MapLayerMouseEvent } from 'maplibre-gl'
import 'maplibre-gl/dist/maplibre-gl.css'
import type { CrimeCell, LightClass, SafetyPoint } from '@/api'
import { useAppStore } from '@/stores/app'
import type { LatLng, MapRoute } from '@/utils/geo'
import { walkerSvg } from '@/components/art/walker'
import { FIRST_LABEL_LAYER, GLOW, LINE, applyTheme, mapStyle, type MapTheme } from '@/components/map/style'

const props = withDefaults(
  defineProps<{
    routes?: MapRoute[]
    origin?: LatLng | null
    dest?: LatLng | null
    me?: LatLng | null
    follow?: boolean
    heat?: CrimeCell[]
    /** Street lighting along the selected route: warm glow where lit, grey dots where dark. */
    glow?: { cls: LightClass; points: LatLng[] }[]
    /** Safety points beside the route (24-hour shops, police, A&E). */
    pois?: SafetyPoint[]
    pickable?: boolean
    height?: string
    label?: string
  }>(),
  { routes: () => [], heat: () => [], glow: () => [], pois: () => [], origin: null, dest: null, me: null, follow: false, height: '260px', label: 'Map' },
)
const emit = defineEmits<{ select: [id: string]; pick: [point: LatLng] }>()

const el = ref<HTMLDivElement | null>(null)
const app = useAppStore()
const { t } = useI18n()

let map: MlMap | null = null
let loaded = false
let fitted = false
let originMarker: Marker | null = null
let destMarker: Marker | null = null
let meMarker: Marker | null = null
let popup: Popup | null = null
let poiMarkers: Marker[] = []
let resizer: ResizeObserver | null = null

const theme = (): MapTheme => (app.theme === 'dark' ? 'dark' : 'light')
const ll = (p: LatLng): [number, number] => [p[1], p[0]] // our [lat, lng] → MapLibre [lng, lat]
const EMPTY = { type: 'FeatureCollection' as const, features: [] }

// ---------------------------------------------------------------- markers
// Coral map pin with a little house for the destination; a ringed dot for the start.
const HOME_PIN =
  '<svg width="34" height="42" viewBox="-17 -38 34 42" aria-hidden="true">' +
  '<path d="M0 4 C0 4 15 -9 15 -20 A15 15 0 0 0 -15 -20 C-15 -9 0 4 0 4 Z" fill="#F2795B"/>' +
  '<path d="M-7 -21 L0 -27 L7 -21 V-14 H-7 Z" fill="#FFFFFF"/></svg>'

function markerEl(kind: 'origin' | 'dest' | 'me'): HTMLElement {
  const box = document.createElement('div')
  box.className = `sw-marker sw-marker--${kind}`
  // Static markup from our own illustration kit (no user data).
  if (kind === 'dest') box.innerHTML = HOME_PIN
  if (kind === 'me') box.innerHTML = `<span class="sw-marker__halo"></span>${walkerSvg(36)}`
  return box
}

function placeMarker(current: Marker | null, kind: 'origin' | 'dest' | 'me', at: LatLng | null): Marker | null {
  if (!map) return current
  if (!at) {
    current?.remove()
    return null
  }
  if (current) return current.setLngLat(ll(at))
  return new Marker({ element: markerEl(kind), anchor: kind === 'origin' ? 'center' : 'bottom' }).setLngLat(ll(at)).addTo(map)
}

// ---------------------------------------------------------------- crime cells
// Yellow → deep red, more opaque as the level rises.
const HEAT = {
  1: { color: '#FACC15', opacity: 0.2 },
  2: { color: '#FB923C', opacity: 0.32 },
  3: { color: '#EF4444', opacity: 0.44 },
  4: { color: '#991B1B', opacity: 0.58 },
} as const

function cellPopup(cell: CrimeCell): HTMLElement {
  // Built with textContent: category names come from an external API.
  const box = document.createElement('div')
  box.className = 'sw-crime-pop'
  const title = document.createElement('strong')
  title.textContent = t('crime.cell', { n: cell.count })
  box.appendChild(title)
  for (const [cat, n] of cell.top) {
    const row = document.createElement('div')
    const key = `crime.categories.${cat.replace(/-/g, '_')}`
    const name = t(key)
    row.textContent = `${name === key ? cat : name} · ${n}`
    box.appendChild(row)
  }
  return box
}

function drawHeat() {
  if (!map || !loaded) return
  popup?.remove()
  const features = props.heat.map((c, i) => ({
    type: 'Feature' as const,
    properties: { i, color: HEAT[c.level].color, opacity: HEAT[c.level].opacity },
    geometry: {
      type: 'Polygon' as const,
      coordinates: [[[c.west, c.south], [c.east, c.south], [c.east, c.north], [c.west, c.north], [c.west, c.south]]],
    },
  }))
  ;(map.getSource('sw-heat') as GeoJSONSource | undefined)?.setData({ type: 'FeatureCollection', features })
}

// ---------------------------------------------------------------- routes
function drawRoutes() {
  if (!map || !loaded) return
  const pal = LINE[theme()]
  const features = props.routes.flatMap((r) => {
    const kind = r.top ? 'top' : r.active ? 'main' : 'alt'
    const color = r.color ?? (r.top ? pal.walked : r.active ? pal.route : pal.alt)
    const geometry = { type: 'LineString' as const, coordinates: r.points.map(ll) }
    const line = { type: 'Feature' as const, properties: { id: r.id, kind, color }, geometry }
    // The selected route gets a soft wide halo underneath.
    return r.active ? [{ ...line, properties: { id: r.id, kind: 'halo', color } }, line] : [line]
  })
  ;(map.getSource('sw-routes') as GeoJSONSource | undefined)?.setData({ type: 'FeatureCollection', features })
}

// ---------------------------------------------------------------- street lighting along the route
function drawGlow() {
  if (!map || !loaded) return
  const features = props.glow
    .filter((g) => g.points.length >= 2 && g.cls !== 'unknown')
    .map((g) => ({
      type: 'Feature' as const,
      properties: { cls: g.cls },
      geometry: { type: 'LineString' as const, coordinates: g.points.map(ll) },
    }))
  ;(map.getSource('sw-glow') as GeoJSONSource | undefined)?.setData({ type: 'FeatureCollection', features })
}

function glowPaint() {
  const g = GLOW[theme()]
  return {
    'line-color': g.color,
    'line-width': g.width,
    'line-blur': g.blur,
    'line-opacity': ['match', ['get', 'cls'], 'lit', g.lit, g.likely] as ['match', ['get', string], string, number, number],
  }
}

// ---------------------------------------------------------------- safety points
// Small flat icons (stroke paths in a 24×24 box) on a coloured disc.
const POI_ICON: Record<SafetyPoint['type'], string> = {
  open24: '<path d="M6 8h12l-1 11H7L6 8Z"/><path d="M9 8a3 3 0 0 1 6 0"/>',
  police: '<path d="M12 3l7 3v5c0 5-3 8-7 10-4-2-7-5-7-10V6l7-3Z"/><path d="M12 9v4M12 16h.01"/>',
  hospital: '<path d="M12 6v12M6 12h12"/>',
  security: '<path d="M12 3l7 3v5c0 5-3 8-7 10-4-2-7-5-7-10V6l7-3Z"/><path d="m9 12 2 2 4-4"/>',
}

function poiEl(p: SafetyPoint): HTMLElement {
  const box = document.createElement('button')
  box.type = 'button'
  box.className = `sw-poi sw-poi--${p.type}`
  box.setAttribute('aria-label', p.name || t(`places.types.${p.type}`))
  // Static icon markup only; the place name (external data) goes in via textContent in the pop-up.
  box.innerHTML = `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${POI_ICON[p.type]}</svg>`
  box.addEventListener('click', (e) => {
    e.stopPropagation()
    if (!map) return
    const content = document.createElement('div')
    content.className = 'sw-crime-pop'
    const title = document.createElement('strong')
    title.textContent = p.name || t(`places.types.${p.type}`)
    const sub = document.createElement('div')
    sub.textContent = [t(`places.types.${p.type}`), p.open_24h ? t('places.open24') : ''].filter(Boolean).join(' · ')
    content.append(title, sub)
    popup?.remove()
    popup = new Popup({ closeButton: false, className: 'sw-crime-popup', maxWidth: '240px', offset: 14 })
      .setLngLat([p.lng, p.lat])
      .setDOMContent(content)
      .addTo(map)
  })
  return box
}

function drawPois() {
  for (const m of poiMarkers) m.remove()
  poiMarkers = []
  if (!map) return
  for (const p of props.pois) {
    if (p.on_map === false) continue
    poiMarkers.push(new Marker({ element: poiEl(p), anchor: 'center' }).setLngLat([p.lng, p.lat]).addTo(map))
  }
}

function drawPins() {
  originMarker = placeMarker(originMarker, 'origin', props.origin)
  destMarker = placeMarker(destMarker, 'dest', props.dest)
}

function drawMe() {
  meMarker = placeMarker(meMarker, 'me', props.me)
  if (map && props.me && props.follow) map.easeTo({ center: ll(props.me), duration: 600 })
}

function fit(animate = fitted) {
  if (!map) return
  const all: LatLng[] = props.routes.flatMap((r) => r.points)
  if (props.origin) all.push(props.origin)
  if (props.dest) all.push(props.dest)
  if (props.me) all.push(props.me)
  if (all.length >= 2) {
    const bounds = new LngLatBounds(ll(all[0]), ll(all[0]))
    for (const p of all) bounds.extend(ll(p))
    map.fitBounds(bounds, { padding: 36, maxZoom: 17, duration: animate ? 500 : 0 })
    fitted = true
  } else if (all.length === 1) {
    map.jumpTo({ center: ll(all[0]), zoom: 15 })
  }
}

// ---------------------------------------------------------------- overlays (added once the style is ready)
function addOverlays() {
  if (!map) return
  map.addSource('sw-heat', { type: 'geojson', data: EMPTY })
  map.addSource('sw-routes', { type: 'geojson', data: EMPTY })
  map.addSource('sw-glow', { type: 'geojson', data: EMPTY })
  map.addLayer(
    {
      id: 'sw-heat-fill',
      type: 'fill',
      source: 'sw-heat',
      paint: { 'fill-color': ['get', 'color'], 'fill-opacity': ['get', 'opacity'] },
    },
    FIRST_LABEL_LAYER, // under the street names
  )
  const lineLayout = { 'line-cap': 'round' as const, 'line-join': 'round' as const }
  // Warm glow under the route where streets are lit (stronger when tagged, softer when only likely).
  map.addLayer({
    id: 'sw-glow-light', type: 'line', source: 'sw-glow', filter: ['!=', ['get', 'cls'], 'dark'], layout: lineLayout,
    paint: glowPaint(),
  })
  map.addLayer({
    id: 'sw-route-halo', type: 'line', source: 'sw-routes', filter: ['==', ['get', 'kind'], 'halo'], layout: lineLayout,
    paint: { 'line-color': ['get', 'color'], 'line-width': 16, 'line-opacity': 0.18 },
  })
  map.addLayer({
    id: 'sw-route-alt', type: 'line', source: 'sw-routes', filter: ['==', ['get', 'kind'], 'alt'], layout: lineLayout,
    paint: { 'line-color': ['get', 'color'], 'line-width': 5, 'line-opacity': 0.9, 'line-dasharray': [0.1, 2] },
  })
  map.addLayer({
    id: 'sw-route-main', type: 'line', source: 'sw-routes', filter: ['==', ['get', 'kind'], 'main'], layout: lineLayout,
    paint: { 'line-color': ['get', 'color'], 'line-width': 7 },
  })
  // Unlit stretches: grey dots on top of the route line.
  map.addLayer({
    id: 'sw-glow-dark', type: 'line', source: 'sw-glow', filter: ['==', ['get', 'cls'], 'dark'], layout: lineLayout,
    paint: { 'line-color': '#5B5F7A', 'line-width': 3, 'line-dasharray': [0.1, 2.2] },
  })
  map.addLayer({
    id: 'sw-route-top', type: 'line', source: 'sw-routes', filter: ['==', ['get', 'kind'], 'top'], layout: lineLayout,
    paint: { 'line-color': ['get', 'color'], 'line-width': 5 },
  })

  // Tap a route line to select it.
  for (const id of ['sw-route-alt', 'sw-route-main']) {
    map.on('click', id, (e: MapLayerMouseEvent) => {
      const routeId = e.features?.[0]?.properties?.id
      if (typeof routeId === 'string') emit('select', routeId)
    })
    map.on('mouseenter', id, () => {
      if (map) map.getCanvas().style.cursor = 'pointer'
    })
    map.on('mouseleave', id, () => {
      if (map) map.getCanvas().style.cursor = ''
    })
  }
  // Tap a crime cell (but not a route on top of it) to see what was reported there.
  map.on('click', 'sw-heat-fill', (e: MapLayerMouseEvent) => {
    if (!map || props.pickable) return
    const onRoute = map.queryRenderedFeatures(e.point, { layers: ['sw-route-alt', 'sw-route-main'] }).length > 0
    const i = e.features?.[0]?.properties?.i
    const cell = typeof i === 'number' ? props.heat[i] : undefined
    if (onRoute || !cell) return
    popup?.remove()
    popup = new Popup({ closeButton: false, className: 'sw-crime-popup', maxWidth: '240px', offset: 6 })
      .setLngLat(e.lngLat)
      .setDOMContent(cellPopup(cell))
      .addTo(map)
  })
}

onMounted(() => {
  if (!el.value) return
  map = new MlMap({
    container: el.value,
    style: mapStyle(theme()),
    center: [-1.9305, 52.4508], // University of Birmingham
    zoom: 14,
    attributionControl: { compact: true },
    dragRotate: false,
    pitchWithRotate: false,
    touchPitch: false,
    maxPitch: 0,
  })
  map.touchZoomRotate.disableRotation()
  map.keyboard.disableRotation()
  map.addControl(new NavigationControl({ showCompass: false }), 'top-right')
  map.on('click', (e) => {
    if (props.pickable) emit('pick', [e.lngLat.lat, e.lngLat.lng])
  })
  map.on('load', () => {
    loaded = true
    addOverlays()
    drawHeat()
    drawGlow()
    drawRoutes()
  })
  // Credits start folded into the ⓘ button (tap to show) so they don't cover the map.
  map.once('idle', () => {
    const attrib = el.value?.querySelector('.maplibregl-ctrl-attrib')
    attrib?.classList.remove('maplibregl-compact-show')
    attrib?.removeAttribute('open')
  })
  drawPins()
  drawPois()
  drawMe()
  fit(false)
  // The phone frame can change size after mount (fonts, sheets, page transitions).
  resizer = new ResizeObserver(() => map?.resize())
  resizer.observe(el.value)
})

onBeforeUnmount(() => {
  resizer?.disconnect()
  popup?.remove()
  for (const m of poiMarkers) m.remove()
  map?.remove()
  map = null
  loaded = false
})

watch(
  () => props.routes,
  (next, prev) => {
    drawRoutes()
    const sameGeometry = prev && next.length === prev.length && next.every((r, i) => r.id === prev[i].id)
    if (!sameGeometry || !fitted) fit()
  },
  { deep: true },
)
watch(
  () => [props.origin, props.dest],
  () => {
    drawPins()
    // Map showing a single place (e.g. home being edited): keep it in view.
    if (map && props.dest && !props.routes.length && !props.me && !props.origin) map.easeTo({ center: ll(props.dest), duration: 400 })
  },
  { deep: true },
)
watch(() => props.heat, drawHeat)
watch(() => props.glow, drawGlow)
watch(() => props.pois, drawPois)
watch(() => props.me, drawMe, { deep: true })
watch(
  () => app.theme,
  () => {
    if (!map || !loaded) return
    applyTheme(map, theme())
    for (const [name, value] of Object.entries(glowPaint())) map.setPaintProperty('sw-glow-light', name, value)
    drawRoutes()
  },
)

defineExpose({ fit })
</script>

<template>
  <div ref="el" class="map" :class="{ 'map--dark': app.theme === 'dark', 'map--pick': pickable }" :style="{ height }" role="region" :aria-label="label" />
</template>

<style scoped>
.map {
  position: relative;
  width: 100%;
  background: var(--map-bg);
  z-index: 0;
}
.map--pick :deep(.maplibregl-canvas-container) { cursor: crosshair; }

/* Controls and attribution in the app's flat style */
.map :deep(.maplibregl-ctrl-group) { background: var(--surface); border-radius: 12px; box-shadow: none; overflow: hidden; }
.map :deep(.maplibregl-ctrl-group button) { width: 34px; height: 34px; }
.map :deep(.maplibregl-ctrl-group button + button) { border-top: 2px solid var(--surface-2); }
.map--dark :deep(.maplibregl-ctrl-icon) { filter: invert(1) hue-rotate(180deg) brightness(1.4); }
.map :deep(.maplibregl-ctrl-attrib) { font-size: 9px; background: color-mix(in srgb, var(--surface) 80%, transparent); color: var(--text-faint); }
.map :deep(.maplibregl-ctrl-attrib a) { color: var(--text-muted); }
.map :deep(.maplibregl-ctrl-attrib-button) { background-color: var(--surface); }
.map--dark :deep(.maplibregl-ctrl-attrib-button) { filter: invert(1) hue-rotate(180deg); }

/* Crime cell pop-up */
.map :deep(.sw-crime-popup .maplibregl-popup-content) {
  padding: 10px 12px;
  border-radius: 14px;
  background: var(--surface);
  color: var(--text);
  box-shadow: none;
  border: 2px solid var(--border);
}
.map :deep(.sw-crime-popup.maplibregl-popup-anchor-bottom .maplibregl-popup-tip) { border-top-color: var(--border); }
.map :deep(.sw-crime-popup.maplibregl-popup-anchor-top .maplibregl-popup-tip) { border-bottom-color: var(--border); }
.map :deep(.sw-crime-pop) { display: flex; flex-direction: column; gap: 3px; font: 13px/1.35 var(--font); }
.map :deep(.sw-crime-pop strong) { font-size: 14px; }

/* Safety points */
.map :deep(.sw-poi) {
  width: 28px;
  height: 28px;
  padding: 0;
  border-radius: 50%;
  border: 2.5px solid #fff;
  display: grid;
  place-items: center;
  color: #fff;
  cursor: pointer;
}
.map :deep(.sw-poi--open24) { background: #1e9e90; }
.map :deep(.sw-poi--police) { background: #3442b8; }
.map :deep(.sw-poi--hospital) { background: #d63c2e; }
.map :deep(.sw-poi--security) { background: #7c66d9; }
.map--dark :deep(.sw-poi) { border-color: #1d2150; }

/* Markers */
.map :deep(.sw-marker--origin) {
  width: 18px;
  height: 18px;
  border-radius: 50%;
  background: #fff;
  border: 4px solid var(--primary);
}
.map :deep(.sw-marker svg) { display: block; overflow: visible; }
.map :deep(.sw-marker--me) { position: relative; width: 44px; height: 44px; display: grid; place-items: end center; }
.map :deep(.sw-marker__halo) {
  position: absolute;
  left: 6px;
  bottom: -4px;
  width: 32px;
  height: 12px;
  border-radius: 50%;
  background: color-mix(in srgb, var(--coral) 35%, transparent);
}
.map :deep(.sw-marker--me svg) { position: relative; }
</style>
