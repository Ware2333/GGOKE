<template>
  <div class="page-container">
    <!-- 分组列表页面 -->
    <div v-if="!currentGroup">
      <div class="page-header">
        <h2 class="page-title">文件分组</h2>
        <button class="btn-primary" @click="showCreateDialog = true">新建分组</button>
        <button class="btn-primary" @click="showUploadDialog = true">上传文件</button>
      </div>

      <div class="group-table">
        <table class="data-table">
          <thead>
            <tr>
              <th>ID</th>
              <th>分组名称</th>
              <th>文件数量</th>
              <th>创建时间</th>
              <th>操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="g in groups" :key="g.id">
              <td>{{ g.id }}</td>
              <td>{{ g.group_name }}</td>
              <td>{{ g.file_count }}</td>
              <td>{{ g.create_time || '-' }}</td>
              <td class="actions">
                <button class="btn-view" @click="viewGroup(g)">查看</button>
                <button class="btn-link" @click="editGroup(g)">编辑</button>
                <button class="btn-link btn-danger" @click="deleteGroup(g.id)">删除</button>
              </td>
            </tr>
          </tbody>
        </table>
        <div v-if="!groups.length" class="empty">暂无分组数据</div>
      </div>
    </div>

    <!-- 分组详情页面 -->
    <div v-else>
      <div class="page-header">
        <button class="btn-back" @click="currentGroup = null">← 返回</button>
        <h2 class="page-title">{{ currentGroup.group_name }}</h2>
        <button class="btn-primary" @click="showDetailUploadDialog = true">上传文件</button>
      </div>

      <div class="file-grid">
        <div v-for="f in files" :key="f.id" class="file-card">
          <div class="file-preview">
            <img v-if="f.is_image === 1" :src="f.thumb_url || f.file_url" :alt="f.file_name" />
            <div v-else class="file-icon">📄</div>
          </div>
          <div class="file-info">
            <span class="file-name" :title="f.file_name">{{ f.file_name }}</span>
            <span class="file-size">{{ formatSize(f.file_size) }}</span>
          </div>
          <div class="file-visibility">
            <label class="visibility-switch">
              <input type="checkbox" :checked="f.is_public === 1" @change="toggleVisibility(f, $event)" />
              <span class="slider"></span>
              <span class="label-text">{{ f.is_public === 1 ? '公开' : '仅自己可见' }}</span>
            </label>
          </div>
          <div class="file-actions">
            <a :href="f.file_url" target="_blank" class="btn-link">查看</a>
            <button class="btn-link btn-danger" @click="deleteFile(f.id)">删除</button>
          </div>
        </div>
      </div>

      <div v-if="files.length === 0" class="empty-state">暂无文件</div>

      <!-- 分页 -->
      <div class="pagination">
        <span class="pagination-info">共 {{ total }} 条</span>
        <button :disabled="page <= 1" @click="changePage(page - 1)">上一页</button>
        <span class="pagination-current">{{ page }} / {{ totalPages }}</span>
        <button :disabled="page >= totalPages" @click="changePage(page + 1)">下一页</button>
      </div>
    </div>

    <!-- 上传对话框（分组列表页 - 需要选择分组） -->
    <div v-if="showUploadDialog" class="modal-overlay" @click.self="closeUploadDialog">
      <div class="modal modal-upload">
        <h3>上传文件</h3>
        
        <div class="form-row">
          <label>分组名称 *</label>
          <select v-model="uploadForm.group_id" class="form-select">
            <option value="">请选择分组</option>
            <option v-for="g in groups" :key="g.id" :value="g.id">{{ g.group_name }}</option>
          </select>
        </div>

        <div
          class="drop-zone"
          :class="{ 'drag-over': isDragOver }"
          @dragover.prevent="isDragOver = true"
          @dragleave.prevent="isDragOver = false"
          @drop.prevent="handleDrop"
          @click="triggerFileInput"
        >
          <div class="drop-icon">📁</div>
          <p class="drop-text">点击或拖拽文件到此处上传</p>
          <p class="drop-hint">支持图片格式，最多上传5张</p>
          <input
            ref="fileInput"
            type="file"
            multiple
            accept="image/*"
            @change="handleFileSelect"
            style="display: none"
          />
        </div>

        <!-- 预览已选文件 -->
        <div v-if="uploadFiles.length" class="file-preview-list">
          <div v-for="(f, i) in uploadFiles" :key="i" class="preview-item">
            <img :src="f.preview" :alt="f.name" />
            <button class="remove-btn" @click="removeFile(i)">×</button>
          </div>
        </div>

        <div class="modal-actions">
          <button class="btn-cancel" @click="closeUploadDialog">取消</button>
          <button class="btn-primary" @click="handleUpload" :disabled="uploading || !canUpload">
            {{ uploading ? '上传中...' : '确定上传' }}
          </button>
        </div>
      </div>
    </div>

    <!-- 上传对话框（分组详情页 - 直接上传到当前分组） -->
    <div v-if="showDetailUploadDialog" class="modal-overlay" @click.self="closeDetailUploadDialog">
      <div class="modal modal-upload">
        <h3>上传文件 - {{ currentGroup?.group_name }}</h3>

        <div
          class="drop-zone"
          :class="{ 'drag-over': isDetailDragOver }"
          @dragover.prevent="isDetailDragOver = true"
          @dragleave.prevent="isDetailDragOver = false"
          @drop.prevent="handleDetailDrop"
          @click="triggerDetailFileInput"
        >
          <div class="drop-icon">📁</div>
          <p class="drop-text">点击或拖拽文件到此处上传</p>
          <p class="drop-hint">支持图片格式，最多上传5张</p>
          <input
            ref="detailFileInput"
            type="file"
            multiple
            accept="image/*"
            @change="handleDetailFileSelect"
            style="display: none"
          />
        </div>

        <!-- 预览已选文件 -->
        <div v-if="detailUploadFiles.length" class="file-preview-list">
          <div v-for="(f, i) in detailUploadFiles" :key="i" class="preview-item">
            <img :src="f.preview" :alt="f.name" />
            <button class="remove-btn" @click="removeDetailFile(i)">×</button>
          </div>
        </div>

        <div class="modal-actions">
          <button class="btn-cancel" @click="closeDetailUploadDialog">取消</button>
          <button class="btn-primary" @click="handleDetailUpload" :disabled="detailUploading || detailUploadFiles.length === 0">
            {{ detailUploading ? '上传中...' : '确定上传' }}
          </button>
        </div>
      </div>
    </div>

    <!-- 编辑分组对话框 -->
    <div v-if="showEditDialog" class="modal-overlay" @click.self="closeEditDialog">
      <div class="modal">
        <h3>{{ editingGroup ? '编辑分组' : '新建分组' }}</h3>
        <div class="form-row">
          <label>分组名称 *</label>
          <input v-model="groupName" class="form-input" placeholder="请输入分组名称" />
        </div>
        <div class="modal-actions">
          <button class="btn-cancel" @click="closeEditDialog">取消</button>
          <button class="btn-primary" @click="saveGroup">保存</button>
        </div>
      </div>
    </div>

    <!-- 新建分组对话框 -->
    <div v-if="showCreateDialog" class="modal-overlay" @click.self="closeCreateDialog">
      <div class="modal">
        <h3>新建分组</h3>
        <div class="form-row">
          <label>分组名称 *</label>
          <input v-model="newGroupName" class="form-input" placeholder="请输入分组名称" />
        </div>
        <div class="modal-actions">
          <button class="btn-cancel" @click="closeCreateDialog">取消</button>
          <button class="btn-primary" @click="createGroup">保存</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import api from '../api'

