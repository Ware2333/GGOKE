<template>
  <div class="page-container">
    <div class="page-header">
      <input v-model="keyword" class="search-input" placeholder="搜索昵称或手机号" @keyup.enter="handleSearch" />
      <button class="btn-primary" @click="loadUsers">刷新</button>
    </div>

    <div class="table-wrapper">
      <table class="data-table">
        <thead>
          <tr>
            <th>头像</th>
            <th>昵称</th>
            <th>手机号</th>
            <th>OpenID</th>
            <th>注册时间</th>
            <th>操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="user in users" :key="user.id">
            <td>
              <img v-if="user.avatar_url" :src="user.avatar_url" class="avatar" />
              <span v-else class="no-avatar">无</span>
            </td>
            <td>{{ user.nick_name || '未设置' }}</td>
            <td>{{ user.phone || '未绑定' }}</td>
            <td class="openid-cell">{{ user.openid }}</td>
            <td>{{ user.create_time || '-' }}</td>
            <td class="actions">
              <button class="btn-link" @click="openResetDialog(user)">重置密码</button>
              <button class="btn-link btn-danger" @click="handleDelete(user.id)">删除</button>
            </td>
          </tr>
        </tbody>
      </table>

      <div v-if="!users.length" class="empty">暂无小程序用户</div>
    </div>

    <!-- 分页 -->
    <div class="pagination">
      <span class="pagination-info">共 {{ total }} 条</span>
      <button :disabled="page <= 1" @click="changePage(page - 1)">上一页</button>
      <span class="pagination-current">{{ page }} / {{ totalPages }}</span>
      <button :disabled="page >= totalPages" @click="changePage(page + 1)">下一页</button>
    </div>

    <!-- 重置密码弹窗 -->
    <div v-if="showResetDialog" class="modal-overlay" @click.self="closeResetDialog">
      <div class="modal">
        <h3>重置密码 - {{ resetUser.nick_name || '用户' }}</h3>
        <form @submit.prevent="handleResetPassword" class="modal-form">
          <div class="form-row">
            <label>新密码 *</label>
            <input 
              v-model="resetForm.password" 
              type="password" 
              placeholder="请输入新密码"
              required
            />
          </div>

          <div class="modal-actions">
            <button type="button" class="btn-cancel" @click="closeResetDialog">取消</button>
            <button type="submit" class="btn-primary" :disabled="resetting">
              {{ resetting ? '重置中...' : '确定' }}
            </button>
          </div>
        </form>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import api from '../api'

const users = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(10)
const keyword = ref('')

const showResetDialog = ref(false)
const resetting = ref(false)
const resetUser = ref({})
const resetForm = ref({ password: '' })

const totalPages = computed(() => Math.ceil(total.value / pageSize.value) || 1)

async function loadUsers() {
  try {
    const res = await api.get('/wx-admin/users', {
      params: {
        page: page.value,
        page_size: pageSize.value,
        keyword: keyword.value
      }
    })
    if (res.code === 0) {
      users.value = res.data.list
      total.value = res.data.total
    }
  } catch (e) {
    console.error('加载小程序用户失败', e)
  }
}

function changePage(p) {
  page.value = p
  loadUsers()
}

function handleSearch() {
  page.value = 1
  loadUsers()
}

async function handleDelete(id) {
  if (!confirm('确定要删除该用户吗？')) return
  try {
    const res = await api.delete(`/wx-admin/users/${id}`)
    if (res.code === 0) {
      alert('删除成功')
      loadUsers()
    } else {
      alert(res.msg || '删除失败')
    }
  } catch (e) {
    alert('删除失败')
  }
}

function openResetDialog(user) {
  resetUser.value = user
  resetForm.value = { password: '' }
  showResetDialog.value = true
}

function closeResetDialog() {
  showResetDialog.value = false
}

async function handleResetPassword() {
  if (!resetForm.value.password) {
    alert('请输入新密码')
    return
  }
  resetting.value = true
  try {
    const res = await api.put(`/wx-admin/users/${resetUser.value.id}/reset-password`, {
      password: resetForm.value.password
    })
    if (res.code === 0) {
      alert('密码重置成功')
      closeResetDialog()
    } else {
      alert(res.msg || '重置失败')
    }
  } catch (e) {
    alert('操作失败')
  } finally {
    resetting.value = false
  }
}

onMounted(() => {
  loadUsers()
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
  gap: 12px;
  margin-bottom: 20px;
}

.search-input {
  padding: 10px 12px;
  border: 1px solid #d9d9d9;
  border-radius: 8px;
  font-size: 14px;
  width: 250px;
}

.btn-primary {
  padding: 10px 20px;
  background: #1890ff;
  color: white;
  border: none;
  border-radius: 8px;
  cursor: pointer;
  font-size: 14px;
  margin-left: auto;
}

.btn-primary:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.table-wrapper {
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

.avatar {
  width: 40px;
  height: 40px;
  border-radius: 50%;
  object-fit: cover;
}

.no-avatar {
  color: #999;
  font-size: 12px;
}

.openid-cell {
  font-family: monospace;
  font-size: 12px;
  color: #666;
  max-width: 200px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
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

.btn-danger {
  color: #ff4d4f;
}

.empty {
  text-align: center;
  padding: 40px;
  color: #999;
}

.pagination {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-top: 20px;
  justify-content: flex-end;
}

.pagination-info {
  font-size: 14px;
  color: #666;
}

.pagination button {
  padding: 6px 14px;
  border: 1px solid #d9d9d9;
  background: white;
  border-radius: 6px;
  cursor: pointer;
  font-size: 14px;
}

.pagination button:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}

.pagination button:not(:disabled):hover {
  border-color: #1890ff;
  color: #1890ff;
}

.pagination-current {
  font-size: 14px;
  color: #333;
}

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
  border-radius: 12px;
  padding: 24px;
  width: 90%;
  max-width: 400px;
}

.modal h3 {
  margin: 0 0 20px;
  color: #333;
}

.modal-form {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.form-row {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.form-row label {
  font-size: 14px;
  color: #333;
  font-weight: 500;
}

.form-row input {
  padding: 10px 12px;
  border: 1px solid #d9d9d9;
  border-radius: 8px;
  font-size: 14px;
  outline: none;
}

.form-row input:focus {
  border-color: #1890ff;
}

.modal-actions {
  display: flex;
  justify-content: flex-end;
  gap: 12px;
  margin-top: 8px;
}

.btn-cancel {
  padding: 10px 20px;
  background: white;
  color: #666;
  border: 1px solid #d9d9d9;
  border-radius: 8px;
  cursor: pointer;
  font-size: 14px;
}

.btn-cancel:hover {
  border-color: #1890ff;
  color: #1890ff;
}
</style>
