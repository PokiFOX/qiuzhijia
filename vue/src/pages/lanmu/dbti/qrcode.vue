<template>
	<view class="qr-page">
		<view class="page-nav" :style="navBarStyle">
			<view class="nav-side nav-side-left">
				<view class="nav-back" :style="navSideStyle" @tap="onBack">
					<text class="nav-back-icon">‹</text>
				</view>
			</view>
			<text class="nav-title" :style="navTitleStyle">DBTI 小程序码</text>
			<view class="nav-side nav-side-right" />
		</view>

		<scroll-view class="qr-scroll" scroll-y enhanced :show-scrollbar="false">
			<view class="qr-body">
				<text class="qr-title">扫码进入 DBTI 职业性格测试</text>
				<text class="qr-sub">微信扫一扫，直达测试首页</text>

				<view v-if="loading" class="qr-loading">
					<text class="qr-loading-text">正在生成小程序码…</text>
				</view>
				<image
					v-else-if="qrDataUrl"
					class="qr-image"
					:src="qrDataUrl"
					mode="aspectFit"
					show-menu-by-longpress
					@tap="previewQr"
				/>
				<view v-else class="qr-error">
					<text class="qr-error-text">{{ errorMsg || "生成失败" }}</text>
					<view class="qr-retry" @tap="loadQr">
						<text class="qr-retry-text">重试</text>
					</view>
				</view>

				<text v-if="qrDataUrl" class="qr-tip">长按识别小程序码，或保存后分享</text>

				<view v-if="qrDataUrl" class="btn-save" @tap="saveQr">
					<text class="btn-save-text">保存到相册</text>
				</view>
			</view>
		</scroll-view>
	</view>
</template>

<script setup lang="ts">
import { computed, ref } from "vue";
import { onLoad } from "@dcloudio/uni-app";

import { getWechatNavMetrics, navigateBackOrMainPage } from "../../../tapah/function";
import { RequestDbtiWxacode } from "../../../tapah/request";

const loading = ref(true);
const qrDataUrl = ref("");
const errorMsg = ref("");
let qrBase64 = "";

const metrics = computed(() => getWechatNavMetrics());
const navBarStyle = computed(() => ({
	height: `${metrics.value.navBarHeight}px`,
	paddingTop: `${metrics.value.statusBarHeight}px`,
	paddingLeft: `${metrics.value.paddingHorizontal}px`,
	paddingRight: `${metrics.value.paddingHorizontal}px`,
	boxSizing: "border-box" as const,
}));
const navSideStyle = computed(() => {
	const capsuleTopOffset = metrics.value.capsuleTop - metrics.value.statusBarHeight;
	return {
		marginTop: `${capsuleTopOffset}px`,
	};
});
const navTitleStyle = computed(() => {
	const capsuleTopOffset = metrics.value.capsuleTop - metrics.value.statusBarHeight;
	return {
		height: `${metrics.value.capsuleHeight}px`,
		lineHeight: `${metrics.value.capsuleHeight}px`,
		marginTop: `${capsuleTopOffset}px`,
	};
});

const onBack = () => navigateBackOrMainPage();

function wxEnvVersion(): string {
	// @ts-ignore
	const account = typeof wx !== "undefined" && wx.getAccountInfoSync ? wx.getAccountInfoSync() : null;
	const env = account?.miniProgram?.envVersion;
	if (env === "develop" || env === "trial" || env === "release") return env;
	return "release";
}

async function loadQr() {
	loading.value = true;
	errorMsg.value = "";
	qrDataUrl.value = "";
	try {
		const image = await RequestDbtiWxacode(wxEnvVersion());
		qrBase64 = image;
		qrDataUrl.value = `data:image/png;base64,${image}`;
	} catch (e) {
		errorMsg.value = e instanceof Error ? e.message : String(e);
	} finally {
		loading.value = false;
	}
}

function previewQr() {
	if (!qrDataUrl.value) return;
	uni.previewImage({ urls: [qrDataUrl.value] });
}

function saveQr() {
	if (!qrDataUrl.value) return;
	const base = (uni as unknown as { env?: { USER_DATA_PATH?: string } }).env?.USER_DATA_PATH || "";
	const filePath = `${base}/dbti_wxacode.png`;
	uni.showLoading({ title: "正在保存..." });
	const fs = uni.getFileSystemManager();
	fs.writeFile({
		filePath,
		data: qrBase64,
		encoding: "base64",
		success: () => {
			uni.saveImageToPhotosAlbum({
				filePath,
				success: () => {
					uni.hideLoading();
					uni.showToast({ title: "已保存到相册", icon: "success" });
				},
				fail: () => {
					uni.hideLoading();
					uni.showToast({ title: "保存失败，请长按图片保存", icon: "none" });
				},
			});
		},
		fail: () => {
			uni.hideLoading();
			uni.showToast({ title: "保存失败", icon: "none" });
		},
	});
}

onLoad(() => {
	loadQr();
});
</script>

<style scoped>
.qr-page {
	position: relative;
	width: 100vw;
	height: 100vh;
	background: #f5f9ff;
}

.page-nav {
	position: fixed;
	top: 0;
	left: 0;
	right: 0;
	z-index: 2;
	display: flex;
	flex-direction: row;
	align-items: flex-start;
	justify-content: space-between;
	background: rgba(255, 255, 255, 0.92);
}

.nav-side {
	width: 128rpx;
	flex-shrink: 0;
}

.nav-back {
	display: flex;
	align-items: center;
	justify-content: center;
	width: 128rpx;
	height: 128rpx;
	box-sizing: border-box;
	border-radius: 50%;
	background: rgba(0, 0, 0, 0.06);
}

.nav-back-icon {
	font-size: 44rpx;
	line-height: 1;
	color: #1a1a1a;
}

.nav-title {
	flex: 1;
	text-align: center;
	font-size: 34rpx;
	font-weight: 600;
	color: #1a1a1a;
}

.qr-scroll {
	height: 100vh;
	padding-top: 200rpx;
	box-sizing: border-box;
}

.qr-body {
	display: flex;
	flex-direction: column;
	align-items: center;
	padding: 40rpx 48rpx 80rpx;
}

.qr-title {
	font-size: 36rpx;
	font-weight: 600;
	color: #1a1a1a;
	text-align: center;
}

.qr-sub {
	margin-top: 16rpx;
	font-size: 26rpx;
	color: #666;
}

.qr-image {
	width: 520rpx;
	height: 520rpx;
	margin-top: 48rpx;
	background: #fff;
	border-radius: 24rpx;
	box-shadow: 0 8rpx 32rpx rgba(0, 80, 180, 0.08);
}

.qr-tip {
	margin-top: 32rpx;
	font-size: 26rpx;
	color: #888;
}

.btn-save {
	margin-top: 40rpx;
	padding: 24rpx 64rpx;
	border-radius: 999rpx;
	background: linear-gradient(90deg, #2b7cff, #4da3ff);
}

.btn-save-text {
	font-size: 30rpx;
	color: #fff;
	font-weight: 500;
}

.qr-loading,
.qr-error {
	margin-top: 80rpx;
	min-height: 400rpx;
	display: flex;
	flex-direction: column;
	align-items: center;
	justify-content: center;
}

.qr-loading-text,
.qr-error-text {
	font-size: 28rpx;
	color: #666;
}

.qr-retry {
	margin-top: 24rpx;
	padding: 16rpx 40rpx;
	border: 1rpx solid #2b7cff;
	border-radius: 999rpx;
}

.qr-retry-text {
	color: #2b7cff;
	font-size: 28rpx;
}
</style>