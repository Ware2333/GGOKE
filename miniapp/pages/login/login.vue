<template>
  <view class="login-page">
    <!-- 登录表单 -->
    <view v-if="mode === 'login'" class="form-container">
      <text class="title">登录</text>
      <view class="form-item">
        <text class="label">账号</text>
        <input v-model="account" placeholder="请输入账号" />
      </view>
      <view class="form-item">
        <text class="label">密码</text>
        <input type="password" v-model="password" placeholder="请输入密码" />
      </view>
      <button class="btn-primary" @click="handleLogin" :loading="loading">登录</button>
      <view class="switch-mode">
        <text class="link" @click="showForgotPwd = true">忘记密码</text>
        <text class="separator">|</text>
        <text>还没有账号？</text>
        <text class="link" @click="switchToRegister">立即注册</text>
      </view>
    </view>

    <!-- 注册表单 -->
    <view v-else-if="mode === 'register'" class="form-container">
      <text class="title">注册</text>
      <view class="form-item">
        <text class="label">账号</text>
        <input v-model="account" placeholder="请输入账号" />
      </view>
      <view class="form-item">
        <text class="label">密码</text>
        <input type="password" v-model="password" placeholder="请输入密码" />
      </view>
      <view class="form-item">
        <text class="label">昵称</text>
        <input type="nickname" v-model="nickName" placeholder="请输入昵称" @blur="onNicknameInput" />
      </view>
      <view class="form-item">
        <text class="label">头像</text>
        <button class="avatar-btn" open-type="chooseAvatar" @chooseavatar="onChooseAvatar">
          <image :src="avatarUrl || '/static/logo.png'" mode="aspectFill" class="avatar" />
          <text>点击选择头像</text>
        </button>
      </view>
      <button class="btn-primary" @click="handleRegister" :loading="loading">注册</button>
      <view class="switch-mode">
        <text>已有账号？</text>
        <text class="link" @click="mode = 'login'">返回登录</text>
      </view>
    </view>

    <!-- 忘记密码弹窗 -->
    <view v-if="showForgotPwd" class="modal-overlay" @click.self="showForgotPwd = false">
      <view class="modal">
        <text class="modal-title">忘记密码</text>
        <view class="auth-form">
          <view class="form-item">
            <text class="form-label">手机号</text>
            <input type="number" class="pwd-input" v-model="fpPhone" placeholder="请输入完整手机号" maxlength="11" />
          </view>
          <view class="form-item">
            <text class="form-label">原密码</text>
            <input type="password" class="pwd-input" v-model="fpOldPwd" placeholder="请输入原密码" />
          </view>
          <view class="form-item">
            <text class="form-label">新密码</text>
            <input type="password" class="pwd-input" v-model="fpNewPwd" placeholder="请输入新密码（至少6位）" />
          </view>
          <view class="form-item">
            <text class="form-label">确认密码</text>
            <input type="password" class="pwd-input" v-model="fpConfirmPwd" placeholder="请再次输入新密码" />
          </view>
        </view>
        <view class="modal-actions">
          <button class="cancel-btn" @click="showForgotPwd = false">取消</button>
          <button class="save-btn" @click="handleForgotPassword" :loading="fpLoading" :disabled="!fpPhone || !fpOldPwd || !fpNewPwd || !fpConfirmPwd">确认重置</button>
        </view>
      </view>
    </view>
  </view>
</template>

<script>
import { loginByAccount, register, wxLogin, forgotPassword } from '@/services/api.js';

