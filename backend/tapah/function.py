import hashlib
import os
import re
import threading
import time

import openpyxl
import requests

from tapah import data
from tapah import reserved
from tapah.struct import MySQLPool, Zone, Sector, Level, Field, Question, Article, Enterprise, Case, User, DbtiQuestion, DbtiResult, DbtiJob

DBTI_XLSX_FILENAME = "DBTI.xlsx"
DBTI_WXACODE_PAGE = "pages/entry/dbti"
DBTI_SHEET_QUESTIONS = "问题"
DBTI_SHEET_RESULTS = "结果"
DBTI_SHEET_JOBS = "岗位"

def resolve_config_dir() -> str:
	base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
	for candidate in (
		os.path.join(base, "config"),
		os.path.normpath(os.path.join(base, "..", "config")),
	):
		if os.path.isfile(os.path.join(candidate, "parse.py")):
			return candidate
	return os.path.join(base, "config")

def dbti_config_path() -> str:
	return os.path.join(resolve_config_dir(), DBTI_XLSX_FILENAME)

def _cell_str(value) -> str:
	if value is None:
		return ""
	if isinstance(value, str):
		return value.strip()
	return str(value).strip()


def _dbti_read_topic_content_pairs(ws, row: int, col_pairs: list) -> list:
	"""从工作表读取多组「主题, 说明」列对，跳过两组皆空的条目。"""
	out = []
	for c_topic, c_content in col_pairs:
		topic = _cell_str(ws.cell(row, c_topic).value)
		content = _cell_str(ws.cell(row, c_content).value)
		if not topic and not content:
			continue
		out.append({"topic": topic, "content": content})
	return out

def load_dbti_from_xlsx(path=None) -> None:
	target = path or dbti_config_path()
	data.dbti_questions.clear()
	data.dbti_results.clear()
	data.dbti_jobs.clear()
	if not os.path.isfile(target):
		print(f"load_dbti_from_xlsx: file not found: {target}", flush=True)
		return
	wb = openpyxl.load_workbook(target, read_only=True, data_only=True)
	required = (DBTI_SHEET_QUESTIONS, DBTI_SHEET_RESULTS, DBTI_SHEET_JOBS)
	for name in required:
		if name not in wb.sheetnames:
			wb.close()
			raise ValueError(f"{DBTI_XLSX_FILENAME} 缺少 sheet: {name}")
	ws_q = wb[DBTI_SHEET_QUESTIONS]
	qid = 0
	for row in range(2, ws_q.max_row + 1):
		text = _cell_str(ws_q.cell(row, 1).value)
		if not text:
			continue
		qid += 1
		data.dbti_questions.append(DbtiQuestion(
			qid,
			text,
			_cell_str(ws_q.cell(row, 2).value),
			_cell_str(ws_q.cell(row, 3).value),
			_cell_str(ws_q.cell(row, 4).value),
			_cell_str(ws_q.cell(row, 5).value),
		))
	ws_r = wb[DBTI_SHEET_RESULTS]
	# 「结果」sheet：A 类型 B 人设标题 C–E 岗位名 F 职业性格简介；
	# G–N 业务知识 4 组（主题+说明），O–U 建议积累 3 组，V–Z… 若只有 26 列则为 准备方向 3 组占 21–26
	# 列索引（1-based）：业务 (7,8)…(13,14)；积累 (15,16)…(19,20)；笔面试 (21,22)…(25,26)
	_biz_pairs = [(7, 8), (9, 10), (11, 12), (13, 14)]
	_exp_pairs = [(15, 16), (17, 18), (19, 20)]
	_prep_pairs = [(21, 22), (23, 24), (25, 26)]
	for row in range(2, ws_r.max_row + 1):
		type_code = _cell_str(ws_r.cell(row, 1).value)
		if not type_code:
			continue
		jobs = []
		for col in (3, 4, 5):
			job = _cell_str(ws_r.cell(row, col).value)
			if job:
				jobs.append(job)
		intro = _cell_str(ws_r.cell(row, 6).value)
		biz = _dbti_read_topic_content_pairs(ws_r, row, _biz_pairs)
		exp = _dbti_read_topic_content_pairs(ws_r, row, _exp_pairs)
		prep = _dbti_read_topic_content_pairs(ws_r, row, _prep_pairs)
		data.dbti_results.append(DbtiResult(
			type_code,
			_cell_str(ws_r.cell(row, 2).value),
			jobs,
			personality_intro=intro,
			business_knowledge=biz,
			experience_suggestions=exp,
			interview_prep=prep,
		))
	ws_j = wb[DBTI_SHEET_JOBS]
	for row in range(2, ws_j.max_row + 1):
		name = _cell_str(ws_j.cell(row, 1).value)
		if not name:
			continue
		data.dbti_jobs.append(DbtiJob(
			name,
			_cell_str(ws_j.cell(row, 2).value),
			_cell_str(ws_j.cell(row, 3).value),
		))
	wb.close()
	print(
		f"dbti: questions={len(data.dbti_questions)} results={len(data.dbti_results)} jobs={len(data.dbti_jobs)}",
		flush=True,
	)

