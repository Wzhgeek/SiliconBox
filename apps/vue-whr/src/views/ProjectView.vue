<template>
  <AppLayout>
    <div class="project-page">
      <div class="header">
        <div>
          <h1>项目列表</h1>
          <p class="desc">管理你的推演项目、案例分析和实验流程</p>
        </div>
        <div class="header-btns">
          <button
            v-if="activeTab === 'active'"
            class="recycle-btn"
            @click="activeTab = 'trash'; loadTrash()"
          >
            🗑 回收站
            <span v-if="trashCount > 0" class="trash-badge">{{ trashCount }}</span>
          </button>
          <button
            v-if="activeTab === 'trash'"
            class="recycle-btn"
            @click="activeTab = 'active'; loadProjects()"
          >
            ← 返回项目
          </button>
          <button class="create-btn" @click="router.push('/')">+ 新建项目</button>
        </div>
      </div>

      <!-- loading -->
      <div v-if="loading" class="loading-box">加载中...</div>

      <!-- 活跃项目列表 -->
      <template v-if="activeTab === 'active'">
        <div v-if="projects.length === 0" class="empty-box">
          <p>暂无项目，从首页创建一个吧</p>
          <button class="create-btn" @click="router.push('/')">去创建</button>
        </div>

        <div v-else class="project-grid">
          <div
            v-for="item in projects"
            :key="item.id"
            class="project-card"
          >
            <div class="card-main" @click="router.push(`/project/${item.id}`)">
              <div class="card-info">
                <h3>{{ item.name }}</h3>
                <div class="meta">
                  <span class="tag">{{ scenarioLabel(item.scenario_type) }}</span>
                  <span class="time">{{ formatDate(item.created_at) }}</span>
                </div>
              </div>
              <span class="arrow">→</span>
            </div>
            <p v-if="item.description" class="card-desc">{{ item.description }}</p>
            <div class="card-actions">
              <button
                class="delete-btn"
                title="移动到回收站"
                @click.stop="handleDelete(item)"
                :disabled="deleting === item.id"
              >
                {{ deleting === item.id ? '...' : '删除' }}
              </button>
            </div>
          </div>
        </div>
      </template>

      <!-- 回收站 -->
      <template v-if="activeTab === 'trash'">
        <div v-if="trashLoading" class="loading-box">加载中...</div>

        <div v-else-if="trashProjects.length === 0" class="empty-box">
          <p>回收站为空 🎉</p>
        </div>

        <div v-else class="trash-section">
          <div class="trash-header">
            <span>{{ trashProjects.length }} 个已归档项目</span>
            <button class="clear-all-btn" @click="handleClearAll" :disabled="clearingAll">
              {{ clearingAll ? '清空中...' : '彻底清空回收站' }}
            </button>
          </div>

          <div class="project-grid">
            <div
              v-for="item in trashProjects"
              :key="item.id"
              class="project-card trashed"
            >
              <div class="card-info">
                <h3>{{ item.name }}</h3>
                <div class="meta">
                  <span class="tag">{{ scenarioLabel(item.scenario_type) }}</span>
                  <span class="time">{{ formatDate(item.created_at) }}</span>
                </div>
              </div>
              <p v-if="item.description" class="card-desc">{{ item.description }}</p>
              <div class="card-actions">
                <button
                  class="restore-btn"
                  title="恢复项目"
                  @click="handleRestore(item)"
                  :disabled="restoring === item.id"
                >
                  {{ restoring === item.id ? '...' : '恢复' }}
                </button>
                <button
                  class="permanent-delete-btn"
                  title="彻底删除"
                  @click="handlePermanentDelete(item)"
                  :disabled="permanentDeleting === item.id"
                >
                  {{ permanentDeleting === item.id ? '...' : '彻底删除' }}
                </button>
              </div>
            </div>
          </div>
        </div>
      </template>
    </div>
  </AppLayout>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import AppLayout from '../components/Layout/AppLayout.vue'