const groups = ref([])
const files = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const currentGroup = ref(null)

const showUploadDialog = ref(false)
const showDetailUploadDialog = ref(false)
const showEditDialog = ref(false)
const showCreateDialog = ref(false)
const editingGroup = ref(null)
const groupName = ref('')
const newGroupName = ref('')
const uploading = ref(false)
const isDragOver = ref(false)
const uploadFiles = ref([])
const fileInput = ref(null)
// 详情页上传
const detailUploading = ref(false)
const isDetailDragOver = ref(false)
const detailUploadFiles = ref([])
const detailFileInput = ref(null)

const uploadForm = ref({ group_id: '' })

const totalPages = computed(() => Math.max(1, Math.ceil(total.value / pageSize.value)))
const canUpload = computed(() => uploadForm.value.group_id && uploadFiles.value.length > 0)

async function loadGroups() {
  try {
    const res = await api.get('/file/group/list')
    if (res.code === 0) groups.value = res.data
  } catch (e) {
    console.error('加载分组失败', e)
  }
}

async function loadFiles() {
  if (!currentGroup.value) return
  try {
    const params = { page: page.value, page_size: pageSize.value, group_id: currentGroup.value.id, is_image: 1 }
    const res = await api.get('/file/list', { params })
    if (res.code === 0) {
      files.value = res.data.list
      total.value = res.data.total
    }
  } catch (e) {
    console.error('加载文件失败', e)
  }
}

