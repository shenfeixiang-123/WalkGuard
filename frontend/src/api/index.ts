// Typed API calls. One function per backend endpoint (see http://localhost:8000/docs).
import { http } from './client'

export interface User {
  id: number
  name: string
  email: string
  initial: string
  avatar_color: string
  avatar?: string | null
  role: 'student' | 'contact'
  uni_verified: boolean
  university: string | null
  home_label: string | null
  home_lat: number | null
  home_lng: number | null
}

export interface Preferences {
  user_id: number
  language: 'en' | 'zh'
  theme: 'dark' | 'light'
  sunset_reminder: boolean
  sunset_offset_min: number
  weather_alerts: boolean
  share_during_companion: boolean
  no_response_seconds: number
  auto_delete_days: number
  /** follow sunrise / sunset instead of `theme` */
  auto_theme: boolean
}

export interface Contact {
  id: number
  owner_id: number
  contact_user_id: number | null
  name: string
  email: string | null
  phone: string | null
  relation: string | null
  can_view_trips: boolean
  notify_sos: boolean
  is_primary: boolean
  initial: string
  avatar_color: string
  avatar?: string | null
}

export interface Trip {
  id: number
  user_id: number
  origin_label: string
  dest_label: string
  route_kind: RouteKind
  distance_m: number | null
  status: 'active' | 'arrived' | 'ended'
  transport: string
  started_at: string
  eta: string | null
  ended_at: string | null
  rating?: number | null
  safety_checks?: number
  last_seen_at?: string | null
  battery_level?: number | null
  battery_charging?: number | boolean | null
  battery_low_at?: string | null
  last_location?: { lat: number; lng: number; accuracy_m: number | null; recorded_at: string } | null
}

export interface SharingOutgoing {
  sharing_now: boolean
  active_trip_id: number | null
  share_during_companion: boolean
  people: Contact[]
}

export interface SharingIncoming {
  user_id: number
  name: string
  initial: string
  avatar_color: string
  avatar?: string | null
  relation: string | null
  sharing: boolean
  trip: Trip | null
  alert: 'sos' | 'no_response' | null
}

export interface Context {
  lat: number
  lng: number
  sun: { sunset: string | null; minutes_to_sunset: number | null; is_dark: boolean }
  weather: { summary: string; from: string; temperature_c: number; warning: string | null; demo: boolean }
}

export interface Place {
  label: string
  detail?: string
  lat: number
  lng: number
}

export type RouteKind = 'safety' | 'main' | 'fastest' | 'lit'

export interface PlannedRoute {
  id: string
  kind: RouteKind
  recommended: boolean
  points: [number, number][]
  distance_m: number
  duration_s: number
  crimes: number
  crimes_per_km: number
  crime_level: 'low' | 'medium' | 'high'
  /** The well-lit route Valhalla found is (almost) this one. */
  lit_pick?: boolean
}

export type LightClass = 'lit' | 'likely' | 'dark' | 'unknown'

export interface RouteLighting {
  /** lit + likely, as a % of the route */
  score: number
  lit: number
  likely: number
  dark: number
  unknown: number
  segments: { cls: LightClass; points: [number, number][] }[]
}

export interface SafetyPoint {
  id: string
  type: 'open24' | 'police' | 'hospital' | 'security'
  name: string
  detail: string
  lat: number
  lng: number
  along_m: number
  off_m: number
  open_24h: boolean
  phone?: string
  phone_label?: string
  /** false: shown in the list only (no exact map position) */
  on_map?: boolean
}

export interface RouteInsights {
  source: 'osm' | 'demo'
  /** some map tiles are still loading in the background: ask again in a few seconds */
  partial?: boolean
  routes: Record<string, { lighting: RouteLighting; safety_points: SafetyPoint[] }>
  /** best-lit route found on the loaded street data (its scores are under routes.lit) */
  lit_route?: Omit<PlannedRoute, 'crime_level'>
  /** …or the id of a route already shown that is (practically) the best-lit one */
  lit_pick?: string
}