def dbti_config_to_json() -> dict:
	return {
		"questions": [q.to_dict() for q in data.dbti_questions],
		"results": [r.to_dict() for r in data.dbti_results],
		"jobs": [j.to_dict() for j in data.dbti_jobs],
	}

def wechat_mini_credentials():
	return data.appid, data.appsecret

def wechat_access_token():
	appid, secret = wechat_mini_credentials()
	resp = requests.get(
		"https://api.weixin.qq.com/cgi-bin/token",
		params = {"appid": appid, "secret": secret, "grant_type": "client_credential"},
		timeout = 15,
	)
	payload = resp.json()
	token = payload.get("access_token")
	if not token:
		raise ValueError(payload.get("errmsg", "获取 access_token 失败"))
	return token

def fetch_dbti_wxacode(env_version: str = "release", scene: str = "dbti") -> bytes:
	if env_version not in ("release", "trial", "develop"):
		env_version = "release"
	token = wechat_access_token()
	url = f"https://api.weixin.qq.com/wxa/getwxacodeunlimit?access_token={token}"
	body = {
		"page": DBTI_WXACODE_PAGE,
		"scene": (scene or "dbti")[:32],
		"check_path": False,
		"env_version": env_version,
		"width": 430,
	}
	resp = requests.post(url, json = body, timeout = 30)
	content_type = (resp.headers.get("Content-Type") or "").lower()
	if "json" in content_type or resp.content[:1] == b"{":
		err = resp.json()
		raise ValueError(err.get("errmsg", "微信生成小程序码失败"))
	return resp.content

def keep_mysql_alive():
	while True:
		time.sleep(reserved.mysql_keepalive_interval)
		try:
			data.mysql_conn.ping(reconnect = True)
		except:
			pass

