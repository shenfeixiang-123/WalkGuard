// WalkGuard map style: OpenFreeMap vector tiles (OpenStreetMap data, OpenMapTiles schema),
// painted in the app's flat-illustration palette. Free, no API key, no usage limits.
// Day = warm cream with white streets; night = deep indigo. Switching theme only repaints.
import type { LayerSpecification, StyleSpecification } from 'maplibre-gl'

export type MapTheme = 'light' | 'dark'

interface Palette {
  bg: string
  residential: string
  park: string
  wood: string
  water: string
  waterway: string
  building: string
  path: string
  minor: string
  major: string
  motorway: string
  rail: string
  text: string
  placeText: string
  halo: string
}

const PALETTES: Record<MapTheme, Palette> = {
  light: {
    bg: '#F8EFE4',
    residential: '#F4E6D6',
    park: '#CDEBD9',
    wood: '#BFE3CC',
    water: '#BFD8F5',
    waterway: '#A9CBF0',
    building: '#EBDCCB',
    path: '#DCC9B4',
    minor: '#FFFFFF',
    major: '#FFFFFF',
    motorway: '#FFE1B5',
    rail: '#D9C7B3',
    text: '#7A7086',
    placeText: '#4A4560',
    halo: '#F8EFE4',
  },
  dark: {
    bg: '#1B1F4A',
    residential: '#202558',
    park: '#1F4440',
    wood: '#1C3D3A',
    water: '#2E4A8A',
    waterway: '#35538F',
    building: '#272C66',
    path: '#353B7A',
    minor: '#30367A',
    major: '#3D448F',
    motorway: '#4C4A8C',
    rail: '#363C7C',
    text: '#A3A8D4',
    placeText: '#D4D6F2',
    halo: '#1B1F4A',
  },
}

const NAME = ['coalesce', ['get', 'name:en'], ['get', 'name']]
const FONT = ['Noto Sans Regular']
const FONT_BOLD = ['Noto Sans Bold']
const zoomWidth = (...stops: number[]) => ['interpolate', ['exponential', 1.5], ['zoom'], ...stops]

interface LayerDef {
  id: string
  type: 'background' | 'fill' | 'line' | 'symbol'
  sourceLayer?: string
  filter?: unknown[]
  minzoom?: number
  layout?: Record<string, unknown>
  paint: (p: Palette) => Record<string, unknown>
}

