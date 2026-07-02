<template>
  <div class="dashboard">
    <div class="welcome-card">
      <h2>欢迎使用GGOKE</h2>
      <p>当前用户：{{ username }}</p>
    </div>

    <!-- 图片概览 -->
    <div class="image-overview">
      <h3 class="section-title">图片概览</h3>
      <div v-if="groups.length === 0" class="empty-tip">暂无图片分组</div>
      <div v-else class="group-carousel-list">
        <div v-for="group in groups" :key="group.group_id" class="carousel-card">
          <div class="carousel-header">
            <span class="group-name">{{ group.group_name }}</span>
            <span class="image-count">{{ group.image_count }} 张</span>
          </div>
          <div class="carousel-container">
            <button
              v-if="group.images.length > 1"
              class="carousel-btn prev"
              @click="prevImage(group.group_id)"
            >
              &#8249;
            </button>
            <div class="carousel-images">
              <img
                v-for="(img, idx) in group.images"
                :key="img.id"
                :src="img.thumb_url || img.file_url"
                :alt="img.file_name"
                :class="{ active: idx === currentIndexes[group.group_id] }"
              />
            </div>
            <button
              v-if="group.images.length > 1"
              class="carousel-btn next"
              @click="nextImage(group.group_id)"
            >
              &#8250;
            </button>
          </div>
          <div class="carousel-dots">
            <span
              v-for="(img, idx) in group.images"
              :key="idx"
              class="dot"
              :class="{ active: idx === currentIndexes[group.group_id] }"
              @click="goToImage(group.group_id, idx)"
            ></span>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted, onUnmounted } from 'vue'
import api from '../api'

const username = localStorage.getItem('username') || ''
const groups = ref([])
const currentIndexes = reactive({})
let timers = []

async function loadOverview() {
  try {
    const res = await api.get('/file/dashboard/overview')
    if (res.code === 0) {
      groups.value = res.data
      // 初始化索引
      for (const g of res.data) {
        currentIndexes[g.group_id] = 0
      }
      // 启动自动轮播
      startAutoPlay()
    }
  } catch (e) {
    console.error('加载图片概览失败', e)
  }
}

function startAutoPlay() {
  // 清除旧定时器
  timers.forEach(t => clearInterval(t))
  timers = []
  
  for (const g of groups.value) {
    if (g.images.length > 1) {
      const timer = setInterval(() => {
        nextImage(g.group_id)
      }, 3000 + Math.random() * 2000) // 3-5秒随机间隔，避免同步切换
      timers.push(timer)
    }
  }
}

function prevImage(groupId) {
  const group = groups.value.find(g => g.group_id === groupId)
  if (!group || group.images.length <= 1) return
  currentIndexes[groupId] = (currentIndexes[groupId] - 1 + group.images.length) % group.images.length
}

function nextImage(groupId) {
  const group = groups.value.find(g => g.group_id === groupId)
  if (!group || group.images.length <= 1) return
  currentIndexes[groupId] = (currentIndexes[groupId] + 1) % group.images.length
}

function goToImage(groupId, idx) {
  currentIndexes[groupId] = idx
}

onMounted(() => {
  loadOverview()
})

onUnmounted(() => {
  timers.forEach(t => clearInterval(t))
})
</script>

<style scoped>
.dashboard {
  display: flex;
  flex-direction: column;
  gap: 24px;
}

.welcome-card {
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  color: white;
  padding: 32px;
  border-radius: 12px;
}

.welcome-card h2 {
  margin: 0 0 8px;
}

.welcome-card p {
  margin: 0;
  opacity: 0.9;
}

.image-overview {
  background: white;
  padding: 24px;
  border-radius: 12px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.06);
}

.section-title {
  margin: 0 0 20px;
  font-size: 18px;
  color: #333;
}

.empty-tip {
  text-align: center;
  padding: 40px;
  color: #999;
}

.group-carousel-list {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
  gap: 20px;
}

.carousel-card {
  border: 1px solid #e8e8e8;
  border-radius: 12px;
  overflow: hidden;
}

.carousel-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 12px 16px;
  background: #fafafa;
  border-bottom: 1px solid #e8e8e8;
}

.group-name {
  font-weight: 500;
  color: #333;
}

.image-count {
  font-size: 13px;
  color: #999;
}

.carousel-container {
  position: relative;
  height: 200px;
  overflow: hidden;
}

.carousel-images {
  width: 100%;
  height: 100%;
  position: relative;
}

.carousel-images img {
  position: absolute;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  object-fit: cover;
  opacity: 0;
  transition: opacity 0.5s ease;
}

.carousel-images img.active {
  opacity: 1;
}

.carousel-btn {
  position: absolute;
  top: 50%;
  transform: translateY(-50%);
  width: 32px;
  height: 32px;
  border-radius: 50%;
  background: rgba(0, 0, 0, 0.3);
  color: white;
  border: none;
  font-size: 20px;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 1;
  transition: background 0.2s;
}

.carousel-btn:hover {
  background: rgba(0, 0, 0, 0.5);
}

.carousel-btn.prev {
  left: 8px;
}

.carousel-btn.next {
  right: 8px;
}

.carousel-dots {
  display: flex;
  justify-content: center;
  gap: 6px;
  padding: 10px;
  background: #fafafa;
  border-top: 1px solid #e8e8e8;
}

.dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #d9d9d9;
  cursor: pointer;
  transition: background 0.2s;
}

.dot.active {
  background: #1890ff;
}
</style>