export interface BatteryNotice {
  kind: 'low_battery'
  trip_id: number
  user_id: number
  battery_level: number | null
  charging: boolean
  at: string
  last_location: { lat: number; lng: number; recorded_at: string } | null
  person: User
}

export interface RoutePlan {
  routes: PlannedRoute[]
  route_source: 'osrm' | 'demo'
  crime_source: 'police.uk' | 'demo'
  crime_month: string | null
  sun: Context['sun']
}

export type CheckTrigger = 'stopped' | 'off_route' | 'speed'

export interface SafetyCheck {
  id: number
  trip_id: number
  trigger: CheckTrigger
  created_at: string
  deadline: string
  response: 'ok' | 'changed_transport' | 'help' | 'none' | null
  responded_at: string | null
}

export interface AlertDetail {
  id: number
  user_id: number
  trip_id: number | null
  kind: 'sos' | 'no_response' | 'lost_contact'
  targets: 'contacts' | '999' | 'both'
  status: 'active' | 'resolved'
  lat: number | null
  lng: number | null
  created_at: string
  resolved_at: string | null
  /** lost contact: what we last knew about the phone */
  battery_level?: number | null
  last_seen_at?: string | null
  deliveries: { name: string; status: 'pending' | 'delivered' | 'failed'; delivered_at: string | null; in_app: boolean }[]
  responses: { action: 'on_my_way' | 'called'; created_at: string; viewer_id: number; name: string; initial: string; avatar_color: string; avatar?: string | null }[]
  person?: User
}

export interface WatchView {
  person: User & { phone: string | null }
  trip: TripDetail | null
  alert: AlertDetail | null
  check: SafetyCheck | null
  state: 'alert' | 'sharing' | 'idle'
}

export interface TripDetail extends Trip {
  origin_lat: number | null
  origin_lng: number | null
  dest_lat: number | null
  dest_lng: number | null
  points: [number, number][]
  progress: { remaining_m: number | null; fraction: number; off_route_m: number }
  check?: SafetyCheck | null
  alert?: AlertDetail | null
  trail?: [number, number][]
  /** set on the location update that just crossed into low battery */
  low_battery_notified?: boolean
}

export interface CrimeCell {
  south: number
  west: number
  north: number
  east: number
  count: number
  level: 1 | 2 | 3 | 4
  top: [string, number][]
}

export interface CrimeGrid {
  box: { south: number; west: number; north: number; east: number }
  cell_m: number
  cells: CrimeCell[]
  total: number
  thresholds: number[]
  month: string | null
  source: 'police.uk' | 'demo'
  partial: boolean
}

export type FeedbackIssue = 'street_light' | 'crowded' | 'isolated' | 'construction' | 'felt_unsafe'

export interface PublicPerson {
  id: number
  name: string
  initial: string
  avatar_color: string
  avatar?: string | null
  uni_verified: boolean
  university: string | null
}

export interface WalkRequest {
  id: number
  user_id: number
  from_area: string
  to_area: string
  depart_at: string
  status: 'open' | 'matched' | 'closed'
}

export interface BuddySuggestion {
  request_id: number
  person: PublicPerson
  from_area: string
  to_area: string
  depart_at: string
  start_m: number
  end_m: number
  gap_min: number
  invited_match_id: number | null
}

export type MatchStatus = 'invited' | 'meeting' | 'walking' | 'arrived' | 'left'

export interface BuddyMatch {
  id: number
  status: MatchStatus
  role: 'inviter' | 'invitee'
  meet_point: Place | null
  buddy: PublicPerson
  buddy_request: { from_area: string; to_area: string; depart_at: string }
  my_request: { from_area: string; to_area: string; depart_at: string; from_lat: number | null; from_lng: number | null }
  messages: { id: number; sender_id: number; text: string; created_at: string }[]
  reported: boolean
  created_at: string
}

export interface BuddyOverview {
  eligible: boolean
  request: WalkRequest | null
  suggestions: BuddySuggestion[]
  invitations: BuddyMatch[]
  active: BuddyMatch | null
}

export type ReportReason = 'no_show' | 'made_me_uncomfortable' | 'inappropriate_messages' | 'other'

