<script>
export default {
  onLaunch() {
    console.log('App Launch')
    // 检查登录状态
    const token = uni.getStorageSync('wx_token')
    if (!token) {
      // 未登录，跳转到登录页
      uni.reLaunch({ url: '/pages/login/login' })
    }
  },
  onShow() {
    console.log('App Show')
  },
  onHide() {
    console.log('App Hide')
  }
}
</script>

<style>
page {
  background-color: #f5f5f5;
}
</style>
