<template>
  <div class="layout">
    <!-- 左侧菜单 -->
    <aside class="sidebar">
      <router-link to="/" class="logo-link">
        <h2 class="logo">Silicon Sandbox</h2>
      </router-link>

      <nav class="menu">
        <router-link to="/" :class="{ active: isExact('/') }">首页</router-link>
        <router-link to="/project" :class="{ active: isExact('/project') }">项目管理</router-link>
        <router-link
          v-if="currentProjectId"
          :to="`/project/${currentProjectId}`"
          :class="{ active: route.path.startsWith('/project/') }"
        >
          项目工作台
        </router-link>
        <router-link to="/import" :class="{ active: isExact('/import') }">材料导入</router-link>
        <router-link to="/graph" :class="{ active: isExact('/graph') }">世界图谱</router-link>
        <router-link to="/simulation" :class="{ active: isExact('/simulation') }">模拟运行</router-link>
        <router-link to="/report" :class="{ active: isExact('/report') }">结果报告</router-link>
        <router-link to="/branches" :class="{ active: isExact('/branches') }">分支出对比</router-link>
      </nav>
    </aside>

    <!-- 右侧内容 -->
    <main class="main">
      <slot />
    </main>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { RouterLink, useRoute } from 'vue-router'

const route = useRoute()

const currentProjectId = computed(() => {
  if (route.path.startsWith('/project/')) {
    return route.params.id as string
  }
  return null
})

function isExact(path: string): boolean {
  return route.path === path
}
</script>

<style scoped>
.layout {
  display: flex;
  min-height: 100vh;
  background: #f5f7fb;
}

.sidebar {
  width: 220px;
  background: linear-gradient(180deg, #0f172a, #111827);
  color: white;
  padding: 24px 16px;
  box-sizing: border-box;
  flex-shrink: 0;
}

.logo-link {
  text-decoration: none;
}

.logo {
  font-size: 20px;
  font-weight: bold;
  margin-bottom: 24px;
  color: white;
}

.menu {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.menu a {
  color: #cbd5f5;
  text-decoration: none;
  padding: 10px 12px;
  border-radius: 8px;
  transition: all 0.2s;
  display: block;
  font-size: 14px;
}

.menu a:hover {
  background: #1f2937;
}

.menu a.active {
  background: #2563eb;
  color: white;
}

.main {
  flex: 1;
  padding: 24px;
  box-sizing: border-box;
  overflow-y: auto;
}
</style>