export type WeatherKind = 'clear' | 'cloudy' | 'light_rain' | 'heavy_rain' | 'snow' | 'fog' | 'wind'

export interface Forecast {
  lat: number
  lng: number
  current: { temp: number; feels_like: number; kind: WeatherKind; wind: number; is_day: boolean }
  hourly: { time: string; temp: number; kind: WeatherKind; precip_prob: number; wind: number; is_day: boolean }[]
  daily: { date: string; kind: WeatherKind; max: number; min: number; precip_prob: number; sunrise: string; sunset: string }[]
  warning: { kind: WeatherKind; from: string } | null
  demo: boolean
}

export interface DemoAccount {
  name: string
  email: string
  initial: string
  avatar_color: string
  avatar?: string | null
  role: 'student' | 'contact'
  university: string | null
}

export interface AuthResult {
  token: string
  user: User
  preferences: Preferences
}

export const api = {
  demoAccounts: () => http.get<{ enabled: boolean; password: string | null; accounts: DemoAccount[] }>('/auth/demo-accounts'),
  login: (email: string, password: string) => http.post<AuthResult>('/auth/login', { email, password }),
  register: (name: string, email: string, password: string) =>
    http.post<AuthResult>('/auth/register', { name, email, password }),
  changePassword: (currentPassword: string, newPassword: string) =>
    http.post<void>('/auth/password', { current_password: currentPassword, new_password: newPassword }),
  logout: () => http.post<void>('/auth/logout'),

  me: () => http.get<User>('/me'),
  updateMe: (changes: Partial<Pick<User, 'name' | 'home_label' | 'home_lat' | 'home_lng'>>) =>
    http.patch<User>('/me', changes),
  /** avatar: null = default illustrated face, 'face:skin,hair,style' = customised. */
  setAvatar: (avatar: string | null, color?: string) => http.patch<User>('/me/avatar', { avatar, ...(color ? { color } : {}) }),
  /** data: a data URL (the editor crops and shrinks the photo first). */
  uploadAvatarPhoto: (data: string) => http.post<User>('/me/avatar/photo', { data }),
  preferences: () => http.get<Preferences>('/me/preferences'),
  updatePreferences: (changes: Partial<Omit<Preferences, 'user_id'>>) =>
    http.patch<Preferences>('/me/preferences', changes),
  deleteMyData: () => http.del<{ deleted: Record<string, number> }>('/me/data'),

  contacts: () => http.get<Contact[]>('/contacts'),
  addContact: (data: { name: string; email?: string; phone?: string; relation?: string }) => http.post<Contact>('/contacts', data),
  updateContact: (id: number, changes: Partial<Contact>) => http.patch<Contact>(`/contacts/${id}`, changes),
  deleteContact: (id: number) => http.del<void>(`/contacts/${id}`),

  trips: () => http.get<Trip[]>('/trips'),
  activeTrip: () => http.get<TripDetail | null>('/trips/active'),
  trip: (id: number) => http.get<TripDetail>(`/trips/${id}`),
  startTrip: (data: {
    origin: Place
    dest: Place
    route_kind: RouteKind
    points: [number, number][]
    distance_m: number
    duration_s: number
  }) => http.post<TripDetail>('/trips', data),
  sendLocation: (
    id: number,
    fix: {
      lat: number
      lng: number
      accuracy_m?: number | null
      speed_mps?: number | null
      demo?: boolean
      battery_level?: number | null
      battery_charging?: boolean | null
    },
  ) =>
    http.post<TripDetail>(`/trips/${id}/locations`, fix),
  endTrip: (id: number, status: 'arrived' | 'ended') => http.post<TripDetail>(`/trips/${id}/end`, { status }),
  tripFeedback: (id: number, rating: number, issues: FeedbackIssue[]) =>
    http.post<TripDetail>(`/trips/${id}/feedback`, { rating, issues }),

  answerCheck: (tripId: number, checkId: number, response: 'ok' | 'changed_transport' | 'help') =>
    http.post<TripDetail>(`/trips/${tripId}/checks/${checkId}`, { response }),
  demoCheck: (tripId: number, trigger: CheckTrigger) => http.post<TripDetail>(`/trips/${tripId}/demo-check`, { trigger }),
  /** "Still here" every ~15 s in Companion Mode (any page), with the battery level when the browser knows it. */
  heartbeat: (tripId: number, battery: { battery_level?: number | null; battery_charging?: boolean | null }) =>
    http.post<{ active: boolean; low_battery_notified: boolean }>(`/trips/${tripId}/heartbeat`, battery),
  demoLost: (tripId: number) => http.post<TripDetail>(`/trips/${tripId}/demo-lost`),
  sos: (data: { lat?: number | null; lng?: number | null; call_999?: boolean }) => http.post<AlertDetail>('/sos', data),
  myAlert: () => http.get<AlertDetail | null>('/alerts/mine'),
  resolveAlert: (id: number) => http.post<AlertDetail>(`/alerts/${id}/resolve`),
  incomingAlerts: () => http.get<AlertDetail[]>('/alerts/incoming'),
  batteryNotices: () => http.get<BatteryNotice[]>('/alerts/notices'),
  respondAlert: (id: number, action: 'on_my_way' | 'called') => http.post<AlertDetail>(`/alerts/${id}/respond`, { action }),
  watch: (userId: number) => http.get<WatchView>(`/watch/${userId}`),

  buddy: () => http.get<BuddyOverview>('/buddy'),
  postWalk: (origin: Place, dest: Place, departInMin: number) =>
    http.post<BuddyOverview>('/buddy/requests', { origin, dest, depart_in_min: departInMin }),
  cancelWalk: () => http.del<void>('/buddy/requests/mine'),
  invite: (requestId: number) => http.post<BuddyMatch>('/buddy/invite', { request_id: requestId }),
  match: (id: number) => http.get<BuddyMatch>(`/buddy/matches/${id}`),
  acceptInvite: (id: number) => http.post<BuddyMatch>(`/buddy/matches/${id}/accept`),
  declineInvite: (id: number) => http.post<BuddyMatch>(`/buddy/matches/${id}/decline`),
  setMatchStatus: (id: number, status: 'walking' | 'arrived' | 'left') =>
    http.post<BuddyMatch>(`/buddy/matches/${id}/status`, { status }),
  sendMessage: (id: number, text: string) => http.post<BuddyMatch>(`/buddy/matches/${id}/messages`, { text }),
  reportBuddy: (id: number, reason: ReportReason) => http.post<BuddyMatch>(`/buddy/matches/${id}/report`, { reason }),

  crimeGrid: (box: { south: number; west: number; north: number; east: number }) =>
    http.get<CrimeGrid>(
      `/crime/grid?south=${box.south}&west=${box.west}&north=${box.north}&east=${box.east}`,
    ),
  planRoutes: (origin: Place, dest: Place) => http.post<RoutePlan>('/routes/plan', { origin, dest }),
  routeInsights: (
    routes: { id: string; points: [number, number][] }[],
    ends?: { origin: { lat: number; lng: number }; dest: { lat: number; lng: number } },
  ) => http.post<RouteInsights>('/routes/insights', { routes, ...(ends ?? {}) }),
  searchPlaces: (q: string) => http.get<{ results: Place[]; source: string }>(`/places/search?q=${encodeURIComponent(q)}`),
  suggestedPlaces: () => http.get<Place[]>('/places/suggested'),
  reversePlace: (lat: number, lng: number) =>
    http.get<Place & { source: 'nominatim' | 'coordinates' }>(`/places/reverse?lat=${lat}&lng=${lng}`),

  sharingOutgoing: () => http.get<SharingOutgoing>('/sharing/outgoing'),
  sharingIncoming: () => http.get<SharingIncoming[]>('/sharing/incoming'),
  stopAllSharing: () => http.post<SharingOutgoing>('/sharing/stop-all'),

  context: () => http.get<Context>('/context'),
  forecast: () => http.get<Forecast>('/weather/forecast'),
}
