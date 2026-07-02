import api from './index'

export function getCaptcha() {
  return api.get('/auth/captcha')
}

export function login(data) {
  return api.post('/auth/login', data)
}

export function verifyToken() {
  return api.post('/auth/verify')
}

export function getUserMenus() {
  return api.get('/auth/menus')
}
