<template>
  <div class="timeline-view">
    <h2 class="title">事件时间线 <span class="count">({{ events.length }})</span></h2>

    <div v-if="loading" class="loading">加载中...</div>

    <div v-else class="timeline">
      <div class="line"></div>
      <div class="events">
        <div v-for="ev in events" :key="ev.id" class="event-item">
          <div class="dot" :style="{ backgroundColor: dotColor(ev.importance_score) }"></div>
          <div class="event-card">
            <div class="event-top">
              <span class="event-title">{{ ev.title }}</span>
              <div class="event-meta">
                <span v-if="ev.happened_at_label" class="event-time">{{ ev.happened_at_label }}</span>
                <span v-if="ev.event_type" class="event-type">{{ ev.event_type }}</span>
              </div>
            </div>
            <p v-if="ev.description" class="event-desc">{{ ev.description }}</p>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { api, type TimelineEvent } from '../services/api'

const props = defineProps<{ projectId: string }>()

const events = ref<TimelineEvent[]>([])
const loading = ref(true)

function dotColor(score: number | null): string {
  if (!score) return '#22c55e'
  if (score > 0.8) return '#ef4444'
  if (score > 0.6) return '#f59e0b'
  return '#22c55e'
}

onMounted(async () => {
  try {
    events.value = await api.getTimeline(props.projectId)
  } catch (err) {
    console.error('加载时间线失败:', err)
  } finally {
    loading.value = false
  }
})
</script>

<style scoped>
.timeline-view {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.title { margin: 0; font-size: 18px; }
.count { color: #94a3b8; font-weight: 400; }
.loading { color: #94a3b8; text-align: center; padding: 40px; }

.timeline {
  position: relative;
  padding-left: 20px;
}

.line {
  position: absolute;
  left: 7px;
  top: 0;
  bottom: 0;
  width: 1px;
  background: #e2e8f0;
}

.events {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.event-item {
  position: relative;
  display: flex;
  gap: 12px;
}

.dot {
  position: absolute;
  left: -16px;
  top: 12px;
  width: 12px;
  height: 12px;
  border-radius: 50%;
  border: 2px solid white;
  flex-shrink: 0;
}

.event-card {
  flex: 1;
  background: white;
  border: 1px solid #e2e8f0;
  border-radius: 10px;
  padding: 14px 16px;
}

.event-top {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 8px;
  margin-bottom: 4px;
}

.event-title {
  font-size: 14px;
  font-weight: 500;
  color: #0f172a;
}

.event-meta {
  display: flex;
  gap: 6px;
  flex-shrink: 0;
}

.event-time {
  font-size: 11px;
  color: #94a3b8;
}
.event-type {
  font-size: 10px;
  background: #f1f5f9;
  color: #64748b;
  padding: 1px 6px;
  border-radius: 4px;
}

.event-desc {
  margin: 0;
  font-size: 12px;
  color: #64748b;
  line-height: 1.6;
}
</style>