export default {
  data() {
    return {
      mode: 'login', // login | register
      account: '',
      password: '',
      nickName: '',
      avatarUrl: '',
      openid: '',
      loading: false,
      showForgotPwd: false,
      fpPhone: '',
      fpOldPwd: '',
      fpNewPwd: '',
      fpConfirmPwd: '',
      fpLoading: false
    };
  },
  onShow() {
    if (!this.openid) {
      this.getOpenId();
    }
  },
  methods: {
    switchToRegister() {
      this.mode = 'register';
      if (!this.openid) {
        this.getOpenId();
      }
    },
    async getOpenId() {
      try {
        const [loginErr, loginRes] = await uni.login({ provider: 'weixin' });
        if (loginErr || !loginRes.code) {
          console.error('获取登录凭证失败');
          return;
        }
        const res = await wxLogin(loginRes.code);
        if (res.code === 0) {
          this.openid = res.data.user_info.openid;
          console.log('获取 openid 成功:', this.openid);
        }
      } catch (e) {
        console.error('获取 openid 失败:', e);
      }
    },
    onNicknameInput(e) {
      this.nickName = e.detail.value;
    },
    onChooseAvatar(e) {
      this.avatarUrl = e.detail.avatarUrl;
    },
    async handleLogin() {
      if (!this.account || !this.password) {
        uni.showToast({ title: '请输入账号和密码', icon: 'none' });
        return;
      }
      this.loading = true;
      try {
        const res = await loginByAccount(this.account, this.password);
        if (res.code === 0) {
          uni.setStorageSync('wx_token', res.data.token);
          uni.setStorageSync('wx_user_info', res.data.user_info);
          uni.setStorageSync('wx_is_guest', false);
          uni.showToast({ title: '登录成功', icon: 'success' });
          setTimeout(() => {
            uni.switchTab({ url: '/pages/index/index' });
          }, 500);
        } else {
          uni.showToast({ title: res.msg || '登录失败', icon: 'none' });
        }
      } catch (e) {
        console.error('Login error:', e);
        uni.showToast({ title: '登录失败，请重试', icon: 'none' });
      } finally {
        this.loading = false;
      }
    },
    async handleRegister() {
      if (!this.account || !this.password) {
        uni.showToast({ title: '请输入账号和密码', icon: 'none' });
        return;
      }
      if (!this.nickName) {
        uni.showToast({ title: '请输入昵称', icon: 'none' });
        return;
      }
      if (!this.avatarUrl) {
        uni.showToast({ title: '请选择头像', icon: 'none' });
        return;
      }
      
      this.loading = true;
      try {
        if (!this.openid) {
          const [loginErr, loginRes] = await uni.login({ provider: 'weixin' });
          if (loginErr || !loginRes.code) {
            uni.showToast({ title: '获取登录凭证失败', icon: 'none' });
            return;
          }
          const loginResult = await wxLogin(loginRes.code);
          if (loginResult.code === 0) {
            this.openid = loginResult.data.user_info.openid;
          } else {
            uni.showToast({ title: '获取用户信息失败', icon: 'none' });
            return;
          }
        }
        
        const res = await register(this.account, this.password, this.nickName, this.avatarUrl, this.openid);
        if (res.code === 0) {
          uni.setStorageSync('wx_token', res.data.token);
          uni.setStorageSync('wx_user_info', res.data.user_info);
          uni.setStorageSync('wx_is_guest', false);
          uni.showToast({ title: '注册成功', icon: 'success' });
          setTimeout(() => {
            uni.switchTab({ url: '/pages/index/index' });
          }, 500);
        } else {
          uni.showToast({ title: res.msg || '注册失败', icon: 'none' });
        }
      } catch (e) {
        console.error('Register error:', e);
        uni.showToast({ title: '注册失败，请重试', icon: 'none' });
      } finally {
        this.loading = false;
      }
    },
    async handleForgotPassword() {
      if (!/^1\d{10}$/.test(this.fpPhone)) {
        uni.showToast({ title: '手机号格式不正确', icon: 'none' });
        return;
      }
      if (this.fpNewPwd !== this.fpConfirmPwd) {
        uni.showToast({ title: '两次密码输入不一致', icon: 'none' });
        return;
      }
      if (this.fpNewPwd.length < 6) {
        uni.showToast({ title: '新密码至少6位', icon: 'none' });
        return;
      }
      
      this.fpLoading = true;
      try {
        const res = await forgotPassword(this.fpPhone, this.fpOldPwd, this.fpNewPwd);
        if (res.code === 0) {
          uni.showToast({ title: '密码重置成功', icon: 'success' });
          this.showForgotPwd = false;
          this.fpPhone = '';
          this.fpOldPwd = '';
          this.fpNewPwd = '';
          this.fpConfirmPwd = '';
        } else {
          uni.showToast({ title: res.msg || '重置失败', icon: 'none' });
        }
      } catch (e) {
        console.error('Forgot password error:', e);
        uni.showToast({ title: '重置失败', icon: 'none' });
      } finally {
        this.fpLoading = false;
      }
    }
  }
};
</script>