def fetch_article_meta(url):
	meta = {
		"title": "",
		"description": "",
		"accountName": "",
		"accountIcon": "",
		"publishTime": 0,
	}
	if not url or not str(url).strip():
		return meta
	resp = None
	status_code = 0
	html = ""
	try:
		resp = requests.get(
			url,
			headers = {
				"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
				"Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
				"Accept-Language": "zh-CN,zh;q=0.9",
				"Referer": "https://mp.weixin.qq.com/",
				"Connection": "close",
			},
			timeout = (5.0, 10.0),
			allow_redirects = True,
		)
		status_code = resp.status_code
		html = resp.text
		m = re.search(r'<meta\s+property=["\']og:title["\']\s+content=["\'](.*?)["\']', html)
		if m: meta["title"] = m.group(1)
		if not meta["title"]:
			m = re.search(r'<title>(.*?)</title>', html)
			if m: meta["title"] = m.group(1)
		m = re.search(r'<meta\s+property=["\']og:description["\']\s+content=["\'](.*?)["\']', html)
		if m: meta["description"] = m.group(1)
		if not meta["description"]:
			m = re.search(r'<meta\s+name=["\']description["\']\s+content=["\'](.*?)["\']', html)
			if m: meta["description"] = m.group(1)
		m = re.search(r'<meta\s+property=["\']og:article:author["\']\s+content=["\'](.*?)["\']', html)
		if m: meta["accountName"] = m.group(1)
		if not meta["accountName"]:
			m = re.search(r'var\s+nickname\s*=\s*htmlDecode\s*\(\s*"([^"]*)"', html)
			if m: meta["accountName"] = m.group(1)
		if not meta["accountName"]:
			m = re.search(r'id="js_name"[^>]*>([^<]+)<', html)
			if m: meta["accountName"] = m.group(1).strip()
		m = re.search(r'<meta\s+property=["\']og:image["\']\s+content=["\'](.*?)["\']', html)
		if m: meta["accountIcon"] = m.group(1)
		if not meta["accountIcon"]:
			m = re.search(r'var\s+msg_cdn_url\s*=\s*"([^"]+)"', html)
			if m: meta["accountIcon"] = m.group(1)
		for pattern in (
			r'var\s+ct\s*=\s*"(\d{10})"',
			r'var\s+create_time\s*=\s*"?(\d{10})"?',
			r'publish_time\s*=\s*"?(\d{10})"?',
		):
			m = re.search(pattern, html)
			if m:
				meta["publishTime"] = int(m.group(1))
				break
	except Exception as e:
		print(f"fetch_article_meta error: {url} -> {e}", flush = True)
		return meta
	finally:
		if resp is not None:
			try:
				resp.raw.close()
			except Exception:
				pass
			try:
				resp.close()
			except Exception:
				pass
	if meta["title"]:
		print(f"fetch_article_meta: {url} -> {meta['title']}", flush = True)
	else:
		print(f"fetch_article_meta: {url} -> (empty) status={status_code} len={len(html)}", flush = True)
	return meta

def create_article(url, update = None, fetch_meta = True):
	url = (url or "").strip()
	if update is None:
		update = int(time.time())
	if not fetch_meta:
		return Article(url, int(update))
	meta = fetch_article_meta(url)
	return article_from_fetched_meta(url, int(update), meta)

def article_from_fetched_meta(url, update, meta):
	publish_time = int(meta.get("publishTime") or 0)
	return Article(
		url,
		int(update),
		meta.get("title") or "",
		meta.get("description") or "",
		meta.get("accountName") or "",
		meta.get("accountIcon") or "",
		publish_time,
	)

ARTICLE_DB_SELECT = """
SELECT id, enterprise_id, `index`, article, `update`,
	title, description, account_name, account_icon, publish_time
FROM qzj_enterprise_article
"""

ARTICLE_INSERT_SQL = """
INSERT INTO qzj_enterprise_article(
	enterprise_id, `index`, article, `update`,
	title, description, account_name, account_icon, publish_time
) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
"""

ARTICLE_INSERT_IGNORE_SQL = """
INSERT IGNORE INTO qzj_enterprise_article(
	enterprise_id, `index`, article, `update`,
	title, description, account_name, account_icon, publish_time
) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
"""

def article_from_db_row(row):
	"""row: id, enterprise_id, index, article, update, title, description, account_name, account_icon, publish_time"""
	url = (row[3] or "").strip()
	update = int(row[4] or 0)
	title = row[5] if len(row) > 5 and row[5] is not None else ""
	description = row[6] if len(row) > 6 and row[6] is not None else ""
	account_name = row[7] if len(row) > 7 and row[7] is not None else ""
	account_icon = row[8] if len(row) > 8 and row[8] is not None else ""
	publish_time = int(row[9] or 0) if len(row) > 9 else 0
	return Article(url, update, title, description, account_name, account_icon, publish_time)

def article_insert_params(enterprise_id, index, info: Article):
	return (
		enterprise_id,
		index,
		info.article,
		int(info.update),
		info.title or "",
		info.description or "",
		info.accountName or "",
		info.accountIcon or "",
		int(info.publishTime or 0),
	)

def articles_to_json(articles):
	return [article.to_dict() for article in articles]

