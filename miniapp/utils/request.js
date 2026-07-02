const BASE_URL = 'https://img.ggoke.cn:5000/api';

function request(options) {
  return new Promise((resolve, reject) => {
    const token = uni.getStorageSync('wx_token');
    
    uni.request({
      url: `${BASE_URL}${options.url}`,
      method: options.method || 'GET',
      data: options.data || {},
      timeout: options.timeout || 10000,
      header: {
        'Content-Type': 'application/json',
        ...(token ? { 'Authorization': `Bearer ${token}` } : {}),
        ...(options.header || {})
      },
      success: (res) => {
        if (res.statusCode === 200) {
          resolve(res.data);
        } else {
          console.error('[Request] Error:', res.statusCode, res.data);
          reject(new Error(`请求失败: ${res.statusCode}`));
        }
      },
      fail: (err) => {
        console.error('[Request] Failed:', err);
        reject(err);
      }
    });
  });
}

export default {
  request
};
