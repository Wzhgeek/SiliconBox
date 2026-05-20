<template>
  <div class="agents-view">
    <h2 class="title">Agent 角色列表 <span class="count">({{ agents.length }})</span></h2>

    <div v-if="loading" class="loading">加载中...</div>

    <div v-else-if="agents.length === 0" class="empty">
      <p>暂未初始化 Agent，请先执行抽取和初始化步骤</p>
    </div>

    <div v-else class="agent-grid">
      <div
        v-for="agent in agents"
        :key="agent.id"
        class="agent-card"
        :class="{ expanded: expandedId === agent.id }"
        @click="toggleExpand(agent.id)"
      >
        <div class="agent-header">
          <div class="agent-info">
            <span class="role-badge" :class="roleColor(agent.role_type)">{{ roleLabel(agent.role_type) }}</span>
            <span class="agent-name">{{ agent.persona_json?.entity_name || agent.id.slice(0, 8) }}</span>
            <span class="agent-status" :class="agent.status === 'active' ? 'active' : ''">{{ agent.status }}</span>
          </div>
        </div>

        <div v-if="expandedId === agent.id" class="agent-body">
          <div class="info-row">
            <span class="info-label">目标</span>
            <div class="tags">
              <span v-for="g in agent.goals_json" :key="g" class="tag tag-blue">{{ g }}</span>
            </div>
          </div>
          <div class="info-row">
            <span class="info-label">信念</span>
            <div class="tags">
              <span v-for="b in agent.beliefs_json" :key="b" class="tag tag-purple">{{ b }}</span>
            </div>
          </div>
          <div class="info-row">
            <span class="info-label">性格</span>
            <div class="tags">
              <span v-for="t in agent.traits_json" :key="t" class="tag tag-amber">{{ t }}</span>
            </div>
          </div>
          <div class="info-row">
            <span class="info-label">行动空间</span>
            <div class="tags">
              <span v-for="a in agent.action_space_json" :key="a" class="tag tag-green">{{ a }}</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { api, type AgentItem } from '../services/api'

const props = defineProps<{ projectId: string }>()

const agents = ref<AgentItem[]>([])
const loading = ref(true)
const expandedId = ref<string | null>(null)

function toggleExpand(id: string) {
  expandedId.value = expandedId.value === id ? null : id
}

function roleLabel(role: string): string {
  const map: Record<string, string> = {
    investigator: '调查者',
    witness: '证人',
    suspect: '嫌疑人',
    official: '官方',
    opinion_leader: '意见领袖',
    spreader: '传播者',
  }
  return map[role] || role
}

function roleColor(role: string): string {
  const map: Record<string, string> = {
    investigator: 'role-blue',
    witness: 'role-amber',
    suspect: 'role-red',
    official: 'role-indigo',
    opinion_leader: 'role-purple',
    spreader: 'role-green',
  }
  return map[role] || 'role-gray'
}

onMounted(async () => {
  try {
    agents.value = await api.listAgents(props.projectId)
  } catch (err) {
    console.error('加载Agent失败:', err)
  } finally {
    loading.value = false
  }
})
</script>

<style scoped>
.agents-view {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.title {
  margin: 0;
  font-size: 18px;
}
.count {
  color: #94a3b8;
  font-weight: 400;
}

.loading, .empty {
  color: #94a3b8;
  text-align: center;
  padding: 40px;
}

.agent-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
  gap: 12px;
}

.agent-card {
  background: white;
  border: 1px solid #e2e8f0;
  border-radius: 12px;
  cursor: pointer;
  transition: all 0.15s;
}
.agent-card:hover {
  border-color: #93c5fd;
}
.agent-card.expanded {
  border-color: #93c5fd;
  box-shadow: 0 2px 8px rgba(37, 99, 235, 0.08);
}

.agent-header {
  padding: 16px;
}

.agent-info {
  display: flex;
  align-items: center;
  gap: 8px;
}

.role-badge {
  font-size: 11px;
  padding: 3px 10px;
  border-radius: 999px;
  font-weight: 500;
}
.role-blue { background: #dbeafe; color: #1d4ed8; }
.role-amber { background: #fef3c7; color: #b45309; }
.role-red { background: #fee2e2; color: #dc2626; }
.role-indigo { background: #e0e7ff; color: #4338ca; }
.role-purple { background: #ede9fe; color: #7c3aed; }
.role-green { background: #dcfce7; color: #16a34a; }
.role-gray { background: #f1f5f9; color: #64748b; }

.agent-name {
  font-size: 14px;
  font-weight: 500;
  color: #0f172a;
}

.agent-status {
  font-size: 11px;
  color: #94a3b8;
  margin-left: auto;
}
.agent-status.active { color: #22c55e; }

.agent-body {
  padding: 0 16px 16px;
  border-top: 1px solid #f1f5f9;
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding-top: 12px;
}

.info-row {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.info-label {
  font-size: 11px;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: #94a3b8;
}

.tags {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}

.tag {
  font-size: 11px;
  padding: 2px 8px;
  border-radius: 4px;
}
.tag-blue { background: #eff6ff; color: #2563eb; }
.tag-purple { background: #f5f3ff; color: #7c3aed; }
.tag-amber { background: #fffbeb; color: #d97706; }
.tag-green { background: #f0fdf4; color: #16a34a; }
</style>