function viewGroup(g) {
  currentGroup.value = g
  page.value = 1
  loadFiles()
}

function changePage(p) {
  page.value = p
  loadFiles()
}

function formatSize(bytes) {
  if (!bytes) return '0 B'
  const units = ['B', 'KB', 'MB', 'GB']
  let i = 0
  let size = bytes
  while (size >= 1024 && i < units.length - 1) {
    size /= 1024
    i++
  }
  return `${size.toFixed(1)} ${units[i]}`
}

// 上传相关
function triggerFileInput() {
  fileInput.value?.click()
}

function handleFileSelect(e) {
  const fileList = Array.from(e.target.files)
  addFiles(fileList)
  e.target.value = ''
}

function handleDrop(e) {
  isDragOver.value = false
  const fileList = Array.from(e.dataTransfer.files)
  addFiles(fileList)
}

function addFiles(fileList) {
  const imageFiles = fileList.filter(f => f.type.startsWith('image/'))
  const remaining = 5 - uploadFiles.value.length
  const toAdd = imageFiles.slice(0, remaining)
  
  toAdd.forEach(file => {
    const reader = new FileReader()
    reader.onload = (e) => {
      uploadFiles.value.push({
        file,
        name: file.name,
        preview: e.target.result
      })
    }
    reader.readAsDataURL(file)
  })
  
  if (imageFiles.length > remaining) {
    alert(`最多只能上传5张图片，已自动选择前${remaining}张`)
  }
}

function removeFile(index) {
  uploadFiles.value.splice(index, 1)
}

async function handleUpload() {
  if (!uploadForm.value.group_id) {
    alert('请选择分组')
    return
  }
  if (uploadFiles.value.length === 0) {
    alert('请选择文件')
    return
  }

  uploading.value = true
  const formData = new FormData()
  formData.append('group_id', uploadForm.value.group_id)
  uploadFiles.value.forEach(item => {
    formData.append('files', item.file)
  })

  try {
    const res = await api.post('/file/upload', formData, {
      headers: { 'Content-Type': 'multipart/form-data' }
    })
    if (res.code === 0) {
      alert(res.msg)
      closeUploadDialog()
      loadGroups()
      if (currentGroup.value) loadFiles()
    }
  } catch (err) {
    alert('上传失败')
  } finally {
    uploading.value = false
  }
}

function closeUploadDialog() {
  showUploadDialog.value = false
  uploadForm.value = { group_id: '' }
  uploadFiles.value = []
  isDragOver.value = false
}

// 详情页上传相关
function triggerDetailFileInput() {
  detailFileInput.value?.click()
}

function handleDetailFileSelect(e) {
  const fileList = Array.from(e.target.files)
  addDetailFiles(fileList)
  e.target.value = ''
}

function handleDetailDrop(e) {
  isDetailDragOver.value = false
  const fileList = Array.from(e.dataTransfer.files)
  addDetailFiles(fileList)
}

function addDetailFiles(fileList) {
  const imageFiles = fileList.filter(f => f.type.startsWith('image/'))
  const remaining = 5 - detailUploadFiles.value.length
  const toAdd = imageFiles.slice(0, remaining)
  
  toAdd.forEach(file => {
    const reader = new FileReader()
    reader.onload = (e) => {
      detailUploadFiles.value.push({
        file,
        name: file.name,
        preview: e.target.result
      })
    }
    reader.readAsDataURL(file)
  })
  
  if (imageFiles.length > remaining) {
    alert(`最多只能上传5张图片，已自动选择前${remaining}张`)
  }
}

function removeDetailFile(index) {
  detailUploadFiles.value.splice(index, 1)
}

async function handleDetailUpload() {
  if (!currentGroup.value) {
    alert('请先选择分组')
    return
  }
  if (detailUploadFiles.value.length === 0) {
    alert('请选择文件')
    return
  }

  detailUploading.value = true
  const formData = new FormData()
  formData.append('group_id', currentGroup.value.id)
  detailUploadFiles.value.forEach(item => {
    formData.append('files', item.file)
  })

  try {
    const res = await api.post('/file/upload', formData, {
      headers: { 'Content-Type': 'multipart/form-data' }
    })
    if (res.code === 0) {
      alert(res.msg)
      closeDetailUploadDialog()
      loadGroups()
      loadFiles()
    }
  } catch (err) {
    alert('上传失败')
  } finally {
    detailUploading.value = false
  }
}

function closeDetailUploadDialog() {
  showDetailUploadDialog.value = false
  detailUploadFiles.value = []
  isDetailDragOver.value = false
}

