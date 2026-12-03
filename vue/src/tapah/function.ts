import {
	clearDbtiStandaloneLaunch,
	isDbtiStandaloneLaunch,
} from "../pages/lanmu/dbti/dbtiStorage";
import { url_mpid } from "./const";
import { urlheader, backendHost, backendPort } from "./reserved";
import { SceneID, EventType } from "./enum";
import { Enterprise, EventManager } from "./class";

let cachedPixelRatio: number | null = null;

function getPixelRatio(): number {
	if (cachedPixelRatio != null) return cachedPixelRatio;
	try {
		const info = uni.getSystemInfoSync();
		cachedPixelRatio = info.pixelRatio || 2;
	} catch {
		cachedPixelRatio = 2;
	}
	return cachedPixelRatio;
}

/** foo.png → foo@2x.png / foo@3x.png；已带 @2x/@3x 则原样返回 */
function withDensitySuffix(name: string, dpr: number): string {
	if (/@[23]x(\.[^.]+)?$/i.test(name) || name.includes("@2x.") || name.includes("@3x.")) {
		return name;
	}
	const i = name.lastIndexOf(".");
	if (i <= 0) return name;
	const base = name.slice(0, i);
	const ext = name.slice(i);
	if (dpr >= 3) return `${base}@3x${ext}`;
	if (dpr >= 2) return `${base}@2x${ext}`;
	return name;
}

export function parseimage(name: string): string {
	const densified = withDensitySuffix(name, getPixelRatio());
	return `${urlheader}/images2/${densified}`;
}

/** DBTI 匹配岗位头像：resources/images2/DBTI/头像/{岗位名}.png（岗位名去掉空格后与文件名一致） */
export function parseDbtiJobAvatar(jobName: string): string {
	const base = String(jobName ?? "")
		.trim()
		.replace(/\s+/g, "");
	const file = base ? `DBTI/头像/${base}.png` : "DBTI/头像1.png";
	return parseimage(file);
}

/** DBTI 结果页顶部大图：images2/DBTI/大图/{TYPE}-{称号}.png */
export function parseDbtiResultHero(typeCode: string, title: string): string {
	const type = String(typeCode ?? "")
		.trim()
		.replace(/\s+/g, "")
		.toUpperCase();
	const subtitle = String(title ?? "").trim();
	const file =
		type && subtitle
			? `DBTI/大图/${type}-${subtitle}.png`
			: "DBTI/结果大图.png";
	return parseimage(file);
}

/** 栏目详情页静态图（求职资料、岗位内推等），走旧版 images/ 目录，无 @2x/@3x */
export function parseLanmuImage(name: string): string {
	return `${urlheader}/images/${name}`;
}

/** 企业小图标/顶部大图只有单倍图，不走 @2x/@3x */
export function parseEnterpriseIcon(name: string): string {
	return `${urlheader}/images2/${name}`;
}

/** 专业热门度：后端 0–10，映射为 0–5 颗星 */
export function fieldStarParts(star: number): { full: number; half: boolean; empty: number } {
	const n = Math.max(0, Math.min(10, Math.floor(star || 0)));
	const full = Math.floor(n / 2);
	const half = n % 2 === 1;
	const empty = 5 - full - (half ? 1 : 0);
	return { full, half, empty };
}

/** 专业热门度：后端 0–10，展示时除以 2 得到 0–5 分 */
export function fieldHotScoreText(star: number): string {
	const n = Math.max(0, Math.min(10, Math.floor(star || 0)));
	const score = n / 2;
	return score.toFixed(1);
}

export function parseurl(url: string): string {
	return `https://${backendHost}:${backendPort}/${url}`;
}

