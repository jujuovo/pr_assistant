<template>
  <details v-if="events?.length" class="review-timeline">
    <summary>完整流转记录（{{ events.length }}）</summary>
    <ol>
      <li v-for="(event, index) in events" :key="index">
        <strong>{{ labelOf(event) }}</strong>
        · {{ event.actor?.name || '系统' }}（{{ roles[event.actor?.role] || '系统' }}）
        <span v-if="event.decision"> · {{ decisions[event.decision] || event.decision }}</span>
        <p v-if="event.comment">{{ event.comment }}</p>
        <time>{{ formatScoreTime(event.created_at) }}</time>
      </li>
    </ol>
  </details>
</template>
<script setup>
import { formatScoreTime } from '@/services/scorePresentation.js'
import {
  REVIEW_DECISION_LABELS,
  REVIEWER_ROLE_LABELS,
  eventLabel
} from '@/services/reviewPresentation.js'
defineProps({ events: Array })
const roles = REVIEWER_ROLE_LABELS
const decisions = REVIEW_DECISION_LABELS
const labelOf = eventLabel
</script>
<style scoped>
.review-timeline { margin-block: 12px; }
li { margin-block: 12px; overflow-wrap: anywhere; }
time { display: block; color: var(--system-ink-muted, #667085); font-size: 13px; }
</style>
