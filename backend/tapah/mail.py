import json
import re
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Iterable, List, Optional

from tapah import data

SMTP_HOST = "smtp.exmail.qq.com"
SMTP_PORT = 465
SMTP_USER = "weiwei@cascalyon.cn"
SMTP_PASSWORD = "monWDn3HnBLnao6K"
SMTP_FROM = "求职家 DBTI <weiwei@cascalyon.cn>"
DBTI_NOTIFY_EMAILS = ["weiwei@cascalyon.cn"]

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _parse_emails_cell(cell) -> List[str]:
	if cell is None:
		return []
	if isinstance(cell, list):
		return [str(x).strip() for x in cell if str(x).strip()]
	if isinstance(cell, (bytes, bytearray)):
		cell = cell.decode("utf-8", errors="replace")
	if isinstance(cell, str):
		s = cell.strip()
		if not s:
			return []
		try:
			parsed = json.loads(s)
			if isinstance(parsed, list):
				return [str(x).strip() for x in parsed if str(x).strip()]
		except json.JSONDecodeError:
			pass
	return []


def normalize_email_list(raw) -> List[str]:
	if raw is None:
		return []
	if isinstance(raw, str):
		parts = re.split(r"[,，;\s\n]+", raw)
	elif isinstance(raw, list):
		parts = [str(x) for x in raw]
	else:
		parts = [str(raw)]
	out: List[str] = []
	for p in parts:
		addr = p.strip()
		if not addr:
			continue
		if not _EMAIL_RE.match(addr):
			raise ValueError(f"邮箱格式不正确: {addr}")
		if addr not in out:
			out.append(addr)
	return out


def get_dbti_notify_emails() -> List[str]:
	try:
		conn = data.mysql_pool.apply()
		cursor = conn.cursor()
		cursor.execute("SELECT notify_emails FROM qzj_dbti_mail_config WHERE id = 1")
		row = cursor.fetchone()
		cursor.close()
		data.mysql_pool.release(conn)
		emails = _parse_emails_cell(row[0]) if row else []
		if emails:
			return emails
	except Exception as e:
		print("get_dbti_notify_emails failed:", e, flush=True)
	return list(DBTI_NOTIFY_EMAILS)


def set_dbti_notify_emails(emails: List[str]) -> List[str]:
	normalized = normalize_email_list(emails)
	payload = json.dumps(normalized, ensure_ascii=False)
	conn = data.mysql_pool.apply()
	cursor = conn.cursor()
	try:
		cursor.execute(
			"""
			INSERT INTO qzj_dbti_mail_config (id, notify_emails)
			VALUES (1, CAST(%s AS JSON))
			ON DUPLICATE KEY UPDATE notify_emails = VALUES(notify_emails)
			""",
			(payload,),
		)
		conn.conn.commit()
	except Exception:
		try:
			conn.conn.rollback()
		except Exception:
			pass
		raise
	finally:
		cursor.close()
		data.mysql_pool.release(conn)
	return normalized


def send_mail(
	to_addrs: Iterable[str],
	subject: str,
	html_body: str,
	text_body: Optional[str] = None,
) -> None:
	to_list = [a.strip() for a in to_addrs if a and str(a).strip()]
	if not to_list:
		print("send_mail: no recipients", flush=True)
		return

	msg = MIMEMultipart("alternative")
	msg["Subject"] = subject
	msg["From"] = SMTP_FROM
	msg["To"] = ", ".join(to_list)

	plain = text_body if text_body is not None else _strip_html(html_body)
	msg.attach(MIMEText(plain, "plain", "utf-8"))
	msg.attach(MIMEText(html_body, "html", "utf-8"))

	with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT) as smtp:
		smtp.login(SMTP_USER, SMTP_PASSWORD)
		smtp.sendmail(SMTP_USER, to_list, msg.as_string())


def _strip_html(html: str) -> str:
	import re

	return re.sub(r"<[^>]+>", "", html).replace("&nbsp;", " ").strip()


def _esc(s: str) -> str:
	return (
		str(s or "")
		.replace("&", "&amp;")
		.replace("<", "&lt;")
		.replace(">", "&gt;")
		.replace('"', "&quot;")
	)


def send_dbti_appointment_notification(
	*,
	phone: str,
	dbti_type: str,
	recommended_jobs: str,
	target_direction: str,
	current_stage: str,
	difficulties: List[str],
	contact_time: str,
	lead_level: str,
) -> None:
	diff_text = "、".join(difficulties) if difficulties else "—"
	subject = f"【DBTI预约】{phone} · {dbti_type}"
	html = f"""
<div style="font-family: sans-serif; font-size: 14px; color: #222;">
  <p>收到一条新的 DBTI 结果页预约：</p>
  <table cellpadding="6" cellspacing="0" border="0" style="border-collapse: collapse;">
    <tr><td><b>手机号</b></td><td>{_esc(phone)}</td></tr>
    <tr><td><b>DBTI 类型</b></td><td>{_esc(dbti_type)}</td></tr>
    <tr><td><b>推荐岗位</b></td><td>{_esc(recommended_jobs or "—")}</td></tr>
    <tr><td><b>目标方向</b></td><td>{_esc(target_direction)}</td></tr>
    <tr><td><b>当前阶段</b></td><td>{_esc(current_stage)}</td></tr>
    <tr><td><b>当前困难</b></td><td>{_esc(diff_text)}</td></tr>
    <tr><td><b>方便联系时间</b></td><td>{_esc(contact_time)}</td></tr>
    <tr><td><b>意向等级</b></td><td>{_esc(lead_level)}</td></tr>
  </table>
</div>
"""
	try:
		send_mail(get_dbti_notify_emails(), subject, html)
	except Exception as e:
		print("send_dbti_appointment_notification failed:", e, flush=True)