import { api, type Project } from '../services/api'

const router = useRouter()

/* 标签页 */
const activeTab = ref<'active' | 'trash'>('active')

/* 活跃项目 */
const projects = ref<Project[]>([])
const loading = ref(true)
const deleting = ref<string | null>(null)

/* 回收站 */
const trashProjects = ref<Project[]>([])
const trashCount = ref(0)
const trashLoading = ref(false)
const restoring = ref<string | null>(null)
const permanentDeleting = ref<string | null>(null)
const clearingAll = ref(false)

function scenarioLabel(type: string): string {
  const map: Record<string, string> = {
    case_reasoning: '案件推理',
    social_opinion: '舆情推演',
  }
  return map[type] || type
}

function formatDate(dateStr: string): string {
  if (!dateStr) return ''
  return new Date(dateStr).toLocaleDateString('zh-CN')
}

async function loadProjects() {
  loading.value = true
  try {
    projects.value = await api.listProjects()
    // 顺带拉一下回收站数量
    const trashed = await api.listProjects('archived')
    trashCount.value = trashed.length
  } catch (err) {
    console.error('加载项目失败:', err)
  } finally {
    loading.value = false
  }
}

async function loadTrash() {
  trashLoading.value = true
  try {
    trashProjects.value = await api.listProjects('archived')
    trashCount.value = trashProjects.value.length
  } catch (err) {
    console.error('加载回收站失败:', err)
  } finally {
    trashLoading.value = false
  }
}

// 归档（移到回收站）
async function handleDelete(item: Project) {
  if (!confirm(`确定将「${item.name}」移动到回收站吗？`)) return
  deleting.value = item.id
  try {
    await api.deleteProject(item.id)
    projects.value = projects.value.filter((p) => p.id !== item.id)
    trashCount.value++
  } catch (err) {
    alert('删除失败: ' + String(err))
  } finally {
    deleting.value = null
  }
}

// 恢复
async function handleRestore(item: Project) {
  restoring.value = item.id
  try {
    await api.restoreProject(item.id)
    trashProjects.value = trashProjects.value.filter((p) => p.id !== item.id)
    trashCount.value = Math.max(0, trashCount.value - 1)
  } catch (err) {
    alert('恢复失败: ' + String(err))
  } finally {
    restoring.value = null
  }
}

// 彻底删除
async function handlePermanentDelete(item: Project) {
  if (!confirm(`确定彻底删除「${item.name}」吗？此操作不可撤销！`)) return
  permanentDeleting.value = item.id
  try {
    await api.permanentDeleteProject(item.id)
    trashProjects.value = trashProjects.value.filter((p) => p.id !== item.id)
    trashCount.value = Math.max(0, trashCount.value - 1)
  } catch (err) {
    alert('彻底删除失败: ' + String(err))
  } finally {
    permanentDeleting.value = null
  }
}

// 彻底清空回收站
async function handleClearAll() {
  if (!confirm(`确定彻底删除回收站中的 ${trashProjects.value.length} 个项目吗？此操作不可撤销！`)) return
  clearingAll.value = true
  try {
    const ids = [...trashProjects.value.map((p) => p.id)]
    for (const id of ids) {
      await api.permanentDeleteProject(id)
    }
    trashProjects.value = []
    trashCount.value = 0
  } catch (err) {
    alert('清空失败: ' + String(err))
  } finally {
    clearingAll.value = false
  }
}

onMounted(loadProjects)
</script>

<style scoped>
.project-page {
  display: flex;
  flex-direction: column;
  gap: 24px;
}

.header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
}

