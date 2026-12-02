#!/usr/bin/env python3
"""
一次性回填 qzj_enterprise_article 的微信元数据（title、description 等）。

用法（在 config 目录下）:
  python backfill_article_meta.py
  python backfill_article_meta.py --force
  python backfill_article_meta.py --workers 4

先执行 backend/sql/qzj_enterprise_article_meta.sql 再运行本脚本。
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

import mysql.connector

_CONFIG_DIR = os.path.dirname(os.path.abspath(__file__))
_BACKEND_DIR = os.path.normpath(os.path.join(_CONFIG_DIR, "..", "backend"))
if _CONFIG_DIR not in sys.path:
	sys.path.insert(0, _CONFIG_DIR)
if _BACKEND_DIR not in sys.path:
	sys.path.insert(0, _BACKEND_DIR)

from tapah import reserved  # noqa: E402
from tapah import function  # noqa: E402

UPDATE_SQL = """
UPDATE qzj_enterprise_article SET
	title = %s,
	description = %s,
	account_name = %s,
	account_icon = %s,
	publish_time = %s
WHERE id = %s
"""


def connect():
	return mysql.connector.connect(
		host=reserved.mysql_host,
		port=reserved.mysql_port,
		user=reserved.mysql_username,
		password=reserved.mysql_password,
		database=reserved.mysql_database,
		auth_plugin="caching_sha2_password",
	)


def fetch_and_build(row_id: int, url: str, retries: int = 2):
	last_err = None
	for attempt in range(retries + 1):
		try:
			meta = function.fetch_article_meta(url)
			return row_id, url, meta, None
		except Exception as e:
			last_err = e
			if attempt < retries:
				time.sleep(1.5 * (attempt + 1))
	return row_id, url, None, last_err


def main():
	parser = argparse.ArgumentParser(description="回填企业文章微信元数据到 MySQL")
	parser.add_argument("--force", action="store_true", help="忽略已有 title，全量重抓")
	parser.add_argument("--workers", type=int, default=4, help="并发抓取线程数")
	args = parser.parse_args()

	conn = connect()
	cursor = conn.cursor()
	if args.force:
		cursor.execute("SELECT id, article FROM qzj_enterprise_article WHERE article IS NOT NULL AND article != ''")
	else:
		cursor.execute(
			"""
			SELECT id, article FROM qzj_enterprise_article
			WHERE article IS NOT NULL AND article != ''
			  AND (title IS NULL OR title = '')
			"""
		)
	rows = cursor.fetchall()
	total = len(rows)
	print(f"rows to backfill: {total}", flush=True)
	if total == 0:
		cursor.close()
		conn.close()
		return

	ok = 0
	fail = 0
	workers = max(1, min(args.workers, 8))

	with ThreadPoolExecutor(max_workers=workers) as pool:
		futures = [pool.submit(fetch_and_build, row[0], row[1]) for row in rows]
		done = 0
		for fut in as_completed(futures):
			done += 1
			row_id, url, meta, err = fut.result()
			if err or not meta or not (meta.get("title") or "").strip():
				fail += 1
				print(f"[{done}/{total}] FAIL id={row_id} {url} -> {err or 'empty title'}", flush=True)
				continue
			publish_time = int(meta.get("publishTime") or 0)
			cursor.execute(
				UPDATE_SQL,
				(
					meta.get("title") or "",
					meta.get("description") or "",
					meta.get("accountName") or "",
					meta.get("accountIcon") or "",
					publish_time,
					row_id,
				),
			)
			conn.commit()
			ok += 1
			if done == 1 or done % 10 == 0 or done == total:
				print(f"[{done}/{total}] ok={ok} fail={fail} latest: {meta.get('title')}", flush=True)

	cursor.close()
	conn.close()
	print(f"done: ok={ok} fail={fail}", flush=True)


if __name__ == "__main__":
	main()