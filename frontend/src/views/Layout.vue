<template>
  <div class="layout">
    <!-- 左侧菜单 -->
    <aside class="sidebar" :class="{ collapsed: isCollapsed }">
      <div class="logo">
        <span v-if="!isCollapsed">GGOKE</span>
        <span v-else>M</span>
      </div>

      <nav class="menu">
        <template v-for="item in menuItems" :key="item.id">
          <!-- 有子菜单：显示分组 -->
          <div v-if="item.children && item.children.length" class="menu-group">
            <div class="menu-group-title" @click="toggleGroup(item.id)">
              <span class="menu-icon">{{ item.icon }}</span>
              <span v-if="!isCollapsed" class="menu-text">{{ item.menu_name }}</span>
              <span v-if="!isCollapsed" class="menu-arrow" :class="{ expanded: expandedGroups.has(item.id) }">▼</span>
            </div>
            <div v-show="expandedGroups.has(item.id) && !isCollapsed" class="menu-children">
              <div
                v-for="child in item.children"
                :key="child.id"
                class="menu-item menu-child"
                :class="{ active: currentPath === child.path }"
                @click="navigate(child.path)"
              >
                <span class="menu-icon">{{ child.icon }}</span>
                <span class="menu-text">{{ child.menu_name }}</span>
              </div>
            </div>
          </div>
          <!-- 无子菜单：直接显示 -->
          <div
            v-else
            class="menu-item"
            :class="{ active: currentPath === item.path }"
            @click="navigate(item.path)"
          >
            <span class="menu-icon">{{ item.icon }}</span>
            <span v-if="!isCollapsed" class="menu-text">{{ item.menu_name }}</span>
          </div>
        </template>
      </nav>

      <div class="sidebar-footer">
        <button class="collapse-btn" @click="toggleCollapse">
          {{ isCollapsed ? '→' : '←' }}
        </button>
      </div>
    </aside>

    <!-- 右侧内容 -->
    <main class="main">
      <header class="header">
        <h3 class="page-title">{{ currentTitle }}</h3>
        <div class="header-right">
          <span class="username">{{ username }}</span>
          <button class="btn-logout" @click="handleLogout">退出</button>
        </div>
      </header>

      <div class="content">
        <router-view />
      </div>
    </main>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { getUserMenus } from '../api/auth'

const router = useRouter()
const route = useRoute()

const isCollapsed = ref(false)
const username = ref(localStorage.getItem('username') || '')
const menuItems = ref([])
const expandedGroups = ref(new Set())

const currentPath = computed(() => route.path)
const currentTitle = computed(() => route.meta.title || '')

function navigate(path) {
  if (path) router.push(path)
}

function toggleCollapse() {
  isCollapsed.value = !isCollapsed.value
}

function toggleGroup(id) {
  if (expandedGroups.value.has(id)) {
    expandedGroups.value.delete(id)
  } else {
    expandedGroups.value.add(id)
  }
}

function handleLogout() {
  localStorage.removeItem('token')
  localStorage.removeItem('username')
  router.push('/login')
}

async function loadMenus() {
  try {
    const res = await getUserMenus()
    if (res.code === 0) {
      menuItems.value = res.data
      // 默认展开有子菜单的分组
      res.data.forEach(item => {
        if (item.children && item.children.length) {
          expandedGroups.value.add(item.id)
        }
      })
    }
  } catch (e) {
    console.error('加载菜单失败', e)
  }
}

onMounted(() => {
  loadMenus()
})
</script>

<style scoped>
.layout {
  display: flex;
  height: 100vh;
  background: #f0f2f5;
}

.sidebar {
  width: 220px;
  background: #001529;
  color: white;
  display: flex;
  flex-direction: column;
  transition: width 0.3s;
  flex-shrink: 0;
}

.sidebar.collapsed {
  width: 64px;
}

.logo {
  height: 64px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 18px;
  font-weight: bold;
  border-bottom: 1px solid rgba(255, 255, 255, 0.1);
}

.menu {
  flex: 1;
  padding: 12px 0;
  overflow-y: auto;
}

.menu-group-title {
  display: flex;
  align-items: center;
  padding: 12px 20px;
  cursor: pointer;
  color: rgba(255, 255, 255, 0.65);
  transition: all 0.2s;
}

.menu-group-title:hover {
  color: white;
  background: rgba(255, 255, 255, 0.08);
}

.menu-arrow {
  margin-left: auto;
  font-size: 10px;
  transition: transform 0.2s;
}

.menu-arrow.expanded {
  transform: rotate(180deg);
}

.menu-children {
  background: rgba(0, 0, 0, 0.15);
}

.menu-item {
  display: flex;
  align-items: center;
  padding: 12px 20px;
  cursor: pointer;
  color: rgba(255, 255, 255, 0.65);
  transition: all 0.2s;
}

.menu-item:hover {
  color: white;
  background: rgba(255, 255, 255, 0.08);
}

.menu-item.active {
  color: white;
  background: #1890ff;
}

.menu-child {
  padding-left: 44px;
  font-size: 14px;
}

.menu-icon {
  font-size: 16px;
  width: 24px;
  text-align: center;
}

.menu-text {
  margin-left: 10px;
  white-space: nowrap;
}

.sidebar-footer {
  border-top: 1px solid rgba(255, 255, 255, 0.1);
  padding: 12px;
}

.collapse-btn {
  width: 100%;
  padding: 8px;
  background: transparent;
  border: none;
  color: rgba(255, 255, 255, 0.65);
  cursor: pointer;
  font-size: 14px;
}

.collapse-btn:hover {
  color: white;
}

.main {
  flex: 1;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.header {
  height: 64px;
  background: white;
  padding: 0 24px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  box-shadow: 0 1px 4px rgba(0, 0, 0, 0.08);
}

.page-title {
  margin: 0;
  color: #333;
  font-size: 18px;
}

.header-right {
  display: flex;
  align-items: center;
  gap: 16px;
}

.username {
  color: #666;
  font-size: 14px;
}

.btn-logout {
  padding: 6px 16px;
  border: 1px solid #d9d9d9;
  background: white;
  border-radius: 6px;
  cursor: pointer;
  font-size: 14px;
  color: #666;
}

.btn-logout:hover {
  color: #ff4d4f;
  border-color: #ff4d4f;
}

.content {
  flex: 1;
  padding: 24px;
  overflow-y: auto;
}
</style>