<style scoped>
.login-page {
  min-height: 100vh;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 40rpx;
}

.form-container {
  width: 100%;
  background: #fff;
  border-radius: 20rpx;
  padding: 60rpx 40rpx;
}

.title {
  display: block;
  text-align: center;
  font-size: 44rpx;
  font-weight: bold;
  color: #333;
  margin-bottom: 60rpx;
}

.form-item {
  margin-bottom: 30rpx;
}

.label {
  display: block;
  font-size: 28rpx;
  color: #666;
  margin-bottom: 10rpx;
}

.form-item input {
  width: 100%;
  height: 80rpx;
  border: 1px solid #e0e0e0;
  border-radius: 10rpx;
  padding: 0 20rpx;
  font-size: 28rpx;
}

.avatar-btn {
  display: flex;
  align-items: center;
  background: none;
  border: none;
  padding: 0;
  margin: 0;
  line-height: normal;
}

.avatar-btn::after {
  display: none;
}

.avatar {
  width: 100rpx;
  height: 100rpx;
  border-radius: 50%;
  margin-right: 20rpx;
}

.btn-primary {
  width: 100%;
  height: 88rpx;
  line-height: 88rpx;
  background: #07c160;
  color: #fff;
  font-size: 32rpx;
  border-radius: 44rpx;
  border: none;
  margin-top: 40rpx;
}

.btn-primary[loading] {
  opacity: 0.7;
}

.switch-mode {
  text-align: center;
  margin-top: 30rpx;
  font-size: 26rpx;
  color: #999;
}

.separator {
  margin: 0 15rpx;
  color: #ddd;
}

.link {
  color: #667eea;
  margin-left: 10rpx;
}

.modal-overlay {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(0, 0, 0, 0.5);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 999;
}

.modal {
  width: 620rpx;
  background: #fff;
  border-radius: 16rpx;
  padding: 40rpx;
}

.modal-title {
  display: block;
  text-align: center;
  font-size: 34rpx;
  font-weight: bold;
  color: #333;
  margin-bottom: 30rpx;
}

.auth-form {
  background: #f9f9f9;
  border-radius: 12rpx;
  padding: 10rpx 20rpx;
}

.auth-form .form-item {
  display: flex;
  align-items: center;
  padding: 20rpx 0;
  border-bottom: 1px solid #f0f0f0;
}

.auth-form .form-item:last-child {
  border-bottom: none;
}

.form-label {
  width: 120rpx;
  font-size: 28rpx;
  color: #666;
  flex-shrink: 0;
}

.pwd-input {
  flex: 1;
  height: 60rpx;
  font-size: 28rpx;
  padding: 0 20rpx;
}

.modal-actions {
  display: flex;
  gap: 20rpx;
  margin-top: 30rpx;
}

.cancel-btn {
  flex: 1;
  height: 80rpx;
  line-height: 80rpx;
  background: #f5f5f5;
  color: #666;
  font-size: 30rpx;
  border-radius: 40rpx;
  border: none;
}

.save-btn {
  flex: 1;
  height: 80rpx;
  line-height: 80rpx;
  background: #07c160;
  color: #fff;
  font-size: 30rpx;
  border-radius: 40rpx;
  border: none;
}

.save-btn[disabled] {
  background: #ccc;
}
</style>
