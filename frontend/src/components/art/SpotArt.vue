<script setup lang="ts">
// Small flat illustrations used instead of plain icons for the main features.
export type SpotKind = 'shield' | 'phone' | 'buddies' | 'pin' | 'alert' | 'sun'
withDefaults(defineProps<{ kind: SpotKind; size?: number }>(), { size: 56 })
</script>

<template>
  <svg class="spot" :class="`spot--${kind}`" :width="size" :height="size" viewBox="0 0 64 64" aria-hidden="true">
    <circle cx="32" cy="32" r="32" fill="var(--spot-bg)" />
    <g v-if="kind === 'shield'"><path d="M32 12 L47 18 V30 C47 40 40 48 32 51 C24 48 17 40 17 30 V18 Z" fill="#3E9A77"/><path d="M32 12 L47 18 V30 C47 40 40 48 32 51 Z" fill="#2F8463"/><path d="M25 31 L30 36 L40 25" stroke="#FFFFFF" stroke-width="4" fill="none" stroke-linecap="round" stroke-linejoin="round"/><circle cx="50" cy="13" r="2.5" fill="#F5C451"/><circle cx="14" cy="44" r="2" fill="#F5C451"/></g>
    <g v-else-if="kind === 'phone'"><rect x="20" y="12" width="22" height="40" rx="6" fill="#2A3480"/><rect x="23" y="17" width="16" height="27" rx="2.5" fill="#7AD6CC"/><circle cx="31" cy="48" r="1.8" fill="#FFFFFF"/><path d="M46 22 q5 6 0 12 M50 18 q9 10 0 20" stroke="#1E9E90" stroke-width="3" fill="none" stroke-linecap="round"/></g>
    <g v-else-if="kind === 'buddies'"><g transform="translate(24,54) scale(0.62,0.62)"><path d="M0 -22 L-7 -1" stroke="#2A3480" stroke-width="5.5" stroke-linecap="round"/><path d="M1 -22 L8 -2" stroke="#2A3480" stroke-width="5.5" stroke-linecap="round"/><ellipse cx="-8" cy="0" rx="4.5" ry="2.4" fill="#2D2A3A"/><ellipse cx="9.5" cy="-1" rx="4.5" ry="2.4" fill="#2D2A3A"/><rect x="-15" y="-41" width="9" height="16" rx="3.5" fill="#F5C451"/><rect x="-8" y="-43" width="16" height="23" rx="7" fill="#7C66D9"/><path d="M5 -37 L11 -26" stroke="#7C66D9" stroke-width="5" stroke-linecap="round"/><circle cx="11.5" cy="-25" r="2.4" fill="#F3C9A5"/><rect x="-2.5" y="-47" width="5" height="5" fill="#F3C9A5"/><circle cx="0" cy="-53" r="8" fill="#F3C9A5"/><path d="M-8 -53 A8 8 0 0 1 8 -55 L8 -57 A8.5 8.5 0 0 0 -8.5 -55 Z" fill="#2D2A3A"/><path d="M-8.5 -54 A8.6 8.6 0 0 1 8.2 -56 C 4 -60, -6 -61, -8.5 -54 Z" fill="#2D2A3A"/><circle cx="-8.5" cy="-53" r="4.5" fill="#2D2A3A"/></g><g transform="translate(40,54) scale(0.66,0.66)"><path d="M0 -22 L-7 -1" stroke="#2A3480" stroke-width="5.5" stroke-linecap="round"/><path d="M1 -22 L8 -2" stroke="#2A3480" stroke-width="5.5" stroke-linecap="round"/><ellipse cx="-8" cy="0" rx="4.5" ry="2.4" fill="#2D2A3A"/><ellipse cx="9.5" cy="-1" rx="4.5" ry="2.4" fill="#2D2A3A"/><rect x="-15" y="-41" width="9" height="16" rx="3.5" fill="#F2795B"/><rect x="-8" y="-43" width="16" height="23" rx="7" fill="#7AA9E6"/><path d="M5 -37 L11 -26" stroke="#7AA9E6" stroke-width="5" stroke-linecap="round"/><circle cx="11.5" cy="-25" r="2.4" fill="#B97A52"/><rect x="-2.5" y="-47" width="5" height="5" fill="#B97A52"/><circle cx="0" cy="-53" r="8" fill="#B97A52"/><path d="M-8 -53 A8 8 0 0 1 8 -55 L8 -57 A8.5 8.5 0 0 0 -8.5 -55 Z" fill="#6B3F2A"/><path d="M-8.5 -54 A8.6 8.6 0 0 1 8.2 -56 C 4 -60, -6 -61, -8.5 -54 Z" fill="#6B3F2A"/></g></g>
    <g v-else-if="kind === 'pin'"><circle cx="32" cy="46" r="13" fill="none" stroke="#F2795B" stroke-width="2" opacity="0.45"/><path d="M32 50 C32 50 46 36 46 26 A14 14 0 0 0 18 26 C18 36 32 50 32 50 Z" fill="#F2795B"/><circle cx="32" cy="26" r="6" fill="#FFFFFF"/><circle cx="32" cy="26" r="2.8" fill="#2A3480"/></g>
    <g v-else-if="kind === 'alert'"><circle cx="32" cy="32" r="20" fill="none" stroke="#F2795B" stroke-width="2.5" opacity="0.5"/><rect x="22" y="13" width="20" height="38" rx="6" fill="#2A3480"/><rect x="25" y="18" width="14" height="25" rx="2.5" fill="#FF7466"/><rect x="31" y="22" width="2.5" height="11" rx="1.2" fill="#FFFFFF"/><circle cx="32.2" cy="37.5" r="1.7" fill="#FFFFFF"/></g>
    <g v-else-if="kind === 'sun'"><circle cx="32" cy="38" r="13" fill="#F59A52"/><rect x="10" y="38" width="44" height="16" fill="var(--spot-bg)"/><path d="M12 40 H52" stroke="#F7A86B" stroke-width="3" stroke-linecap="round"/><path d="M18 46 H46" stroke="#F7A86B" stroke-width="3" stroke-linecap="round" opacity="0.6"/><path d="M32 14 V20 M17 21 L21 25 M47 21 L43 25" stroke="#F59A52" stroke-width="3" stroke-linecap="round"/></g>
  </svg>
</template>

<style scoped>
.spot { display: block; flex: none; }
.spot--shield { --spot-bg: var(--spot-green); }
.spot--phone { --spot-bg: var(--spot-teal); }
.spot--buddies { --spot-bg: var(--spot-lilac); }
.spot--pin { --spot-bg: var(--spot-coral); }
.spot--alert { --spot-bg: var(--spot-red); }
.spot--sun { --spot-bg: var(--spot-sun); }
</style>