// 分组编辑
function editGroup(g) {
  editingGroup.value = g
  groupName.value = g.group_name
  showEditDialog.value = true
}

function closeEditDialog() {
  showEditDialog.value = false
  editingGroup.value = null
  groupName.value = ''
}

async function saveGroup() {
  if (!groupName.value.trim()) {
    alert('分组名称不能为空')
    return
  }
  try {
    if (editingGroup.value) {
      const res = await api.put(`/file/group/${editingGroup.value.id}`, {
        group_name: groupName.value
      })
      if (res.code === 0) {
        closeEditDialog()
        loadGroups()
      }
    }
  } catch (e) {
    alert('保存失败')
  }
}

function closeCreateDialog() {
  showCreateDialog.value = false
  newGroupName.value = ''
}

async function createGroup() {
  if (!newGroupName.value.trim()) {
    alert('分组名称不能为空')
    return
  }
  try {
    const res = await api.post('/file/group', { group_name: newGroupName.value })
    if (res.code === 0) {
      closeCreateDialog()
      loadGroups()
    }
  } catch (e) {
    alert('创建失败')
  }
}

async function deleteGroup(id) {
  if (!confirm('确定删除该分组及其所有文件吗？')) return
  try {
    const res = await api.delete(`/file/group/${id}`)
    if (res.code === 0) {
      if (currentGroup.value?.id === id) currentGroup.value = null
      loadGroups()
      loadFiles()
    }
  } catch (e) {
    alert('删除失败')
  }
}

async function deleteFile(id) {
  if (!confirm('确定删除该文件吗？')) return
  try {
    const res = await api.delete(`/file/${id}`)
    if (res.code === 0) {
      loadFiles()
      loadGroups()
    }
  } catch (e) {
    alert('删除失败')
  }
}

async function toggleVisibility(file, event) {
  const isPublic = event.target.checked ? 1 : 0
  try {
    const res = await api.put(`/file/${file.id}/visibility`, { is_public: isPublic })
    if (res.code === 0) {
      file.is_public = isPublic
    } else {
      alert(res.msg)
      event.target.checked = !event.target.checked
    }
  } catch (e) {
    alert('更新失败')
    event.target.checked = !event.target.checked
  }
}

onMounted(() => {
  loadGroups()
})
</script>

<style scoped>
.page-container {
  background: white;
  border-radius: 12px;
  padding: 24px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.06);
}

.page-header {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 20px;
}

.page-title {
  margin: 0;
  font-size: 18px;
  color: #333;
  flex: 1;
}

.btn-back {
  padding: 8px 16px;
  border: 1px solid #d9d9d9;
  background: white;
  border-radius: 8px;
  cursor: pointer;
  font-size: 14px;
  color: #666;
}

.btn-back:hover {
  border-color: #1890ff;
  color: #1890ff;
}

/* 表格样式 */
.group-table {
  overflow-x: auto;
}

.data-table {
  width: 100%;
  border-collapse: collapse;
}

.data-table th,
.data-table td {
  padding: 12px;
  text-align: left;
  border-bottom: 1px solid #eee;
  font-size: 14px;
}

.data-table th {
  background: #fafafa;
  color: #666;
  font-weight: 500;
}

.actions {
  display: flex;
  gap: 8px;
}

.btn-link {
  padding: 4px 8px;
  border: none;
  background: none;
  color: #1890ff;
  cursor: pointer;
  font-size: 14px;
}

.btn-link:hover {
  text-decoration: underline;
}

.btn-link.btn-danger {
  color: #ff4d4f;
}

.btn-view {
  padding: 4px 12px;
  border: 1px solid #1890ff;
  background: white;
  color: #1890ff;
  border-radius: 4px;
  cursor: pointer;
  font-size: 13px;
}

.btn-view:hover {
  background: #1890ff;
  color: white;
}

.empty {
  text-align: center;
  padding: 40px;
  color: #999;
}

/* 文件网格 */
.file-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(160px, 1fr));
  gap: 16px;
}

.file-card {
  border: 1px solid #e8e8e8;
  border-radius: 8px;
  overflow: hidden;
  transition: box-shadow 0.2s;
}

.file-card:hover {
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.1);
}

.file-preview {
  height: 120px;
  background: #f5f5f5;
  display: flex;
  align-items: center;
  justify-content: center;
  overflow: hidden;
}

.file-preview img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.file-icon {
  font-size: 48px;
}

.file-info {
  padding: 10px;
}

.file-name {
  display: block;
  font-size: 13px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  margin-bottom: 4px;
}

