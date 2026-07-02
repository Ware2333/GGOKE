<template>
  <div class="login-container">
    <div class="bg-layer">
      <div class="grid-container">
        <div v-for="tile in gridTiles" :key="tile.id" class="grid-tile">
          <div 
            class="tile-inner" 
            :class="{ flipping: tile.flipping, visible: tile.visible, noTransition: tile.noTransition }"
          >
            <div class="tile-front" :style="{ backgroundImage: 'url(' + tile.currentImage + ')' }"></div>
            <div class="tile-back" :style="{ backgroundImage: 'url(' + tile.nextImage + ')' }"></div>
          </div>
        </div>
      </div>
    </div>
    <div class="login-card">
      <h2 class="login-title">GGOKE</h2>
      <form @submit.prevent="handleLogin" class="login-form">
        <div class="form-item">
          <label>用户名</label>
          <input v-model="form.username" type="text" placeholder="请输入用户名" required />
        </div>
        <div class="form-item">
          <label>密码</label>
          <input v-model="form.password" type="password" placeholder="请输入密码" required />
        </div>
        <div class="form-item captcha-item">
          <label>验证码</label>
          <div class="captcha-row">
            <input v-model="form.captcha_code" type="text" placeholder="请输入验证码" maxlength="4" required />
            <img :src="captchaImage" alt="验证码" class="captcha-img" @click="refreshCaptcha" title="点击刷新" />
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

const bgImages = ref([])
const compressedImages = ref([])

async function loadBgImages() {
  try {
    const res = await fetch('/api/bg-images')
    const data = await res.json()
    if (data.code === 0) {
      bgImages.value = data.data.map(name => '/api/bg-images/' + name)
      await compressAllImages()
    }
  } catch (e) {
    console.error('加载背景图片列表失败', e)
  }
}

async function compressAllImages() {
  const promises = bgImages.value.map(url => compressImage(url))
  compressedImages.value = await Promise.all(promises)
}

async function compressImage(url) {
  return new Promise((resolve) => {
    const img = new Image()
    img.crossOrigin = 'anonymous'
    img.onload = () => {
      const canvas = document.createElement('canvas')
      const ctx = canvas.getContext('2d')
      const maxWidth = 400
      const maxHeight = 300
      
      let width = img.width
      let height = img.height
      
      if (width > maxWidth) {
        height = (maxWidth / width) * height
        width = maxWidth
      }
      if (height > maxHeight) {
        width = (maxHeight / height) * width
        height = maxHeight
      }
      
      canvas.width = width
      canvas.height = height
      ctx.drawImage(img, 0, 0, width, height)
      
      resolve(canvas.toDataURL('image/jpeg', 0.7))
    }
    img.onerror = () => {
      resolve(url)
    }
    img.src = url
  })
}

function randInt(min, max) {
  return Math.floor(Math.random() * (max - min + 1)) + min
}

function shuffleArray(array) {
  const arr = [...array]
  for (let i = arr.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1))
    const temp = arr[i]
    arr[i] = arr[j]
    arr[j] = temp
  }
  return arr
}

const GRID_COLS = 6
const GRID_ROWS = 4
const TOTAL_TILES = GRID_COLS * GRID_ROWS
const REVEAL_INTERVAL = 500
const FLIP_COUNT = 3

const gridTiles = ref([])
let timers = []

function getImages() {
  return compressedImages.value.length > 0 ? compressedImages.value : bgImages.value
}

function initGrid() {
  if (bgImages.value.length === 0) return
  
  const shuffledImages = shuffleArray(getImages())
  let imageIdx = 0
  
  gridTiles.value = []
  for (let row = 0; row < GRID_ROWS; row++) {
    for (let col = 0; col < GRID_COLS; col++) {
      const currentImage = shuffledImages[imageIdx % shuffledImages.length]
      gridTiles.value.push({
        id: row + '-' + col,
        row,
        col,
        currentImage,
        nextImage: currentImage,
        flipping: false,
        flipped: false,
        visible: false
      })
      imageIdx++
    }
  }
  
  startRevealAnimation()
}

function startRevealAnimation() {
  let revealedCount = 0
  
  const revealTimer = setInterval(() => {
    if (revealedCount < TOTAL_TILES) {
      gridTiles.value[revealedCount].visible = true
      revealedCount++
    } else {
      clearInterval(revealTimer)
      startRandomFlips()
    }
  }, REVEAL_INTERVAL)
  
  timers.push(revealTimer)
}

function startRandomFlips() {
  scheduleNextFlipRound()
}

function scheduleNextFlipRound() {
  const delay = randInt(5000, 10000)
  
  const timer = setTimeout(() => {
    flipRandomTiles()
    scheduleNextFlipRound()
  }, delay)
  
  timers.push(timer)
}

function flipRandomTiles() {
  const visibleTiles = gridTiles.value.filter(tile => tile.visible && !tile.flipping)
  if (visibleTiles.length === 0) return
  
  const tilesToFlip = shuffleArray(visibleTiles).slice(0, FLIP_COUNT)
  
  tilesToFlip.forEach(tile => {
    const availableImages = getImages().filter(img => img !== tile.currentImage)
    if (availableImages.length > 0) {
      tile.nextImage = availableImages[randInt(0, availableImages.length - 1)]
    }
    
    tile.flipping = true
    
    setTimeout(() => {
      tile.currentImage = tile.nextImage
      tile.nextImage = tile.currentImage
      tile.noTransition = true
      tile.flipping = false
      
      setTimeout(() => {
        tile.noTransition = false
      }, 50)
    }, 600)
  })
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
  if (compressedImages.value.length === 0 && bgImages.value.length > 0) {
    compressedImages.value = [...bgImages.value]
  }
  initGrid()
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

.grid-container {
  width: 100%;
  height: 100%;
  display: grid;
  grid-template-columns: repeat(6, 1fr);
  grid-template-rows: repeat(4, 1fr);
  gap: 4px;
  padding: 4px;
}

.grid-tile {
  perspective: 1000px;
  border-radius: 6px;
  overflow: hidden;
}

.tile-inner {
  position: relative;
  width: 100%;
  height: 100%;
  transition: transform 0.6s cubic-bezier(0.4, 0.0, 0.2, 1), opacity 0.5s ease-out;
  transform-style: preserve-3d;
  opacity: 0;
  transform: scale(0.8) rotateY(0deg);
}

.tile-inner.visible {
  opacity: 1;
  transform: scale(1) rotateY(0deg);
}

.tile-inner.flipping {
  transition: transform 0.6s cubic-bezier(0.4, 0.0, 0.2, 1);
  transform: rotateY(180deg);
}

.tile-inner.noTransition {
  transition: none !important;
}

.tile-front,
.tile-back {
  position: absolute;
  width: 100%;
  height: 100%;
  backface-visibility: hidden;
  background-size: cover;
  background-position: center;
}

.tile-back {
  transform: rotateY(180deg);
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
