<template>
  <div class="login-container">
    <!-- 动态背景 -->
    <div class="bg-layer">
      <div
        v-for="tile in activeTiles"
        :key="tile.id"
        class="bg-tile"
        :class="{ 'tile-in': tile.phase === 'in', 'tile-out': tile.phase === 'out' }"
        :style="getTileStyle(tile)"
      ></div>
    </div>

    <div class="login-card">
      <h2 class="login-title">GGOKE</h2>
      
      <form @submit.prevent="handleLogin" class="login-form">
        <div class="form-item">
          <label>用户名</label>
          <input 
            v-model="form.username" 
            type="text" 
            placeholder="请输入用户名"
            required
          />
        </div>
        
        <div class="form-item">
          <label>密码</label>
          <input 
            v-model="form.password" 
            type="password" 
            placeholder="请输入密码"
            required
          />
        </div>
        
        <div class="form-item captcha-item">
          <label>验证码</label>
          <div class="captcha-row">
            <input 
              v-model="form.captcha_code" 
              type="text" 
              placeholder="请输入验证码"
              maxlength="4"
              required
            />
            <img 
              :src="captchaImage" 
              alt="验证码" 
              class="captcha-img"
              @click="refreshCaptcha"
              title="点击刷新"
            />
          </div>
        </div>
        
        <div v-if="errorMsg" class="error-msg">{{ errorMsg }}</div>
        
        <button type="submit" class="login-btn" :disabled="loading">
          {{ loading ? '登录中...' : '登 录' }}
        </button>
      </form>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import { getCaptcha, login } from '../api/auth'

// 背景图片列表 - 从后端API动态获取，新增照片无需改代码
const bgImages = ref([])

async function loadBgImages() {
  try {
    const res = await fetch('/api/bg-images')
    const data = await res.json()
    if (data.code === 0) {
      bgImages.value = data.data.map(name => `/api/bg-images/${name}`)
    }
  } catch (e) {
    console.error('加载背景图片列表失败', e)
  }
}

const activeTiles = ref([])
let tileIdCounter = 0
let timers = []

// 随机整数 [min, max]
function randInt(min, max) {
  return Math.floor(Math.random() * (max - min + 1)) + min
}

// 创建一个独立方块，完全随机
function spawnTile() {
  const id = ++tileIdCounter
  const size = randInt(80, 200)
  const x = randInt(0, Math.max(0, window.innerWidth - size))
  const y = randInt(0, Math.max(0, window.innerHeight - size))
  const imageIndex = randInt(0, Math.max(0, bgImages.value.length - 1))

  const tile = {
    id,
    x,
    y,
    size,
    imageIndex,
    phase: 'in'
  }

  activeTiles.value.push(tile)

  // 每个方块独立随机停留 3-6 秒后淡出
  const duration = randInt(3000, 6000)
  const fadeOutTimer = setTimeout(() => {
    tile.phase = 'out'
    const removeTimer = setTimeout(() => {
      activeTiles.value = activeTiles.value.filter(t => t.id !== id)
    }, 3000)
    timers.push(removeTimer)
  }, duration)

  timers.push(fadeOutTimer)
}

// 持续随机生成方块，每次间隔 300-1200ms
function scheduleNextTile() {
  const delay = randInt(300, 1200)
  const timer = setTimeout(() => {
    if (bgImages.value.length > 0) {
      spawnTile()
    }
    scheduleNextTile()
  }, delay)
  timers.push(timer)
}

function getTileStyle(tile) {
  return {
    left: `${tile.x}px`,
    top: `${tile.y}px`,
    width: `${tile.size}px`,
    height: `${tile.size}px`,
    backgroundImage: `url(${bgImages.value[tile.imageIndex]})`,
    backgroundSize: 'cover',
    backgroundPosition: 'center'
  }
}

const router = useRouter()
const emit = defineEmits(['login-success'])

