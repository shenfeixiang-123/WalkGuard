<script setup lang="ts">
import { computed } from 'vue'
import { Cloud, CloudFog, CloudLightning, CloudMoon, CloudRain, CloudSnow, CloudSun, Moon, Sun, Wind } from 'lucide-vue-next'
import type { WeatherKind } from '@/api'

const props = withDefaults(defineProps<{ kind: WeatherKind; day?: boolean; size?: number }>(), { day: true, size: 24 })

const icon = computed(() => {
  switch (props.kind) {
    case 'clear': return props.day ? Sun : Moon
    case 'cloudy': return props.day ? CloudSun : CloudMoon
    case 'light_rain': return CloudRain
    case 'heavy_rain': return CloudLightning
    case 'snow': return CloudSnow
    case 'fog': return CloudFog
    case 'wind': return Wind
    default: return Cloud
  }
})
const tone = computed(() =>
  ['light_rain', 'heavy_rain', 'snow', 'fog', 'wind'].includes(props.kind) ? 'var(--info-text)' : props.kind === 'clear' && props.day ? '#F59A52' : 'var(--text-muted)',
)
</script>

<template>
  <component :is="icon" :size="size" :style="{ color: tone }" aria-hidden="true" />
</template>
