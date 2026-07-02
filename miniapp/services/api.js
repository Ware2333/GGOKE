import http from '@/utils/request.js';

const BASE_URL = 'https://img.ggoke.cn:5000/api';

// 微信登录（获取 openid）
export function wxLogin(code) {
  return http.request({
    url: '/wx/login',
    method: 'POST',
    data: { code }
  });
}

// 账号密码登录
export function loginByAccount(account, password) {
  return http.request({
    url: '/wx/login-by-account',
    method: 'POST',
    data: { account, password }
  });
}

// 用户注册（上传头像文件）
export function register(account, password, nick_name, avatarFilePath, openid) {
  return new Promise((resolve, reject) => {
    const token = uni.getStorageSync('wx_token') || '';
    uni.uploadFile({
      url: `${BASE_URL}/wx/register`,
      filePath: avatarFilePath,
      name: 'avatar',
      formData: {
        account,
        password,
        nick_name,
        openid
      },
      header: {
        'Authorization': token ? `Bearer ${token}` : ''
      },
      success: (res) => {
        try {
          const data = JSON.parse(res.data);
          resolve(data);
        } catch (e) {
          reject(new Error('解析响应失败'));
        }
      },
      fail: (err) => {
        reject(err);
      }
    });
  });
}

// 更新用户信息
export function updateWxUser(nick_name, avatar_url) {
  return http.request({
    url: '/wx/update-user',
    method: 'POST',
    data: { nick_name, avatar_url }
  });
}

// 修改密码
export function changePassword(old_password, new_password) {
  return http.request({
    url: '/wx/change-password',
    method: 'POST',
    data: { old_password, new_password }
  });
}

// 绑定手机号
export function bindPhone(code) {
  return http.request({
    url: '/wx/bind-phone',
    method: 'POST',
    data: { code }
  });
}

// 忘记密码
export function forgotPassword(phone, old_password, new_password) {
  return http.request({
    url: '/wx/forgot-password',
    method: 'POST',
    data: { phone, old_password, new_password }
  });
}

// 获取图片分组
export function getWxImages() {
  return http.request({
    url: '/wx/images',
    method: 'GET'
  });
}
