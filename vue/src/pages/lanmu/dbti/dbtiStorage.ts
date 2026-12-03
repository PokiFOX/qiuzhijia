export const DBTI_STORAGE_KEY = "dbti_test_progress";
export const DBTI_COMPLETED_KEY = "dbti_test_completed";
export const DBTI_RESULT_SNAPSHOT_KEY = "dbti_result_snapshot";
export const DBTI_REPORT_PHONE_KEY = "dbti_report_phone";
export const DBTI_REPORT_AGREED_KEY = "dbti_report_agreed";
export const DBTI_REPORT_UNLOCK_URL = "/pages/lanmu/dbti/report-unlock";
export const DBTI_RESULT_URL = "/pages/lanmu/dbti/result";
export const DBTI_QR_ENTRY_PATH = "pages/entry/dbti";
export const DBTI_QRCODE_URL = "/pages/lanmu/dbti/qrcode";
/** 改返回逻辑时递增，vConsole 搜此串即可判断是否新包 */
export const DBTI_UI_BUILD_TAG = "relaunch-back-10";
/** 扫码/单页栈进入 DBTI，返回时应 reLaunch 首页而非 navigateBack */
export const DBTI_STANDALONE_LAUNCH_KEY = "dbti_standalone_launch";

export function markDbtiStandaloneLaunch(): void {
	try {
		uni.setStorageSync(DBTI_STANDALONE_LAUNCH_KEY, 1);
	} catch (e) {
		console.error("markDbtiStandaloneLaunch", e);
	}
}

export function clearDbtiStandaloneLaunch(): void {
	try {
		uni.removeStorageSync(DBTI_STANDALONE_LAUNCH_KEY);
	} catch (e) {
		console.error("clearDbtiStandaloneLaunch", e);
	}
}

export function isDbtiStandaloneLaunch(): boolean {
	try {
		return !!uni.getStorageSync(DBTI_STANDALONE_LAUNCH_KEY);
	} catch {
		return false;
	}
}

/** 清除答题进度与结果，用于「重新开始测试」 */
export function clearDbtiTestStorage(): void {
	const keys = [
		DBTI_STORAGE_KEY,
		DBTI_COMPLETED_KEY,
		DBTI_RESULT_SNAPSHOT_KEY,
		DBTI_REPORT_PHONE_KEY,
		DBTI_REPORT_AGREED_KEY,
	];
	for (const k of keys) {
		try {
			uni.removeStorageSync(k);
		} catch (e) {
			console.error("clearDbtiTestStorage", k, e);
		}
	}
}

/** 已保存合法手机号（与解锁页校验一致） */
export function hasDbtiReportPhoneInStorage(): boolean {
	try {
		const phone = String(uni.getStorageSync(DBTI_REPORT_PHONE_KEY) ?? "").trim();
		return /^1[3-9]\d{9}$/.test(phone);
	} catch {
		return false;
	}
}

/** 本地已标记完成且答题记录齐全（不依赖题库接口是否已返回） */
export function isDbtiTestCompletedInStorage(): boolean {
	try {
		const completed =
			uni.getStorageSync(DBTI_COMPLETED_KEY) === "1" ||
			uni.getStorageSync(DBTI_COMPLETED_KEY) === true;
		if (!completed) return false;
		const raw = uni.getStorageSync(DBTI_STORAGE_KEY);
		if (!raw) return false;
		const parsed = JSON.parse(String(raw)) as { answers?: unknown[] };
		const answers = Array.isArray(parsed.answers) ? parsed.answers : [];
		if (answers.length === 0) return false;
		return answers.every((a) => a === "A" || a === "B");
	} catch {
		return false;
	}
}
