<template>
  <div class="page-container">
    <div class="page-header">
      <input v-model="keyword" class="search-input" placeholder="搜索用户名" @keyup.enter="handleSearch" />
      <button class="btn-primary" @click="openAddDialog">新增用户</button>
    </div>

    <div class="table-wrapper">
      <table class="data-table">
        <thead>
          <tr>
            <th>ID</th>
            <th>用户名</th>
            <th>创建时间</th>
            <th>更新时间</th>
            <th>操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="user in users" :key="user.id">
            <td>{{ user.id }}</td>
            <td>{{ user.user_name }}</td>
            <td>{{ user.create_time || '-' }}</td>
            <td>{{ user.update_time || '-' }}</td>
            <td class="actions">
              <button class="btn-link" @click="openEditDialog(user)">编辑</button>
              <button class="btn-link" @click="openResetDialog(user)">重置密码</button>
              <button class="btn-link btn-danger" @click="handleDelete(user.id)">删除</button>
            </td>
          </tr>
        </tbody>
      </table>

      <div v-if="!users.length" class="empty">暂无用户数据</div>
    </div>

    <!-- 分页 -->
    <div class="pagination">
      <span class="pagination-info">共 {{ total }} 条</span>
      <button :disabled="page <= 1" @click="changePage(page - 1)">上一页</button>
      <span class="pagination-current">{{ page }} / {{ totalPages }}</span>
      <button :disabled="page >= totalPages" @click="changePage(page + 1)">下一页</button>
    </div>

    <!-- 弹窗 -->
    <div v-if="showDialog" class="modal-overlay" @click.self="closeDialog">
      <div class="modal">
        <h3>{{ isEdit ? '编辑用户' : '新增用户' }}</h3>
        <form @submit.prevent="handleSubmit" class="modal-form">
          <div class="form-row">
            <label>用户名 *</label>
            <input v-model="form.user_name" required placeholder="请输入用户名" />
          </div>

          <div class="form-row">
            <label>密码</label>
            <input 
              v-model="form.password" 
              type="password" 
              :placeholder="isEdit ? '留空则不修改密码' : '请输入密码'" 
            />
          </div>

          <div class="modal-actions">
            <button type="button" class="btn-cancel" @click="closeDialog">取消</button>
            <button type="submit" class="btn-primary" :disabled="submitting">
              {{ submitting ? '提交中...' : '确定' }}
            </button>
          </div>
        </form>
      </div>
    </div>

    <!-- 重置密码弹窗 -->
    <div v-if="showResetDialog" class="modal-overlay" @click.self="closeResetDialog">
      <div class="modal">
        <h3>重置密码 - {{ resetUser.user_name }}</h3>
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
import { getUserList, createUser, updateUser, deleteUser } from '../api/user'

const users = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(10)
const keyword = ref('')
const showDialog = ref(false)
const isEdit = ref(false)
const submitting = ref(false)
const editId = ref(null)

const showResetDialog = ref(false)
const resetting = ref(false)
const resetUser = ref({})
const resetForm = ref({ password: '' })

const form = ref({ user_name: '', password: '' })

const totalPages = computed(() => Math.ceil(total.value / pageSize.value) || 1)

async function loadUsers() {
  try {
    const res = await getUserList({ page: page.value, page_size: pageSize.value, keyword: keyword.value })
    if (res.code === 0) {
      users.value = res.data.list
      total.value = res.data.total
    }
  } catch (e) {
    console.error('加载用户失败', e)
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

function openAddDialog() {
  isEdit.value = false
  editId.value = null
  form.value = { user_name: '', password: '' }
  showDialog.value = true
}

function openEditDialog(user) {
  isEdit.value = true
  editId.value = user.id
  form.value = { user_name: user.user_name, password: '' }
  showDialog.value = true
}

function closeDialog() {
  showDialog.value = false
}

async function handleSubmit() {
  submitting.value = true
  try {
    if (isEdit.value) {
      const res = await updateUser(editId.value, form.value)
      if (res.code === 0) {
        alert('更新成功')
        closeDialog()
        loadUsers()
      } else {
        alert(res.msg)
      }
    } else {
      const res = await createUser(form.value)
      if (res.code === 0) {
        alert('创建成功')
        closeDialog()
        loadUsers()
      } else {
        alert(res.msg)
      }
    }
  } catch (e) {
    alert('操作失败')
  } finally {
    submitting.value = false
  }
}

async function handleDelete(id) {
  if (!confirm('确定要删除此用户吗？')) return
  try {
    const res = await deleteUser(id)
    if (res.code === 0) {
      alert('删除成功')
      loadUsers()
    } else {
      alert(res.msg)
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
    const res = await updateUser(resetUser.value.id, { password: resetForm.value.password })
    if (res.code === 0) {
      alert('密码重置成功')
      closeResetDialog()
    } else {
      alert(res.msg)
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
  width: 200px;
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
  color: #666;
  font-weight: 500;
}

.form-row input {
  padding: 10px 12px;
  border: 1px solid #d9d9d9;
  border-radius: 8px;
  font-size: 14px;
}

.form-row input:focus {
  outline: none;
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
  border: 1px solid #d9d9d9;
  background: white;
  border-radius: 8px;
  cursor: pointer;
  font-size: 14px;
}
</style>
