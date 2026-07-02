<template>
  <view class="mine-page">
    <!-- 游客状态 -->
    <view v-if="isGuest" class="guest-section">
      <view class="user-card">
        <image src="/static/logo.png" mode="aspectFill" class="avatar" />
        <view class="user-info">
          <text class="nick-name">游客</text>
          <text class="auth-tip">授权后可体验完整功能</text>
        </view>
      </view>
      <view class="auth-section">
        <button class="auth-btn" @click="goLogin">
          授权登录
        </button>
      </view>
      <view class="action-section">
        <view class="action-item disabled">
          <text>更新头像昵称</text>
          <text class="arrow">></text>
        </view>
        <view class="action-item" @click="handleLogout">
          <text class="logout-text">退出登录</text>
        </view>
      </view>
    </view>

    <!-- 已授权用户 -->
    <view v-else class="user-section">
      <view class="user-card">
        <image :src="userInfo.avatar_url || '/static/logo.png'" mode="aspectFill" class="avatar" />
        <view class="user-info">
          <text class="nick-name">{{ userInfo.nick_name }}</text>
        </view>
      </view>
      <view class="action-section">
        <view class="action-item" @click="showAuthDialog = true">
          <text>更新头像昵称</text>
          <text class="arrow">></text>
        </view>
        <view class="action-item" @click="showChangePwdDialog = true">
          <text>修改密码</text>
          <text class="arrow">></text>
        </view>
        <view class="action-item bind-phone-item">
          <text>绑定手机号</text>
          <text class="phone-value">{{ maskedPhone }}</text>
          <button class="bind-phone-btn" open-type="getPhoneNumber" @getphonenumber="onGetPhoneNumber">></button>
        </view>
        <view class="action-item" @click="handleLogout">
          <text class="logout-text">退出登录</text>
        </view>
      </view>
    </view>

    <!-- 更新头像昵称弹窗 -->
    <view v-if="showAuthDialog" class="modal-overlay" @click.self="showAuthDialog = false">
      <view class="modal">
        <text class="modal-title">更新头像昵称</text>
        <view class="auth-form">
          <view class="form-item">
            <text class="form-label">头像</text>
            <button class="avatar-btn" open-type="chooseAvatar" @chooseavatar="onChooseAvatar">
              <image :src="tempAvatar || userInfo.avatar_url || '/static/logo.png'" mode="aspectFill" class="avatar-preview" />
              <text class="avatar-tip">点击选择</text>
            </button>
          </view>
          <view class="form-item">
            <text class="form-label">昵称</text>
            <input type="nickname" class="nickname-input" v-model="tempNickName" :placeholder="userInfo.nick_name" @blur="onNicknameBlur" />
          </view>
        </view>
        <view class="modal-actions">
          <button class="cancel-btn" @click="showAuthDialog = false">取消</button>
          <button class="save-btn" @click="saveUserInfo" :disabled="!tempAvatar || !tempNickName">保存</button>
        </view>
      </view>
    </view>

    <!-- 修改密码弹窗 -->
    <view v-if="showChangePwdDialog" class="modal-overlay" @click.self="showChangePwdDialog = false">
      <view class="modal">
        <text class="modal-title">修改密码</text>
        <view class="auth-form">
          <view class="form-item">
            <text class="form-label">旧密码</text>
            <input type="password" class="pwd-input" v-model="oldPassword" placeholder="请输入旧密码" />
          </view>
          <view class="form-item">
            <text class="form-label">新密码</text>
            <input type="password" class="pwd-input" v-model="newPassword" placeholder="请输入新密码（至少6位）" />
          </view>
          <view class="form-item">
            <text class="form-label">确认密码</text>
            <input type="password" class="pwd-input" v-model="confirmPassword" placeholder="请再次输入新密码" />
          </view>
        </view>
        <view class="modal-actions">
          <button class="cancel-btn" @click="showChangePwdDialog = false">取消</button>
          <button class="save-btn" @click="handleChangePassword" :disabled="!oldPassword || !newPassword || !confirmPassword">确认</button>
        </view>
      </view>
    </view>
  </view>
</template>

<script>
import { updateWxUser, changePassword, bindPhone } from '@/services/api.js';