def init_config():
	data.mysql_pool = MySQLPool() 

	threading.Thread(target  = keep_mysql_alive, daemon = True).start()

	conn = data.mysql_pool.apply()
	cursor = conn.cursor()

	cursor.execute("SELECT * FROM qzj_zone")
	result = cursor.fetchall()
	for row in result:
		zone = Zone(row[0], row[1])
		data.zonelist.append(zone)
	print(f'zone: {len(data.zonelist)}')

	cursor.execute("SELECT * FROM qzj_sector")
	result = cursor.fetchall()
	for row in result:
		sector = Sector(row[0], row[1])
		data.sectorlist.append(sector)
	print(f'sector: {len(data.sectorlist)}')

	cursor.execute("SELECT * FROM qzj_level")
	result = cursor.fetchall()
	for row in result:
		level = Level(row[0], row[1])
		data.levellist.append(level)
	print(f'level: {len(data.levellist)}')

	cursor.execute("SELECT * FROM qzj_field")
	result = cursor.fetchall()
	for row in result:
		field = Field(row[0], row[1], row[2].split(','), row[3], row[4], row[5])
		data.fieldlist.append(field)
	print(f'field: {len(data.fieldlist)}')

	cursor.execute("SELECT id, agent, question FROM qzj_questions ORDER BY id")
	result = cursor.fetchall()
	for row in result:
		data.questionlist.append(Question(row[0], row[1], row[2]))
	print(f'question: {len(data.questionlist)}')

	cursor.execute("SELECT * FROM qzj_enterprise")
	result = cursor.fetchall()
	for row in result:
		if len(row) > 17:
			mapping_val = row[16]
			englishname_val = row[17] if len(row) > 18 else ""
			growth_val = row[18]
		else:
			mapping_val = row[16] if len(row) > 16 else ""
			englishname_val = row[17] if len(row) > 17 else ""
			growth_val = '否'
		enterprise = Enterprise(row[0], row[1], row[2], row[3], row[11], row[4], row[5], row[6], row[7], row[9], row[10], row[8], row[12], row[13], row[14], row[15], growth_val, mapping_val, englishname_val)
		print(f'enterprise: {enterprise.id} {enterprise.englishname} {enterprise.growth} {enterprise.mapping}')
		data.enterpriselist.append(enterprise)
	print(f'enterprise: {len(data.enterpriselist)}', flush = True)

	cursor.execute("SELECT * FROM qzj_enterprise_field")
	result = cursor.fetchall()
	enterprise_by_id = {enterprise.id: enterprise for enterprise in data.enterpriselist}
	for row in result:
		enterprise = enterprise_by_id.get(row[1])
		if enterprise is not None:
			enterprise.addfield(row[2])

	cursor.execute(ARTICLE_DB_SELECT)
	article_rows = cursor.fetchall()

	cursor.execute("SELECT * FROM qzj_case")
	result = cursor.fetchall()
	for row in result:
		case = Case(row[0], row[1], row[2], row[3], row[4].split(','), row[5], row[6], row[7], row[8], row[9], row[10], row[11], row[12], row[13], row[14])
		data.caselist.append(case)
	print(f'case: {len(data.caselist)}')

	cursor.execute("SELECT * FROM qzj_user")
	result = cursor.fetchall()
	for row in result:
		user = User(row[0], row[1])
		user.nickname = row[2]
		user.avatar = row[3]
		user.field = row[4].split(',') if row[4] else []
		user.enterprise = row[5].split(',') if row[5] else []
		data.userlist[user.openid] = user
	print(f'user: {len(data.userlist)}')

	cursor.close()
	data.mysql_pool.release(conn)

	loaded_articles = 0
	for article in article_rows:
		enterprise = enterprise_by_id.get(article[1])
		if enterprise is None:
			continue
		info = article_from_db_row(article)
		if article[2] == 1:
			enterprise.article1.append(info)
		elif article[2] == 2:
			enterprise.article2.append(info)
		loaded_articles += 1
	print(f"loaded {loaded_articles} articles from cache", flush = True)
	print(f'enterprise: {len(data.enterpriselist)}', flush = True)

	load_dbti_from_xlsx()

def favorite_ids_to_json(values):
	ids = []
	for value in values or []:
		if value is None or value == "":
			continue
		try:
			ids.append(int(value))
		except (TypeError, ValueError):
			pass
	return ids

def md5_hex(text: str) -> str:
	return hashlib.md5(text.encode("utf-8")).hexdigest()