// Bottom → top. Overlays (crime cells, routes) are added by MapView above these.
const LAYERS: LayerDef[] = [
  { id: 'b-background', type: 'background', paint: (p) => ({ 'background-color': p.bg }) },
  { id: 'b-residential', type: 'fill', sourceLayer: 'landuse', filter: ['==', ['get', 'class'], 'residential'], paint: (p) => ({ 'fill-color': p.residential }) },
  { id: 'b-wood', type: 'fill', sourceLayer: 'landcover', filter: ['match', ['get', 'class'], ['wood', 'forest'], true, false], paint: (p) => ({ 'fill-color': p.wood }) },
  { id: 'b-grass', type: 'fill', sourceLayer: 'landcover', filter: ['match', ['get', 'class'], ['grass', 'farmland'], true, false], paint: (p) => ({ 'fill-color': p.park, 'fill-opacity': 0.8 }) },
  { id: 'b-park', type: 'fill', sourceLayer: 'park', paint: (p) => ({ 'fill-color': p.park }) },
  { id: 'b-pitch', type: 'fill', sourceLayer: 'landuse', filter: ['match', ['get', 'class'], ['pitch', 'cemetery', 'stadium'], true, false], paint: (p) => ({ 'fill-color': p.park, 'fill-opacity': 0.7 }) },
  { id: 'b-water', type: 'fill', sourceLayer: 'water', filter: ['!=', ['get', 'brunnel'], 'tunnel'], paint: (p) => ({ 'fill-color': p.water }) },
  {
    id: 'b-waterway', type: 'line', sourceLayer: 'waterway', filter: ['!=', ['get', 'brunnel'], 'tunnel'],
    layout: { 'line-cap': 'round' },
    paint: (p) => ({ 'line-color': p.waterway, 'line-width': zoomWidth(10, 0.6, 14, 2, 18, 6) }),
  },
  { id: 'b-building', type: 'fill', sourceLayer: 'building', minzoom: 14, paint: (p) => ({ 'fill-color': p.building, 'fill-opacity': ['interpolate', ['linear'], ['zoom'], 14, 0, 15, 1] }) },
  {
    id: 'b-rail', type: 'line', sourceLayer: 'transportation', filter: ['match', ['get', 'class'], ['rail', 'transit'], true, false], minzoom: 12,
    paint: (p) => ({ 'line-color': p.rail, 'line-width': zoomWidth(12, 1, 18, 3), 'line-dasharray': [3, 2] }),
  },
  {
    id: 'b-path', type: 'line', sourceLayer: 'transportation', filter: ['match', ['get', 'class'], ['path', 'track'], true, false], minzoom: 14,
    layout: { 'line-cap': 'round' },
    paint: (p) => ({ 'line-color': p.path, 'line-width': zoomWidth(14, 1, 18, 3), 'line-dasharray': [1, 1.5] }),
  },
  {
    id: 'b-minor', type: 'line', sourceLayer: 'transportation', filter: ['match', ['get', 'class'], ['minor', 'service'], true, false], minzoom: 12,
    layout: { 'line-cap': 'round', 'line-join': 'round' },
    paint: (p) => ({ 'line-color': p.minor, 'line-width': zoomWidth(12, 0.5, 14, 2.5, 16, 7, 18, 16) }),
  },
  {
    id: 'b-major', type: 'line', sourceLayer: 'transportation', filter: ['match', ['get', 'class'], ['primary', 'secondary', 'tertiary'], true, false],
    layout: { 'line-cap': 'round', 'line-join': 'round' },
    paint: (p) => ({ 'line-color': p.major, 'line-width': zoomWidth(8, 0.6, 12, 2.5, 14, 5, 16, 11, 18, 24) }),
  },
  {
    id: 'b-motorway', type: 'line', sourceLayer: 'transportation', filter: ['match', ['get', 'class'], ['motorway', 'trunk'], true, false],
    layout: { 'line-cap': 'round', 'line-join': 'round' },
    paint: (p) => ({ 'line-color': p.motorway, 'line-width': zoomWidth(6, 0.8, 12, 3, 14, 6, 16, 13, 18, 26) }),
  },
  {
    id: 'b-label-water', type: 'symbol', sourceLayer: 'water_name', minzoom: 13,
    layout: { 'text-field': NAME, 'text-font': ['Noto Sans Italic'], 'text-size': 12 },
    paint: (p) => ({ 'text-color': p.text, 'text-halo-color': p.halo, 'text-halo-width': 1.4 }),
  },
  {
    id: 'b-label-road', type: 'symbol', sourceLayer: 'transportation_name', minzoom: 14,
    filter: ['match', ['get', 'class'], ['primary', 'secondary', 'tertiary', 'minor', 'trunk'], true, false],
    layout: { 'symbol-placement': 'line', 'text-field': NAME, 'text-font': FONT, 'text-size': ['interpolate', ['linear'], ['zoom'], 14, 10, 17, 13], 'text-max-angle': 30 },
    paint: (p) => ({ 'text-color': p.text, 'text-halo-color': p.halo, 'text-halo-width': 1.6 }),
  },
  {
    id: 'b-label-place', type: 'symbol', sourceLayer: 'place',
    filter: ['match', ['get', 'class'], ['suburb', 'neighbourhood', 'quarter', 'village', 'town', 'city'], true, false],
    layout: {
      'text-field': NAME,
      'text-font': FONT_BOLD,
      'text-size': ['match', ['get', 'class'], ['city', 'town'], 15, 12],
      'text-transform': 'uppercase',
      'text-letter-spacing': 0.06,
      'text-max-width': 8,
    },
    paint: (p) => ({ 'text-color': p.placeText, 'text-halo-color': p.halo, 'text-halo-width': 1.8, 'text-opacity': 0.75 }),
  },
]

/** The first label layer: crime cells go underneath it so street names stay readable. */
export const FIRST_LABEL_LAYER = 'b-label-water'

export function mapStyle(theme: MapTheme): StyleSpecification {
  const p = PALETTES[theme]
  const layers = LAYERS.map((l) => ({
    id: l.id,
    type: l.type,
    ...(l.sourceLayer ? { source: 'openmaptiles', 'source-layer': l.sourceLayer } : {}),
    ...(l.filter ? { filter: l.filter } : {}),
    ...(l.minzoom != null ? { minzoom: l.minzoom } : {}),
    ...(l.layout ? { layout: l.layout } : {}),
    paint: l.paint(p),
  }))
  return {
    version: 8,
    sources: { openmaptiles: { type: 'vector', url: 'https://tiles.openfreemap.org/planet' } },
    glyphs: 'https://tiles.openfreemap.org/fonts/{fontstack}/{range}.pbf',
    layers: layers as unknown as LayerSpecification[],
  }
}

/** Repaint the base map for a new theme without reloading tiles or overlays. */
export function applyTheme(map: { getLayer(id: string): unknown; setPaintProperty(id: string, name: string, value: unknown): unknown }, theme: MapTheme) {
  const p = PALETTES[theme]
  for (const l of LAYERS) {
    if (!map.getLayer(l.id)) continue
    for (const [name, value] of Object.entries(l.paint(p))) map.setPaintProperty(l.id, name, value)
  }
}

/** Street-lighting glow under the route. Day: a deeper amber so it shows on the cream map; night: warm yellow. */
export const GLOW: Record<MapTheme, { color: string; lit: number; likely: number; width: number; blur: number }> = {
  light: { color: '#F08A00', lit: 0.62, likely: 0.3, width: 22, blur: 2 },
  dark: { color: '#FFC94D', lit: 0.6, likely: 0.32, width: 20, blur: 4 },
}

/** Lines drawn on top of the map (routes), per theme. */
export const LINE: Record<MapTheme, { route: string; alt: string; walked: string }> = {
  light: { route: '#3442B8', alt: '#E0A33D', walked: '#24865C' },
  dark: { route: '#9AA6FF', alt: '#F5C451', walked: '#5CD39C' },
}
