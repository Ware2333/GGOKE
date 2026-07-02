import api from './index'

export function getUserList(params = {}) {
  return api.get('/user/list', { params })
}

export function getUser(id) {
  return api.get(`/user/${id}`)
}

export function createUser(data) {
  return api.post('/user', data)
}

export function updateUser(id, data) {
  return api.put(`/user/${id}`, data)
}

export function deleteUser(id) {
  return api.delete(`/user/${id}`)
}