.header h1 { margin: 0; font-size: 24px; }
.desc { color: #64748b; margin-top: 6px; }

.header-btns {
  display: flex;
  gap: 10px;
  align-items: center;
}

.create-btn {
  background: #2563eb;
  color: white;
  border: none;
  padding: 10px 18px;
  border-radius: 8px;
  cursor: pointer;
  font-size: 14px;
}
.create-btn:hover { background: #1d4ed8; }

.recycle-btn {
  background: #f1f5f9;
  color: #475569;
  border: 1px solid #e2e8f0;
  padding: 9px 16px;
  border-radius: 8px;
  cursor: pointer;
  font-size: 13px;
  display: flex;
  align-items: center;
  gap: 6px;
  transition: all 0.15s;
}
.recycle-btn:hover { background: #e2e8f0; }

.trash-badge {
  background: #ef4444;
  color: white;
  font-size: 11px;
  padding: 2px 7px;
  border-radius: 999px;
  min-width: 20px;
  text-align: center;
}

.loading-box,
.empty-box {
  background: white;
  border-radius: 14px;
  padding: 48px;
  text-align: center;
  color: #64748b;
  box-shadow: 0 4px 16px rgba(15, 23, 42, 0.06);
}

.empty-box {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 16px;
}

.project-grid {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.project-card {
  background: white;
  border: 1px solid #e2e8f0;
  border-radius: 14px;
  padding: 16px 20px;
  box-shadow: 0 2px 8px rgba(15, 23, 42, 0.04);
  transition: all 0.15s;
}
.project-card.trashed {
  opacity: 0.7;
  border-style: dashed;
}

.card-main {
  display: flex;
  justify-content: space-between;
  align-items: center;
  cursor: pointer;
}
.card-main:hover .arrow {
  transform: translateX(4px);
  color: #2563eb;
}

.card-info h3 { margin: 0 0 6px 0; font-size: 15px; color: #0f172a; }

.arrow { color: #94a3b8; font-size: 18px; transition: all 0.2s; }

.meta { display: flex; gap: 12px; align-items: center; }
.tag {
  font-size: 12px;
  background: #eff6ff;
  color: #0369a1;
  padding: 3px 10px;
  border-radius: 6px;
}
.time { font-size: 12px; color: #94a3b8; }

.card-desc {
  margin: 10px 0;
  font-size: 13px;
  color: #64748b;
  line-height: 1.6;
}

.card-actions {
  display: flex;
  gap: 8px;
  margin-top: 10px;
  padding-top: 10px;
  border-top: 1px solid #f1f5f9;
}

.delete-btn {
  background: none;
  border: 1px solid #fecaca;
  color: #dc2626;
  padding: 5px 14px;
  border-radius: 6px;
  cursor: pointer;
  font-size: 12px;
  transition: all 0.15s;
}
.delete-btn:hover:not(:disabled) { background: #fef2f2; }
.delete-btn:disabled { opacity: 0.5; cursor: not-allowed; }

.restore-btn {
  background: none;
  border: 1px solid #bbf7d0;
  color: #16a34a;
  padding: 5px 14px;
  border-radius: 6px;
  cursor: pointer;
  font-size: 12px;
  transition: all 0.15s;
}
.restore-btn:hover:not(:disabled) { background: #f0fdf4; }
.restore-btn:disabled { opacity: 0.5; cursor: not-allowed; }

.permanent-delete-btn {
  background: none;
  border: 1px solid #fecaca;
  color: #dc2626;
  padding: 5px 14px;
  border-radius: 6px;
  cursor: pointer;
  font-size: 12px;
  transition: all 0.15s;
}
.permanent-delete-btn:hover:not(:disabled) { background: #fef2f2; }
.permanent-delete-btn:disabled { opacity: 0.5; cursor: not-allowed; }

/* 回收站 */
.trash-section {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.trash-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 14px;
  color: #64748b;
}

.clear-all-btn {
  background: #dc2626;
  color: white;
  border: none;
  padding: 8px 16px;
  border-radius: 8px;
  cursor: pointer;
  font-size: 13px;
}
.clear-all-btn:hover:not(:disabled) { background: #b91c1c; }
.clear-all-btn:disabled { opacity: 0.5; cursor: not-allowed; }
</style>