const form = ref({
  username: '',
  password: '',
  captcha_id: '',
  captcha_code: ''
})

const captchaImage = ref('')
const errorMsg = ref('')
const loading = ref(false)

async function refreshCaptcha() {
  try {
    const res = await getCaptcha()
    if (res.code === 0) {
      form.value.captcha_id = res.data.captcha_id
      captchaImage.value = res.data.image
      form.value.captcha_code = ''
    }
  } catch (e) {
    console.error('获取验证码失败', e)
  }
}

async function handleLogin() {
  errorMsg.value = ''
  loading.value = true
  
  try {
    const res = await login(form.value)
    if (res.code === 0) {
      localStorage.setItem('token', res.data.token)
      localStorage.setItem('username', res.data.username)
      emit('login-success')
      router.push('/')
    } else {
      errorMsg.value = res.msg
      refreshCaptcha()
    }
  } catch (e) {
    errorMsg.value = e.msg || '登录失败，请重试'
    refreshCaptcha()
  } finally {
    loading.value = false
  }
}

onMounted(async () => {
  refreshCaptcha()
  await loadBgImages()

  // 持续随机生成方块，不再成批出现
  scheduleNextTile()
})

onUnmounted(() => {
  timers.forEach(t => clearTimeout(t))
})
</script>

<style scoped>
.login-container {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 100vh;
  padding: 20px;
  background: #1a1a2e;
  overflow: hidden;
}

.bg-layer {
  position: absolute;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  pointer-events: none;
  z-index: 1;
}

.bg-tile {
  position: absolute;
  border-radius: 10px;
  opacity: 0;
  background-size: cover;
  background-position: center;
}

.bg-tile.tile-in {
  animation: tileFadeIn 1.2s ease forwards;
}

.bg-tile.tile-out {
  animation: tileFadeOut 3s ease forwards;
}

@keyframes tileFadeIn {
  0% {
    opacity: 0;
    transform: scale(0.8);
  }
  100% {
    opacity: 0.55;
    transform: scale(1);
  }
}

@keyframes tileFadeOut {
  0% {
    opacity: 0.55;
    transform: scale(1);
  }
  100% {
    opacity: 0;
    transform: scale(1.05);
  }
}

.login-card {
  position: relative;
  z-index: 10;
  background: rgba(255, 255, 255, 0.95);
  backdrop-filter: blur(10px);
  border-radius: 12px;
  padding: 40px;
  width: 100%;
  max-width: 400px;
  box-shadow: 0 20px 60px rgba(0, 0, 0, 0.3);
}

.login-title {
  text-align: center;
  margin-bottom: 30px;
  color: #333;
  font-size: 24px;
}

.login-form {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.form-item {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.form-item label {
  font-size: 14px;
  color: #666;
  font-weight: 500;
}

.form-item input {
  padding: 12px 16px;
  border: 1px solid #ddd;
  border-radius: 8px;
  font-size: 14px;
  transition: border-color 0.2s;
}

.form-item input:focus {
  outline: none;
  border-color: #667eea;
}

.captcha-row {
  display: flex;
  gap: 12px;
  align-items: center;
}

.captcha-row input {
  flex: 1;
  min-width: 0;
}

.captcha-img {
  height: 44px;
  width: 120px;
  border-radius: 6px;
  cursor: pointer;
  border: none;
  background: transparent;
  flex-shrink: 0;
  object-fit: contain;
}

.error-msg {
  color: #e74c3c;
  font-size: 14px;
  text-align: center;
  padding: 8px;
  background: #fdf0ef;
  border-radius: 6px;
}

.login-btn {
  padding: 14px;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  color: white;
  border: none;
  border-radius: 8px;
  font-size: 16px;
  font-weight: 500;
  cursor: pointer;
  transition: opacity 0.2s;
}

.login-btn:hover:not(:disabled) {
  opacity: 0.9;
}

.login-btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}
</style>
