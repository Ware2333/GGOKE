<template>
  <view class="home-page">
    <!-- 游客提示条 -->
    <view v-if="isGuest" class="guest-banner">
      <text class="guest-text">当前为游客模式，部分内容受限</text>
      <navigator url="/pages/login/login" class="guest-btn">去授权</navigator>
    </view>

    <!-- 内容区 -->
    <view class="content">
      <view v-if="loading" class="loading">
        <view class="loading-dots">
          <view class="dot"></view>
          <view class="dot"></view>
          <view class="dot"></view>
        </view>
      </view>

      <view v-else-if="groups.length === 0" class="empty">
        <text class="empty-text">暂无图片</text>
      </view>

      <view v-else class="group-list">
        <view
          v-for="(group, gIndex) in displayGroups"
          :key="group.id"
          class="group-section"
        >
          <!-- 分组标题行 -->
          <view class="group-header">
            <text class="group-name">{{ group.group_name }}</text>
            <text class="group-count">{{ group.images.length }}</text>
          </view>

          <!-- 图片展示 -->
          <view v-if="group.images.length > 0" class="image-grid">
            <!-- 单图 -->
            <view
              v-if="group.images.length === 1"
              class="single-image"
              @tap="previewImage(group.images[0].file_url)"
            >
              <image
                :src="group.images[0].thumb_url || group.images[0].file_url"
                mode="aspectFill"
                class="grid-image"
                @error="onImageError"
              />
            </view>

            <!-- 双图 -->
            <view v-else-if="group.images.length === 2" class="double-grid">
              <view
                v-for="(img, iIndex) in group.images"
                :key="img.id"
                class="grid-item half"
                @tap="previewImage(img.file_url)"
              >
                <image
                  :src="img.thumb_url || img.file_url"
                  mode="aspectFill"
                  class="grid-image"
                  @error="onImageError"
                />
              </view>
            </view>

            <!-- 多图：左大右小瀑布 -->
            <view v-else class="multi-grid">
              <view
                class="grid-item large"
                @tap="previewImage(group.images[0].file_url)"
              >
                <image
                  :src="group.images[0].thumb_url || group.images[0].file_url"
                  mode="aspectFill"
                  class="grid-image"
                  @error="onImageError"
                />
              </view>
              <view class="grid-rest">
                <view
                  v-for="(img, iIndex) in group.images.slice(1, 5)"
                  :key="img.id"
                  class="grid-item small"
                  @tap="previewImage(img.file_url)"
                >
                  <image
                    :src="img.thumb_url || img.file_url"
                    mode="aspectFill"
                    class="grid-image"
                    @error="onImageError"
                  />
                  <view
                    v-if="iIndex === 3 && group.images.length > 5"
                    class="more-overlay"
                  >
                    <text class="more-text">+{{ group.images.length - 5 }}</text>
                  </view>
                </view>
              </view>
            </view>
          </view>

          <view v-else class="empty-group">
            <text class="empty-group-text">该分组暂无图片</text>
          </view>
        </view>

        <!-- 游客模式提示 -->
        <view v-if="isGuest && hasMore" class="more-hint">
          <text class="more-text">授权后可查看更多内容</text>
          <navigator url="/pages/login/login" class="more-btn">立即授权</navigator>
        </view>
      </view>
    </view>
  </view>
</template>

<script>
import { getWxImages } from '@/services/api.js';

export default {
  data() {
    return {
      groups: [],
      loading: true,
      isGuest: true
    };
  },
  computed: {
    displayGroups() {
      if (this.isGuest) {
        return this.groups.slice(0, 2);
      }
      return this.groups;
    },
    hasMore() {
      return this.groups.length > 2;
    }
  },
  onShow() {
    this.isGuest = uni.getStorageSync('wx_is_guest') !== false;
  },
  onLoad() {
    this.isGuest = uni.getStorageSync('wx_is_guest') !== false;
    this.loadImages();
  },
  methods: {
    async loadImages() {
      try {
        this.loading = true;
        const res = await getWxImages();
        if (res.code === 0) {
          this.groups = res.data;
        }
      } catch (e) {
        console.error('[Home] Load images error:', e);
      } finally {
        this.loading = false;
      }
    },
    previewImage(url) {
      if (this.isGuest) {
        uni.showToast({ title: '授权后可查看大图', icon: 'none' });
        return;
      }
      uni.previewImage({ urls: [url] });
    },
    onImageError(e) {
      console.error('[Home] Image load error:', e);
    }
  }
};
</script>

