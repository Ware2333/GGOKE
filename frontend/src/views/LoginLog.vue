<template>
  <div class="page-container">
    <div class="page-header">
      <select v-model="userType" class="filter-select" @change="handleFilter">
        <option value="">全部类型</option>
        <option value="admin">后台用户</option>
        <option value="wx_user">小程序用户</option>
      </select>
      <input v-model="keyword" class="search-input" placeholder="搜索用户名或IP" @keyup.enter="handleSearch" />
      <button class="btn-primary" @click="loadLogs">刷新</button>
    </div>

    <div class="table-wrapper">
      <table class="data-table">
        <thead>
          <tr>
            <th>用户类型</th>
            <th>用户名</th>
            <th>登录方式</th>
            <th>登录IP</th>
            <th>状态</th>
            <th>信息</th>
            <th>登录时间</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="log in logs" :key="log.id">
            <td>
              <span :class="['tag', log.user_type === 'admin' ? 'tag-blue' : 'tag-green']">
                {{ log.user_type === 'admin' ? '后台用户' : '小程序用户' }}
              </span>
            </td>
            <td>{{ log.user_name || '-' }}</td>
            <td>
              <span class="login-type">
                {{ loginTypeText(log.login_type) }}
              </span>
            </td>
            <td class="ip-cell">{{ log.ip || '-' }}</td>
            <td>
              <span :class="['tag', log.status === 1 ? 'tag-green' : 'tag-red']">
                {{ log.status === 1 ? '成功' : '失败' }}
              </span>
            </td>
            <td class="message-cell" :title="log.message">{{ log.message || '-' }}</td>
            <td>{{ log.create_time || '-' }}</td>
          </tr>
        </tbody>
      </table>

      <div v-if="!logs.length" class="empty">暂无登录日志</div>
    </div>

    <!-- 分页 -->
    <div class="pagination">
      <span class="pagination-info">共 {{ total }} 条</span>
      <button :disabled="page <= 1" @click="changePage(page - 1)">上一页</button>
      <span class="pagination-current">{{ page }} / {{ totalPages }}</span>
      <button :disabled="page >= totalPages" @click="changePage(page + 1)">下一页</button>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import api from '../api'

const logs = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(10)
const userType = ref('')
const keyword = ref('')

const totalPages = computed(() => Math.ceil(total.value / pageSize.value) || 1)

function loginTypeText(type) {
  return {
    'password': '密码登录',
    'wx_code': '微信授权',
    'phone': '手机号登录'
  }[type] || type || '-'
}

async function loadLogs() {
  try {
    const params = {
      page: page.value,
      page_size: pageSize.value
    }
    if (userType.value) params.user_type = userType.value
    if (keyword.value) params.keyword = keyword.value

    const res = await api.get('/wx-admin/login-logs', { params })
    if (res.code === 0) {
      logs.value = res.data.list
      total.value = res.data.total
    }
  } catch (e) {
    console.error('加载登录日志失败', e)
  }
}

function changePage(p) {
  page.value = p
  loadLogs()
}

function handleSearch() {
  page.value = 1
  loadLogs()
}

function handleFilter() {
  page.value = 1
  loadLogs()
}

onMounted(() => {
  loadLogs()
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

.filter-select {
  padding: 10px 12px;
  border: 1px solid #d9d9d9;
  border-radius: 8px;
  font-size: 14px;
  background: white;
  cursor: pointer;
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

.tag {
  display: inline-block;
  padding: 2px 8px;
  border-radius: 4px;
  font-size: 12px;
}

.tag-blue {
  background: #e6f7ff;
  color: #1890ff;
  border: 1px solid #91d5ff;
}

.tag-green {
  background: #f6ffed;
  color: #52c41a;
  border: 1px solid #b7eb8f;
}

.tag-red {
  background: #fff2f0;
  color: #ff4d4f;
  border: 1px solid #ffccc7;
}

.login-type {
  color: #666;
  font-size: 13px;
}

.ip-cell {
  font-family: monospace;
  font-size: 13px;
  color: #666;
}

.message-cell {
  max-width: 200px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  color: #666;
  font-size: 13px;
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
</style>
