import api from './index'

export function getMenuList() {
  return api.get('/menu/list')
}

export function getMenuTree() {
  return api.get('/menu/tree')
}

export function getMenu(id) {
  return api.get(`/menu/${id}`)
}

export function createMenu(data) {
  return api.post('/menu', data)
}

export function updateMenu(id, data) {
  return api.put(`/menu/${id}`, data)
}

export function deleteMenu(id) {
  return api.delete(`/menu/${id}`)
}
