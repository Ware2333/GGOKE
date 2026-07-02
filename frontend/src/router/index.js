import { createRouter, createWebHistory } from 'vue-router'
import Layout from '../views/Layout.vue'

const routes = [
  {
    path: '/login',
    name: 'Login',
    component: () => import('../views/Login.vue'),
    meta: { public: true }
  },
  {
    path: '/',
    component: Layout,
    redirect: '/dashboard',
    children: [
      {
        path: 'dashboard',
        name: 'Dashboard',
        component: () => import('../views/Dashboard.vue'),
        meta: { title: '首页' }
      },
      {
        path: 'menu',
        name: 'Menu',
        component: () => import('../views/MenuManage.vue'),
        meta: { title: '菜单管理' }
      },
      {
        path: 'user',
        name: 'User',
        component: () => import('../views/UserManage.vue'),
        meta: { title: '用户管理' }
      },
      {
        path: 'wx-user',
        name: 'WxUser',
        component: () => import('../views/WxUserManage.vue'),
        meta: { title: '小程序用户' }
      },
      {
        path: 'file',
        name: 'File',
        component: () => import('../views/FileManage.vue'),
        meta: { title: '文件管理' }
      },
      {
        path: 'login-log',
        name: 'LoginLog',
        component: () => import('../views/LoginLog.vue'),
        meta: { title: '登录日志' }
      }
    ]
  }
]

const router = createRouter({
  history: createWebHistory(),
  routes
})

// Navigation guard
router.beforeEach((to, from, next) => {
  const token = localStorage.getItem('token')
  if (!to.meta.public && !token) {
    next('/login')
  } else if (to.path === '/login' && token) {
    next('/')
  } else {
    next()
  }
})

export default router