<style scoped>
.home-page {
  min-height: 100vh;
  background: #fafafa;
}

/* 游客提示 */
.guest-banner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 24rpx 32rpx;
  background: #fff8f0;
  border-bottom: 1rpx solid #f0e6d8;
}

.guest-text {
  font-size: 24rpx;
  color: #8b6914;
}

.guest-btn {
  font-size: 24rpx;
  color: #8b6914;
  font-weight: 500;
  padding: 8rpx 24rpx;
  border: 1rpx solid #d4b896;
  border-radius: 20rpx;
}

/* 内容区 */
.content {
  padding: 24rpx 32rpx 40rpx;
}

/* 加载动画 */
.loading {
  display: flex;
  justify-content: center;
  align-items: center;
  height: 400rpx;
}

.loading-dots {
  display: flex;
  gap: 12rpx;
}

.dot {
  width: 12rpx;
  height: 12rpx;
  border-radius: 50%;
  background: #ccc;
  animation: dotPulse 1.2s infinite ease-in-out;
}

.dot:nth-child(2) { animation-delay: 0.2s; }
.dot:nth-child(3) { animation-delay: 0.4s; }

@keyframes dotPulse {
  0%, 100% { opacity: 0.3; transform: scale(0.8); }
  50% { opacity: 1; transform: scale(1); }
}

/* 空状态 */
.empty {
  display: flex;
  justify-content: center;
  align-items: center;
  height: 400rpx;
}

.empty-text {
  font-size: 28rpx;
  color: #bbb;
}

/* 分组 */
.group-section {
  margin-bottom: 56rpx;
}

.group-header {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  margin-bottom: 20rpx;
  padding-bottom: 16rpx;
  border-bottom: 1rpx solid #eee;
}

.group-name {
  font-size: 30rpx;
  font-weight: 600;
  color: #1a1a1a;
  letter-spacing: 0.5rpx;
}

.group-count {
  font-size: 24rpx;
  color: #999;
  font-weight: 400;
  font-variant-numeric: tabular-nums;
}

/* 图片网格 */
.image-grid {
  border-radius: 16rpx;
  overflow: hidden;
}

.grid-image {
  width: 100%;
  height: 100%;
  display: block;
}

/* 单图 */
.single-image {
  height: 480rpx;
  border-radius: 16rpx;
  overflow: hidden;
  background: #f0f0f0;
}

/* 双图 */
.double-grid {
  display: flex;
  gap: 8rpx;
}

.grid-item.half {
  flex: 1;
  height: 320rpx;
  border-radius: 12rpx;
  overflow: hidden;
  background: #f0f0f0;
}

/* 多图布局：左大右小 */
.multi-grid {
  display: flex;
  gap: 8rpx;
}

.grid-item.large {
  flex: 1.2;
  height: 400rpx;
  border-radius: 12rpx;
  overflow: hidden;
  background: #f0f0f0;
}

.grid-rest {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 8rpx;
}

.grid-item.small {
  flex: 1;
  border-radius: 12rpx;
  overflow: hidden;
  background: #f0f0f0;
  position: relative;
}

.more-overlay {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(0, 0, 0, 0.4);
  display: flex;
  align-items: center;
  justify-content: center;
}

.more-text {
  font-size: 32rpx;
  color: #fff;
  font-weight: 500;
}

/* 空分组 */
.empty-group {
  display: flex;
  justify-content: center;
  align-items: center;
  height: 160rpx;
  background: #f5f5f5;
  border-radius: 12rpx;
}

.empty-group-text {
  font-size: 26rpx;
  color: #ccc;
}

/* 游客提示 */
.more-hint {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 48rpx 0;
}

.more-hint .more-text {
  font-size: 26rpx;
  color: #999;
  margin-bottom: 24rpx;
}

.more-btn {
  font-size: 28rpx;
  color: #1a1a1a;
  font-weight: 500;
  padding: 20rpx 56rpx;
  border: 1rpx solid #ddd;
  border-radius: 40rpx;
  background: #fff;
}
</style>
