<template>
  <div class="page-container">
    <div class="page-header">
      <input v-model="keyword" class="search-input" placeholder="搜索菜单名称" @keyup.enter="handleSearch" />
      <button class="btn-primary" @click="openAddDialog">新增菜单</button>
    </div>

    <div class="table-wrapper">
      <table class="data-table">
        <thead>
          <tr>
            <th>菜单名称</th>
            <th>类型</th>
            <th>路径</th>
            <th>图标</th>
            <th>排序</th>
            <th>权限标识</th>
            <th>状态</th>
            <th>操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="menu in menus" :key="menu.id">
            <td :style="{ paddingLeft: (menu.parent_id === 0 ? '12px' : '32px') }">
              {{ menu.parent_id === 0 ? '' : '└ ' }}{{ menu.menu_name }}
            </td>
            <td>
              <span :class="['tag', `tag-${menu.menu_type}`]">
                {{ menuTypeText(menu.menu_type) }}
              </span>
            </td>
            <td>{{ menu.path || '-' }}</td>
            <td>{{ menu.icon || '-' }}</td>
            <td>{{ menu.sort_order }}</td>
            <td>{{ menu.permission || '-' }}</td>
            <td>
              <span :class="['tag', menu.status === 1 ? 'tag-green' : 'tag-red']">
                {{ menu.status === 1 ? '启用' : '禁用' }}
              </span>
            </td>
            <td class="actions">
              <button class="btn-link" @click="openEditDialog(menu)">编辑</button>
              <button class="btn-link btn-danger" @click="handleDelete(menu.id)">删除</button>
            </td>
          </tr>
        </tbody>
      </table>

      <div v-if="!menus.length" class="empty">暂无菜单数据</div>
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
        <h3>{{ isEdit ? '编辑菜单' : '新增菜单' }}</h3>
        <form @submit.prevent="handleSubmit" class="modal-form">
          <div class="form-row">
            <label>上级菜单</label>
            <select v-model="form.parent_id">
              <option :value="0">顶级菜单</option>
              <option v-for="m in parentOptions" :key="m.id" :value="m.id">
                {{ m.menu_name }}
              </option>
            </select>
          </div>

          <div class="form-row">
            <label>菜单名称 *</label>
            <input v-model="form.menu_name" required placeholder="请输入菜单名称" />
          </div>

          <div class="form-row">
            <label>菜单类型 *</label>
            <select v-model="form.menu_type" required>
              <option :value="0">目录</option>
              <option :value="1">菜单</option>
              <option :value="2">按钮</option>
            </select>
          </div>

          <div class="form-row">
            <label>路由路径</label>
            <input v-model="form.path" placeholder="/example" />
          </div>

          <div class="form-row">
            <label>组件路径</label>
            <input v-model="form.component" placeholder="views/Example.vue" />
          </div>

          <div class="form-row">
            <label>图标</label>
            <input v-model="form.icon" placeholder="icon-name" />
          </div>

          <div class="form-row">
            <label>排序</label>
            <input v-model.number="form.sort_order" type="number" />
          </div>

          <div class="form-row">
            <label>权限标识</label>
            <input v-model="form.permission" placeholder="system:menu:list" />
          </div>

          <div class="form-row">
            <label>状态</label>
            <select v-model="form.status">
              <option :value="1">启用</option>
              <option :value="0">禁用</option>
            </select>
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
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { getMenuList, createMenu, updateMenu, deleteMenu } from '../api/menu'

const menus = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(10)
const keyword = ref('')
const parentOptions = ref([])
const showDialog = ref(false)
const isEdit = ref(false)
const submitting = ref(false)
const editId = ref(null)

const form = ref({
  parent_id: 0,
  menu_name: '',
  menu_type: 1,
  path: '',
  component: '',
  icon: '',
  sort_order: 0,
  permission: '',
  status: 1
})

const totalPages = computed(() => Math.ceil(total.value / pageSize.value) || 1)

function menuTypeText(type) {
  return { 0: '目录', 1: '菜单', 2: '按钮' }[type] || ''
}

async function loadMenus() {
  try {
    const res = await getMenuList({ page: page.value, page_size: pageSize.value, keyword: keyword.value })
    if (res.code === 0) {
      menus.value = res.data.list
      total.value = res.data.total
    }
  } catch (e) {
    console.error('加载菜单失败', e)
  }
}

async function loadParentOptions() {
  try {
    const res = await getMenuList({ page: 1, page_size: 100 })
    if (res.code === 0) {
      parentOptions.value = res.data.list.filter(m => m.parent_id === 0)
    }
  } catch (e) {
    console.error('加载上级菜单失败', e)
  }
}

function changePage(p) {
  page.value = p
  loadMenus()
}

function handleSearch() {
  page.value = 1
  loadMenus()
}

function openAddDialog() {
  isEdit.value = false
  editId.value = null
  form.value = {
    parent_id: 0,
    menu_name: '',
    menu_type: 1,
    path: '',
    component: '',
    icon: '',
    sort_order: 0,
    permission: '',
    status: 1
  }
  showDialog.value = true
}

function openEditDialog(menu) {
  isEdit.value = true
  editId.value = menu.id
  form.value = { ...menu }
  showDialog.value = true
}

function closeDialog() {
  showDialog.value = false
}

async function handleSubmit() {
  submitting.value = true
  try {
    if (isEdit.value) {
      const res = await updateMenu(editId.value, form.value)
      if (res.code === 0) {
        alert('更新成功')
        closeDialog()
        loadMenus()
        loadParentOptions()
      } else {
        alert(res.msg)
      }
    } else {
      const res = await createMenu(form.value)
      if (res.code === 0) {
        alert('创建成功')
        closeDialog()
        loadMenus()
        loadParentOptions()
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
  if (!confirm('确定要删除此菜单吗？')) return
  try {
    const res = await deleteMenu(id)
    if (res.code === 0) {
      alert('删除成功')
      loadMenus()
      loadParentOptions()
    } else {
      alert(res.msg)
    }
  } catch (e) {
    alert('删除失败')
  }
}

onMounted(() => {
  loadMenus()
  loadParentOptions()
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

.tag {
  padding: 4px 8px;
  border-radius: 4px;
  font-size: 12px;
}

.tag-0 { background: #e3f2fd; color: #1976d2; }
.tag-1 { background: #e8f5e9; color: #388e3c; }
.tag-2 { background: #fff3e0; color: #f57c00; }
.tag-green { background: #e8f5e9; color: #388e3c; }
.tag-red { background: #ffebee; color: #d32f2f; }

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
  max-width: 500px;
  max-height: 90vh;
  overflow-y: auto;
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

.form-row input,
.form-row select {
  padding: 10px 12px;
  border: 1px solid #d9d9d9;
  border-radius: 8px;
  font-size: 14px;
}

.form-row input:focus,
.form-row select:focus {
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
