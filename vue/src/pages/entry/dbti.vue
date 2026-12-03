<template>
	<view class="entry-page" />
</template>

<script setup lang="ts">
import { onLoad } from "@dcloudio/uni-app";

import { DBTI_UI_BUILD_TAG, markDbtiStandaloneLaunch } from "../lanmu/dbti/dbtiStorage";

/** 小程序码落地页：扫码后直接进入 DBTI 首页 */
onLoad(() => {
	console.warn(`[dbti-entry] BUILD=${DBTI_UI_BUILD_TAG}`);
	markDbtiStandaloneLaunch();
	// reLaunch 避免栈里残留落地页，防止返回时再次跳进 DBTI
	uni.reLaunch({
		url: "/pages/lanmu/dbti/dbti?from=wxcode",
		fail(err) {
			console.error("dbti entry reLaunch failed:", err);
			uni.reLaunch({ url: "/pages/lanmu/dbti/dbti?from=wxcode" });
		},
	});
});
</script>

<style scoped>
.entry-page {
	width: 100vw;
	height: 100vh;
	background-color: #f5f9ff;
}
</style>