export function navigator(url: string, args?: Record<string, any>) {
	let full = url;
	if (!full.startsWith("/pages/")) {
		const name = full.startsWith("/") ? full.substring(1) : full;
		const parts = name.split("/").filter(Boolean);
		const lastPart = parts[parts.length - 1] ?? "";
		const prevPart = parts.length >= 2 ? parts[parts.length - 2] : "";
		// 多数栏目为 pages/foo/bar/bar；DBTI 等多页目录为 pages/foo/bar/baz（不再重复末段）
		const repeatLeaf = parts.length <= 2 || lastPart === prevPart;
		full = repeatLeaf ? `/pages/${name}/${lastPart}` : `/pages/${name}`;
	}
	if (args && Object.keys(args).length > 0) {
		const query = Object.entries(args)
			.map(([key, val]) => `${encodeURIComponent(key)}=${encodeURIComponent(String(val))}`)
			.join("&");
		full += `?${query}`;
	}
	uni.navigateTo({
		url: full,
	});
}

/** 扫码落地页；返回时不应 navigateBack 到该页（会再次 redirect） */
export const DBTI_WX_SCAN_ENTRY = "pages/entry/dbti";

const MAIN_PAGE_PATH = "/pages/mainpage/mainpage";

function currentPageRoute(page: { route?: string } | undefined): string {
	return page?.route ?? "";
}

export function reLaunchMainPage(mainPath = MAIN_PAGE_PATH): void {
	clearDbtiStandaloneLaunch();
	uni.reLaunch({
		url: mainPath,
		fail(err) {
			console.error("reLaunchMainPage failed:", err);
			uni.showToast({ title: "无法返回首页", icon: "none" });
		},
	});
}

function wechatPageStackDepth(): number {
	try {
		// @ts-ignore 与微信实际返回能力一致，避免 getCurrentPages 多报一层
		if (typeof wx !== "undefined" && typeof wx.getCurrentPages === "function") {
			// @ts-ignore
			return wx.getCurrentPages().length;
		}
	} catch {
		/* fall through */
	}
	return getCurrentPages().length;
}

/** 无上一页时回到小程序首页（如扫码直进 DBTI） */
export function navigateBackOrMainPage(mainPath = MAIN_PAGE_PATH) {
	if (isDbtiStandaloneLaunch()) {
		reLaunchMainPage(mainPath);
		return;
	}
	const depth = wechatPageStackDepth();
	if (depth <= 1) {
		reLaunchMainPage(mainPath);
		return;
	}
	const pages = getCurrentPages();
	const prevRoute = currentPageRoute(pages[pages.length - 2]);
	if (prevRoute === DBTI_WX_SCAN_ENTRY) {
		reLaunchMainPage(mainPath);
		return;
	}
	uni.navigateBack({
		fail() {
			reLaunchMainPage(mainPath);
		},
	});
}

export function navigatorToCase(caseId: number) {
	if (!caseId) return;
	uni.navigateTo({
		url: `/pages/mainpage/casedetail/casedetail?id=${caseId}`,
		fail(err) {
			console.error("navigateTo casedetail failed:", err);
			uni.showToast({ title: "打开案例失败", icon: "none" });
		},
	});
}

export function KeFu() {
	navigator("/kefu");
}

function navigateToMiniProgram(appId: string, path: string) {
	// @ts-ignore
	if (typeof wx !== "undefined" && wx.navigateToMiniProgram) {
		// @ts-ignore
		wx.navigateToMiniProgram({ appId, path });
	} else {
		uni.showToast({ title: "请在微信小程序中打开", icon: "none" });
	}
}

/** 金牌求职家小程序 */
export function openGoldenQiuzhijiaMiniProgram(path = "") {
	navigateToMiniProgram(url_mpid, path);
}

export function openAiInterviewMiniProgram() {
	openGoldenQiuzhijiaMiniProgram("/pages/entry/share?o=store&type=39&id=2");
}

export function activateMainPageTab(index: number) {
	EventManager().call(SceneID.mainpage, EventType.mainpage_activate, [index]);
}