export default {
  data() {
    return {
      userInfo: {},
      isGuest: true,
      showAuthDialog: false,
      tempAvatar: '',
      tempNickName: '',
      showChangePwdDialog: false,
      oldPassword: '',
      newPassword: '',
      confirmPassword: ''
    };
  },
  computed: {
    maskedPhone() {
      const phone = this.userInfo.phone;
      if (!phone || phone.length < 11) return '未绑定';
      return phone.substring(0, 3) + '****' + phone.substring(7);
    }
  },
  onShow() {
    this.loadUserInfo();
  },
  methods: {
    loadUserInfo() {
      this.isGuest = uni.getStorageSync('wx_is_guest') !== false;
      const info = uni.getStorageSync('wx_user_info');
      this.userInfo = info || {};
    },
    onChooseAvatar(e) {
      this.tempAvatar = e.detail.avatarUrl;
    },
    onNicknameBlur(e) {
      if (e.detail.value) {
        this.tempNickName = e.detail.value;
      }
    },
    async saveUserInfo() {
      if (!this.tempAvatar || !this.tempNickName) {
        uni.showToast({ title: '请选择头像并输入昵称', icon: 'none' });
        return;
      }
      try {
        const res = await updateWxUser(this.tempNickName, this.tempAvatar);
        if (res.code === 0) {
          const info = { ...this.userInfo, nick_name: this.tempNickName, avatar_url: this.tempAvatar };
          uni.setStorageSync('wx_user_info', info);
          uni.setStorageSync('wx_is_guest', false);
          this.userInfo = info;
          this.isGuest = false;
          this.showAuthDialog = false;
          this.tempAvatar = '';
          this.tempNickName = '';
          uni.showToast({ title: '保存成功', icon: 'success' });
        } else {
          uni.showToast({ title: res.msg || '保存失败', icon: 'none' });
        }
      } catch (e) {
        console.error('[Mine] Save error:', e);
        uni.showToast({ title: '保存失败', icon: 'none' });
      }
    },
    async handleChangePassword() {
      if (this.newPassword !== this.confirmPassword) {
        uni.showToast({ title: '两次密码输入不一致', icon: 'none' });
        return;
      }
      if (this.newPassword.length < 6) {
        uni.showToast({ title: '新密码至少6位', icon: 'none' });
        return;
      }
      try {
        const res = await changePassword(this.oldPassword, this.newPassword);
        if (res.code === 0) {
          uni.showToast({ title: '密码修改成功', icon: 'success' });
          this.showChangePwdDialog = false;
          this.oldPassword = '';
          this.newPassword = '';
          this.confirmPassword = '';
        } else {
          uni.showToast({ title: res.msg || '修改失败', icon: 'none' });
        }
      } catch (e) {
        console.error('[Mine] Change password error:', e);
        uni.showToast({ title: '修改失败', icon: 'none' });
      }
    },
    async onGetPhoneNumber(e) {
      if (e.detail.errMsg !== 'getPhoneNumber:ok') {
        uni.showToast({ title: '取消授权', icon: 'none' });
        return;
      }
      
      const code = e.detail.code;
      if (!code) {
        uni.showToast({ title: '获取授权code失败', icon: 'none' });
        return;
      }
      
      try {
        const res = await bindPhone(code);
        if (res.code === 0) {
          // 更新本地存储的用户信息
          const info = { ...this.userInfo, phone: res.data.phone };
          uni.setStorageSync('wx_user_info', info);
          this.userInfo = info;
          uni.showToast({ title: '绑定成功', icon: 'success' });
        } else {
          uni.showToast({ title: res.msg || '绑定失败', icon: 'none' });
        }
      } catch (err) {
        console.error('[Mine] Bind phone error:', err);
        uni.showToast({ title: '绑定失败', icon: 'none' });
      }
    },
    goLogin() {
      uni.navigateTo({ url: '/pages/login/login' });
    },
    handleLogout() {
      uni.removeStorageSync('wx_token');
      uni.removeStorageSync('wx_user_info');
      uni.removeStorageSync('wx_is_guest');
      uni.reLaunch({ url: '/pages/login/login' });
    }
  }
};
</script>

<style scoped>
.mine-page {
  min-height: 100vh;
  background: #f5f5f5;
  padding: 30rpx;
}

.user-card {
  display: flex;
  align-items: center;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  border-radius: 16rpx;
  padding: 50rpx 40rpx;
  margin-bottom: 30rpx;
}

.avatar {
  width: 130rpx;
  height: 130rpx;
  border-radius: 50%;
  margin-right: 30rpx;
  border: 4rpx solid rgba(255,255,255,0.5);
}

.user-info {
  flex: 1;
}

.nick-name {
  display: block;
  font-size: 36rpx;
  font-weight: bold;
  color: #fff;
}

.auth-tip {
  display: block;
  font-size: 24rpx;
  color: rgba(255,255,255,0.7);
  margin-top: 10rpx;
}

.auth-section {
  padding: 0 0 30rpx;
}

.auth-btn {
  height: 90rpx;
  line-height: 90rpx;
  background: #07c160;
  color: #fff;
  font-size: 32rpx;
  border-radius: 45rpx;
  border: none;
}

.action-section {
  background: #fff;
  border-radius: 16rpx;
  overflow: hidden;
}

.action-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 30rpx;
  border-bottom: 1px solid #f0f0f0;
  font-size: 30rpx;
  color: #333;
}

.action-item:last-child {
  border-bottom: none;
}

.action-item.disabled {
  color: #ccc;
}

.phone-value {
  font-size: 26rpx;
  color: #999;
  margin-right: 10rpx;
}

.bind-phone-item {
  position: relative;
}

.bind-phone-btn {
  background: none;
  border: none;
  padding: 0;
  margin: 0;
  font-size: 28rpx;
  color: #ccc;
  line-height: normal;
}

.bind-phone-btn::after {
  display: none;
}

.arrow {
  color: #ccc;
  font-size: 28rpx;
}

.logout-text {
  color: #ff4d4f;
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

.form-item {
  display: flex;
  align-items: center;
  padding: 20rpx 0;
  border-bottom: 1px solid #f0f0f0;
}

.form-item:last-child {
  border-bottom: none;
}

.form-label {
  width: 120rpx;
  font-size: 28rpx;
  color: #666;
  flex-shrink: 0;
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

.avatar-preview {
  width: 80rpx;
  height: 80rpx;
  border-radius: 50%;
  margin-right: 16rpx;
}

.avatar-tip {
  font-size: 26rpx;
  color: #999;
}

.nickname-input, .pwd-input {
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
