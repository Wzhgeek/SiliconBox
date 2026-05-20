<template>
  <div class="graph-view">
    <div class="graph-header">
      <h2 class="title">{{ runId ? '推演图谱' : '世界图谱' }}</h2>
      <div class="controls">
        <!-- 推演模式轮次切换 -->
        <div v-if="runId" class="round-nav">
          <button :class="{ active: roundNo === null }" @click="setRound(null)">全部</button>
          <button :disabled="roundNo === null || roundNo <= 1" @click="setRound((roundNo || 1) - 1)">←</button>
          <span>{{ roundNo !== null ? `第 ${roundNo} 轮` : '' }}</span>
          <button
            :disabled="roundNo !== null && actualMaxRounds != null && roundNo >= actualMaxRounds"
            @click="setRound((roundNo || 0) + 1)"
          >→</button>
        </div>
        <span v-if="stats" class="stat"> {{ stats.node_count }} 个节点</span>
        <span v-if="stats" class="stat"> {{ stats.edge_count }} 条边</span>
        <!-- 图例 -->
        <div class="legend">
          <span v-for="(color, type) in activeLegend" :key="type" class="legend-item">
            <span class="legend-dot" :style="{ backgroundColor: color }"></span>
            {{ TYPE_LABEL[type] || type }}
          </span>
        </div>
      </div>
    </div>

    <div ref="cyContainer" class="cy-container"></div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onBeforeUnmount, nextTick } from 'vue'
import cytoscape from 'cytoscape'
import { api, type GraphData, type EntityItem } from '../services/api'

const props = defineProps<{
  projectId: string
  runId?: string | null
  maxRounds?: number
}>()

const emit = defineEmits<{
  selectEntity: [entity: EntityItem]
}>()

const COLOR_MAP: Record<string, string> = {
  person: '#6366f1', org: '#22c55e', place: '#f59e0b',
  event: '#ef4444', evidence: '#8b5cf6', resource: '#06b6d4',
  simulation_event: '#f97316',
}

const TYPE_LABEL: Record<string, string> = {
  person: '人物', org: '组织', place: '地点',
  event: '事件', evidence: '证据', resource: '资源',
  simulation_event: '推演事件',
}

const cyContainer = ref<HTMLDivElement | null>(null)
const stats = ref<{ node_count: number; edge_count: number } | null>(null)
const roundNo = ref<number | null>(null)
const actualMaxRounds = ref<number | null>(props.maxRounds ?? null)

let cyInstance: cytoscape.Core | null = null

const activeLegend = computed(() => {
  const entries = Object.entries(COLOR_MAP)
  if (props.runId) return entries
  return entries.filter(([type]) => type !== 'simulation_event')
})

async function fetchGraph(round: number | null): Promise<GraphData> {
  if (props.runId) {
    return round != null
      ? api.getSimulationRoundGraph(props.projectId, props.runId, round)
      : api.getSimulationGraph(props.projectId, props.runId)
  }
  return api.getGraph(props.projectId)
}

async function renderGraph() {
  if (!cyContainer.value) return

  const graphData = await fetchGraph(roundNo.value)
  stats.value = graphData.stats
  if (graphData.metadata?.round_no && roundNo.value === null) {
    actualMaxRounds.value = graphData.metadata.round_no as number
  }

  if (cyInstance) {
    cyInstance.destroy()
  }

  cyInstance = cytoscape({
    container: cyContainer.value,
    elements: [
      ...graphData.nodes.map((n) => ({
        data: { id: n.id, label: n.label, type: n.type, attrs: n.attrs },
      })),
      ...graphData.edges.map((e) => ({
        data: {
          id: e.id, source: e.source, target: e.target,
          label: e.type, weight: e.weight, attrs: e.attrs,
        },
      })),
    ],
    style: [
      {
        selector: 'node',
        style: {
          label: 'data(label)',
          'text-valign': 'bottom',
          'text-margin-y': 6,
          'font-size': 11,
          'color': '#334155',
          'background-color': (ele: cytoscape.NodeSingular) =>
            COLOR_MAP[ele.data('type')] || '#6366f1',
          'width': (ele: cytoscape.NodeSingular) =>
            ele.data('type') === 'simulation_event' ? 28 : 36,
          'height': (ele: cytoscape.NodeSingular) =>
            ele.data('type') === 'simulation_event' ? 28 : 36,
          'shape': (ele: cytoscape.NodeSingular) =>
            ele.data('type') === 'simulation_event' ? 'diamond' : 'ellipse',
          'border-width': 2,
          'border-color': '#e2e8f0',
        },
      },
      {
        selector: 'edge',
        style: {
          'width': 2,
          'line-color': (ele: cytoscape.EdgeSingular) => {
            const attrs = ele.data('attrs') || {}
            if (attrs.source_type === 'simulation_delta') return '#f59e0b'
            if (attrs.source_type === 'simulation_event') return '#f97316'
            return '#cbd5e1'
          },
          'target-arrow-color': '#cbd5e1',
          'target-arrow-shape': 'triangle',
          'curve-style': 'bezier',
          'label': 'data(label)',
          'font-size': 9,
          'color': '#94a3b8',
          'text-rotation': 'autorotate',
          'line-style': (ele: cytoscape.EdgeSingular) => {
            const attrs = ele.data('attrs') || {}
            return attrs.source_type === 'simulation_delta' ? 'dashed' : 'solid'
          },
        },
      },
      {
        selector: 'node:selected',
        style: {
          'border-width': 3,
          'border-color': '#6366f1',
        },
      },
    ],
    layout: { name: 'cose', animate: false, padding: 40 },
  })

  cyInstance.on('tap', 'node', async (evt) => {
    const nodeId = evt.target.id()
    if (String(nodeId).startsWith('event:')) return
    try {
      const entities = await api.listEntities(props.projectId)
      const entity = entities.find((e) => e.id === nodeId)
      if (entity) emit('selectEntity', entity)
    } catch { /* 静默 */ }
  })
}

function setRound(r: number | null) {
  roundNo.value = r
  nextTick(renderGraph)
}

onMounted(renderGraph)

onBeforeUnmount(() => {
  cyInstance?.destroy()
})

</script>

<style scoped>
.graph-view {
  display: flex;
  flex-direction: column;
  height: 100%;
  gap: 12px;
}

.graph-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

.title {
  margin: 0;
  font-size: 18px;
}

.controls {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
  font-size: 12px;
  color: #64748b;
}

.round-nav {
  display: flex;
  align-items: center;
  gap: 4px;
}
.round-nav button {
  padding: 3px 10px;
  border: 1px solid #e2e8f0;
  border-radius: 6px;
  background: white;
  cursor: pointer;
  font-size: 12px;
  color: #334155;
}
.round-nav button:hover:not(:disabled) {
  background: #f1f5f9;
}
.round-nav button:disabled {
  opacity: 0.3;
  cursor: not-allowed;
}
.round-nav button.active {
  background: #eff6ff;
  color: #2563eb;
  border-color: #bfdbfe;
}

.stat {
  font-size: 12px;
  color: #64748b;
}

.legend {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}
.legend-item {
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 11px;
}
.legend-dot {
  width: 10px;
  height: 10px;
  border-radius: 50%;
}

.cy-container {
  flex: 1;
  min-height: 400px;
  border-radius: 12px;
  border: 1px solid #e2e8f0;
  background: white;
}
</style>