export function openOfficialAccountArticle(url: string) {
	const trimmed = url.trim();
	if (!trimmed) return;

	// @ts-ignore
	if (typeof wx !== "undefined" && wx.openOfficialAccountArticle) {
		// @ts-ignore
		wx.openOfficialAccountArticle({
			url: trimmed,
			success() {
				console.log("openOfficialAccountArticle success");
			},
			fail(err: any) {
				console.error("openOfficialAccountArticle fail", err);
				uni.showToast({
					title: "无法打开文章",
					icon: "none",
				});
			},
		});
	} else {
		console.log("openOfficialAccountArticle unsupported, fallback to web-view:", trimmed);
		openArticleWebView(trimmed);
	}
}

export function openArticleWebView(url: string) {
	const trimmed = url.trim();
	if (!trimmed) return;
	navigator("/pages/webview/webview", { url: trimmed });
}

export function openExternalUrl(url: string) {
	let trimmed = url.trim();
	if (!trimmed) return;
	if (!/^https?:\/\//i.test(trimmed)) {
		trimmed = `https://${trimmed}`;
	}
	navigator("/pages/webview/webview", { url: trimmed });
}

export function isOfficialAccountArticleUrl(url: string): boolean {
	try {
		const trimmed = url.trim();
		if (!trimmed) return false;
		return trimmed.includes("mp.weixin.qq.com");
	} catch {
		return false;
	}
}

export function stagStr(stag?: number | null): string {
	if (stag === 1) return "C9";
	if (stag === 2) return "985";
	if (stag === 3) return "211";
	if (stag === 4) return "双非";
	if (stag === 5) return "海外Top50";
	if (stag === 6) return "海外Top100";
	if (stag === 7) return "其他海外院校";
	return "未知";
}

export interface WechatNavMetrics {
	statusBarHeight: number;
	navBarHeight: number; // Total height including status bar
	capsuleTop: number;
	capsuleHeight: number;
	paddingHorizontal: number;
}

export function getWechatNavMetrics(): WechatNavMetrics {
	try {
		// @ts-ignore
		if (typeof wx !== "undefined" && wx.getMenuButtonBoundingClientRect) {
			// @ts-ignore
			const capsule = wx.getMenuButtonBoundingClientRect();
			const system = uni.getSystemInfoSync();
			const statusBar = system.statusBarHeight || 0;
			const capsuleTop = capsule.top;
			const capsuleHeight = capsule.height;
			const screenWidth = system.screenWidth;
			const paddingHorizontal = screenWidth - capsule.right;
			// navBarHeight is total height including status bar
			const navBarHeight = (capsuleTop - statusBar) * 2 + capsuleHeight + statusBar;
			return {
				statusBarHeight: statusBar,
				navBarHeight: navBarHeight,
				capsuleTop: capsuleTop,
				capsuleHeight: capsuleHeight,
				paddingHorizontal: paddingHorizontal,
			};
		}
	} catch (e) {
		console.error("Failed to get WeChat nav metrics:", e);
	}

	// Fallback for non-WeChat / H5 / error environments
	const system = uni.getSystemInfoSync();
	const statusBar = system.statusBarHeight || 20; // safe default
	const capsuleHeight = 32;
	const gap = 6;
	const capsuleTop = statusBar + gap;
	const navBarHeight = capsuleTop + capsuleHeight + gap;
	return {
		statusBarHeight: statusBar,
		navBarHeight: navBarHeight,
		capsuleTop: capsuleTop,
		capsuleHeight: capsuleHeight,
		paddingHorizontal: 16,
	};
}

/** 列表/详情标签行：在 Excel 标签后追加公司层级（央企一级/二级等） */
export function enterpriseDisplayTags(enterprise: Pick<Enterprise, "tags" | "level">): string[] {
	const tags = [...(enterprise.tags ?? [])];
	const levelLabel = enterprise.level?.value?.trim();
	if (levelLabel && !tags.includes(levelLabel)) {
		tags.push(levelLabel);
	}
	return tags;
}
