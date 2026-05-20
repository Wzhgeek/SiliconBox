<template>
  <AppLayout>
    <div class="page">
      <div class="header"><h1>结果报告</h1></div>
      <p class="desc">请在项目工作台中查看报告，或选择一个已有项目。</p>
      <div class="projects">
        <button v-for="p in projects" :key="p.id" class="proj-btn" @click="router.push(`/project/${p.id}`)">
          {{ p.name }}
        </button>
      </div>
    </div>
  </AppLayout>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import AppLayout from '../components/Layout/AppLayout.vue'
import { api, type Project } from '../services/api'

const router = useRouter()
const projects = ref<Project[]>([])

onMounted(async () => {
  try { projects.value = await api.listProjects() } catch { /* */ }
})
</script>

<style scoped>
.page { display: flex; flex-direction: column; gap: 16px; }
.desc { color: #64748b; }
.projects { display: flex; flex-direction: column; gap: 8px; }
.proj-btn {
  text-align: left;
  padding: 12px 16px;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  background: white;
  cursor: pointer;
}
.proj-btn:hover { border-color: #93c5fd; }
</style>