.file-size {
  font-size: 12px;
  color: #999;
}

.file-visibility {
  padding: 0 10px 8px;
  display: flex;
  align-items: center;
}

.visibility-switch {
  display: flex;
  align-items: center;
  gap: 6px;
  cursor: pointer;
  user-select: none;
}

.visibility-switch input {
  display: none;
}

.slider {
  width: 32px;
  height: 18px;
  background: #ccc;
  border-radius: 9px;
  position: relative;
  transition: background 0.3s;
  flex-shrink: 0;
}

.slider::after {
  content: '';
  position: absolute;
  width: 14px;
  height: 14px;
  background: white;
  border-radius: 50%;
  top: 2px;
  left: 2px;
  transition: transform 0.3s;
}

.visibility-switch input:checked + .slider {
  background: #1890ff;
}

.visibility-switch input:checked + .slider::after {
  transform: translateX(14px);
}

.label-text {
  font-size: 12px;
  color: #666;
  white-space: nowrap;
}

.file-actions {
  display: flex;
  border-top: 1px solid #e8e8e8;
}

.file-actions .btn-link {
  flex: 1;
  padding: 8px;
  text-align: center;
  text-decoration: none;
}

.file-actions .btn-link + .btn-link {
  border-left: 1px solid #e8e8e8;
}

.empty-state {
  text-align: center;
  padding: 60px 0;
  color: #999;
}

/* 分页 */
.pagination {
  display: flex;
  justify-content: center;
  align-items: center;
  gap: 12px;
  margin-top: 20px;
}

.pagination-info {
  font-size: 14px;
  color: #666;
}

.pagination button {
  padding: 6px 16px;
  border: 1px solid #d9d9d9;
  border-radius: 6px;
  background: white;
  cursor: pointer;
}

.pagination button:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.pagination-current {
  font-size: 14px;
  color: #333;
}

/* 模态框 */
.modal-overlay {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(0, 0, 0, 0.45);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 1000;
}

.modal {
  background: white;
  padding: 24px;
  border-radius: 12px;
  width: 400px;
  max-width: 90vw;
}

.modal h3 {
  margin: 0 0 16px;
  color: #333;
}

.modal-upload {
  width: 500px;
}

.form-row {
  margin-bottom: 16px;
}

.form-row label {
  display: block;
  font-size: 14px;
  color: #666;
  font-weight: 500;
  margin-bottom: 6px;
}

.form-input,
.form-select {
  width: 100%;
  padding: 10px;
  border: 1px solid #e0e0e0;
  border-radius: 8px;
  font-size: 14px;
  box-sizing: border-box;
}

.form-input:focus,
.form-select:focus {
  outline: none;
  border-color: #1890ff;
}

/* 拖拽上传区域 */
.drop-zone {
  border: 2px dashed #d9d9d9;
  border-radius: 8px;
  padding: 32px;
  text-align: center;
  cursor: pointer;
  transition: all 0.2s;
  background: #fafafa;
}

.drop-zone:hover,
.drop-zone.drag-over {
  border-color: #1890ff;
  background: #e6f7ff;
}

.drop-icon {
  font-size: 48px;
  margin-bottom: 8px;
}

.drop-text {
  font-size: 14px;
  color: #333;
  margin: 0 0 4px;
}

.drop-hint {
  font-size: 12px;
  color: #999;
  margin: 0;
}

/* 文件预览列表 */
.file-preview-list {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
  margin-top: 16px;
}

.preview-item {
  position: relative;
  width: 80px;
  height: 80px;
  border-radius: 8px;
  overflow: hidden;
}

.preview-item img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.remove-btn {
  position: absolute;
  top: 2px;
  right: 2px;
  width: 20px;
  height: 20px;
  border-radius: 50%;
  background: rgba(0, 0, 0, 0.6);
  color: white;
  border: none;
  cursor: pointer;
  font-size: 14px;
  line-height: 1;
  display: flex;
  align-items: center;
  justify-content: center;
}

.modal-actions {
  display: flex;
  justify-content: flex-end;
  gap: 12px;
  margin-top: 20px;
}

.btn-cancel {
  padding: 10px 20px;
  border: 1px solid #d9d9d9;
  background: white;
  border-radius: 8px;
  cursor: pointer;
  font-size: 14px;
}

.btn-cancel:hover {
  border-color: #1890ff;
  color: #1890ff;
}

.btn-primary {
  padding: 10px 20px;
  background: #1890ff;
  color: white;
  border: none;
  border-radius: 8px;
  cursor: pointer;
  font-size: 14px;
}

.btn-primary:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}
</style>