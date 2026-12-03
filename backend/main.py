import asyncio
import base64
import datetime
import json
import os
import sys
import time
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
import faulthandler
import requests
import shutil
import subprocess
import re
from typing import Optional

from tapah import const
from tapah import data
from tapah import function
from tapah import chatai
from tapah import mail
from tapah.struct import Linq, Zone, Level, Sector, Field, Enterprise, Case, User, Question

@asynccontextmanager
async def lifespan(app: FastAPI):
	function.init_config()
	faulthandler.enable()
	os.makedirs('upload/avatars', exist_ok = True)
	yield

os.makedirs('upload/avatars', exist_ok = True)
app = FastAPI(lifespan = lifespan)
app.mount('/avatars', StaticFiles(directory = 'upload/avatars'), name = 'avatars')
app.add_middleware(
	CORSMiddleware,
	allow_origins = ["*"],
	allow_credentials = True,
	allow_methods = ["*"],
	allow_headers = ["*"],
)

def resolve_config_dir() -> str:
	return function.resolve_config_dir()

def decode_xlsx_upload(body: dict) -> bytes:
	filedata = body.get("filedata")
	encoding = body.get("encoding")
	if encoding == "base64":
		return base64.b64decode(filedata)
	return filedata.encode("latin1")

def xlsx_download_response(path: str, filename: str):
	with open(path, "rb") as f:
		raw = f.read()
	return JSONResponse(content = {
		"code": 0,
		"status": "success",
		"filename": filename,
		"encoding": "base64",
		"filedata": base64.b64encode(raw).decode("ascii"),
	})

def normalize_filter_ids(value):
	if value is None:
		return []
	if isinstance(value, list):
		return [int(x) for x in value if int(x) != 0]
	v = int(value)
	return [] if v == 0 else [v]

def field_matches_token(fld, token):
	t = token.strip()
	if not t:
		return False
	return t in fld.mapping

def normalize_detail_for_storage(detail, enterpriselist) -> str:
	text = str(detail or "").strip()
	if not text:
		return "[]"
	ent_name_to_id = {e.name: e.id for e in enterpriselist}
	if text.startswith("[") and text.endswith("]"):
		items = json.loads(text)
		if not isinstance(items, list):
			raise ValueError("detail json must be an array")
		normalized = []
		for item in items:
			if not isinstance(item, dict):
				raise ValueError("experience item must be an object")
			name = str(item.get("enterpriseName", "")).strip()
			ent_id = item.get("enterpriseId")
			department = str(item.get("department", "")).strip()
			position = str(item.get("position", "")).strip()
			if not name:
				raise ValueError("enterpriseName required")
			if ent_id is None:
				ent_id = ent_name_to_id.get(name)
			if ent_id is None:
				raise ValueError(f"enterprise not found: {name}")
			normalized.append({
				"enterpriseId": int(ent_id),
				"enterpriseName": name,
				"department": department,
				"position": position,
			})
		return json.dumps(normalized, ensure_ascii=False)
	if "|" in text:
		experiences = []
		for segment in text.split(","):
			segment = segment.strip()
			if not segment:
				continue
			parts = [p.strip() for p in segment.split("|")]
			if len(parts) != 3 or not all(parts):
				raise ValueError(f"invalid pipe segment: {segment}")
			company, department, position = parts
			ent_id = ent_name_to_id.get(company)
			if ent_id is None:
				raise ValueError(f"enterprise not found: {company}")
			experiences.append({
				"enterpriseId": ent_id,
				"enterpriseName": company,
				"department": department,
				"position": position,
			})
		return json.dumps(experiences, ensure_ascii=False)
	return text

def serialize_case(case, ent):
	detail_text = str(case.detail or "").strip()
	experiences = []
	if detail_text.startswith("[") and detail_text.endswith("]"):
		try:
			items = json.loads(detail_text)
		except json.JSONDecodeError:
			items = []
		if isinstance(items, list):
			for item in items:
				if not isinstance(item, dict):
					continue
				ent_id = item.get("enterpriseId")
				name = str(item.get("enterpriseName", "")).strip()
				if ent_id is not None and not name:
					ent_row = Linq(data.enterpriselist).find(lambda e: e.id == ent_id, None)
					if ent_row is not None:
						name = ent_row.name
				experiences.append({
					"enterpriseId": ent_id,
					"enterpriseName": name,
					"department": str(item.get("department", "")).strip(),
					"position": str(item.get("position", "")).strip(),
				})
	return {
		"id": case.id,
		"name": case.name,
		"enterprise": case.enterprise,
		"enticon": ent.icon,
		"entname": ent.name,
		"field": case.field,
		"tags": case.tags,
		"student": case.student,
		"school1": case.school1,
		"stag1": case.stag1,
		"field1": case.field1,
		"school2": case.school2,
		"stag2": case.stag2,
		"field2": case.field2,
		"year": case.year,
		"experiences": experiences,
		"detail": case.detail,
		"dep": case.dep,
	}

def _query_case_display(
	enterprise_id, level, sector, field, stag1, stag2, year, page, exclude_id=0, reference_id=0,
):
	enterprise = Linq(data.enterpriselist).find(lambda e: e.id == enterprise_id, None)
	if enterprise_id != 0 and enterprise is None:
		return None
	matched = []
	for case in data.caselist:
		ent = Linq(data.enterpriselist).find(lambda e: e.id == case.enterprise)
		if ent is None:
			continue
		if level != 0 and ent.level != level:
			continue
		if sector != 0 and ent.sector != sector:
			continue
		if field != 0 and case.field != field:
			continue
		if enterprise_id != 0 and enterprise is not None and enterprise.id != case.enterprise:
			continue
		if stag1 != 0 and case.stag1 != stag1:
			continue
		if stag2 != 0 and case.stag2 != stag2:
			continue
		if year == 1 and case.year != 2026:
			continue
		if year == 2 and case.year == 2026:
			continue
		matched.append((case, ent))
	cases = [item[0] for item in matched]
	ent_map = {item[0].id: item[1] for item in matched}
	primary = None
	if page == 1 and exclude_id == 0 and cases:
		primary = sorted(cases, key=lambda c: (
			-(c.year or 0),
			-(1 if c.school2 and str(c.school2).strip() else 0),
			min([s for s in (c.stag1, c.stag2) if s is not None and s > 0], default=999),
			c.id,
		))[0]
	reference = None
	if reference_id != 0:
		for ref_case in data.caselist:
			if ref_case.id == reference_id:
				reference = ref_case
				break
	elif primary is not None:
		reference = primary
	exclude_ids = set()
	if primary is not None:
		exclude_ids.add(primary.id)
	if exclude_id != 0:
		exclude_ids.add(exclude_id)
	similar_raw = [c for c in cases if c.id not in exclude_ids]
	if not similar_raw:
		similar_sorted = similar_raw
	elif reference is None:
		similar_sorted = sorted(similar_raw, key=lambda c: c.id)
	else:
		ref_schools = [s for s in (reference.school1, reference.school2) if s and str(s).strip()]
		if not ref_schools:
			similar_sorted = sorted(similar_raw, key=lambda c: c.id)
		else:
			similar_sorted = sorted(similar_raw, key=lambda c: (
				not any(s == c.school1 or s == c.school2 for s in ref_schools),
				c.id,
			))
	similar_total = len(similar_sorted)
	start = (page - 1) * const.page_size
	end = page * const.page_size
	page_items = similar_sorted[start:end]
	primary_dict = None
	if primary is not None:
		ent = ent_map.get(primary.id)
		if ent is not None:
			primary_dict = serialize_case(primary, ent)
	similarlist = []
	for case in page_items:
		ent = ent_map.get(case.id)
		if ent is not None:
			similarlist.append(serialize_case(case, ent))
	return {
		"primary": primary_dict,
		"similarlist": similarlist,
		"similar_total": similar_total,
		"pagesize": const.page_size,
	}

@app.get("/")
async def entry():
	return {"message": "求职家后台."}

@app.get("/query_zonelist")
async def query_zonelist(req: Request):
	return JSONResponse(content = {
		"code": 0,
		"status": "success",
		"data": {
			"zonelist": {zone.id: zone.name for zone in data.zonelist},
		},
	})

@app.get("/query_levellist")
async def query_levellist(req: Request):
	return JSONResponse(content = {
		"code": 0,
		"status": "success",
		"data": {
			"levellist": {level.id: level.name for level in data.levellist},
		},
	})

@app.get("/query_sectorlist")
async def query_sectorlist(req: Request):
	return JSONResponse(content = {
		"code": 0,
		"status": "success",
		"data": {
			"sectorlist": {sector.id: sector.name for sector in data.sectorlist},
		},
	})

@app.get("/query_fieldlist")
async def query_fieldlist(req: Request):
	fieldlist = []
	for field in data.fieldlist:
		fieldlist.append({
			"id": field.id,
			"name": field.name,
			"mapping": field.mapping,
			"type": field.type,
			"star": field.star,
			"content": field.content,
		})
	return JSONResponse(content = {
		"code": 0,
		"status": "success",
		"data": {
			"fieldlist": fieldlist,
		},
	})

@app.post("/query_enterprise")
async def query_enterprise(req: Request):
	json = await req.json()
	zone_ids = normalize_filter_ids(json.get("zone"))
	level_ids = normalize_filter_ids(json.get("level"))
	sector_ids = normalize_filter_ids(json.get("sector"))
	enttype = json.get("enttype")
	field_id = json.get("field")
	financial = json.get("financial")
	growth = json.get("growth")
	enterprise_name = json.get("name", "").strip()
	page = json.get("page", 1)

	for zone_id in zone_ids:
		if Linq(data.zonelist).find(lambda z: z.id == zone_id) is None:
			return JSONResponse(content = {
				"code": 1,
				"status": "zone_not_found",
			})

	for level_id in level_ids:
		if Linq(data.levellist).find(lambda l: l.id == level_id) is None:
			return JSONResponse(content = {
				"code": 1,
				"status": "level_not_found",
			})

	for sector_id in sector_ids:
		if Linq(data.sectorlist).find(lambda s: s.id == sector_id) is None:
			return JSONResponse(content = {
				"code": 1,
				"status": "sector_not_found",
			})

	enterpriselist = []
	count = 0
	for i in range(len(data.enterpriselist)):
		enterprise = data.enterpriselist[i]
		if zone_ids and enterprise.zone not in zone_ids: continue
		if sector_ids and enterprise.sector not in sector_ids: continue
		if level_ids and enterprise.level not in level_ids: continue
		if enttype == 1 and enterprise.enttype != '国企': continue
		if enttype == 2 and enterprise.enttype != '央企': continue
		if financial == True and enterprise.financial != '是': continue
		if financial == False and enterprise.financial != '否': continue
		if growth == True and enterprise.growth != '是': continue
		if growth == False and enterprise.growth != '否': continue
		if field_id != 0 and field_id not in enterprise.field: continue
		if enterprise_name and enterprise_name not in enterprise.name and enterprise_name not in enterprise.shortname: continue
		count += 1
		if page > 0 and count <= (page - 1) * const.page_size: continue
		if page > 0 and count > page * const.page_size: break
		enterpriselist.append({
			"id": enterprise.id,
			"zone": enterprise.zone,
			"city": enterprise.city,
			"name": enterprise.name,
			"brief": enterprise.brief,
			"upper": enterprise.upper,
			"level": enterprise.level,
			"sector": enterprise.sector,
			"field": enterprise.field,
			"tag": enterprise.tag,
			"website1": enterprise.website1,
			"website2": enterprise.website2,
			"shortname": enterprise.shortname,
			"englishname": getattr(enterprise, "englishname", "") or "",
			"icon": enterprise.icon,
			"images": enterprise.images,
			"enttype": enterprise.enttype,
			"financial": enterprise.financial,
			"growth": enterprise.growth,
			"article1": function.articles_to_json(enterprise.article1),
			"article2": function.articles_to_json(enterprise.article2),
			"mapping": enterprise.mapping,
		})

	return JSONResponse(content = {
		"code": 0,
		"status": "success",
		"data": {
			"enterpriselist": enterpriselist,
			"pagesize": const.page_size,
		},
	})

@app.post("/query_enterprisedetail")
async def query_enterprisedetail(req: Request):
	json = await req.json()
	enterprise_id = json.get("id")

	for i in range(len(data.enterpriselist)):
		enterprise = data.enterpriselist[i]
		if enterprise.id != enterprise_id: continue
		return JSONResponse(content = {
			"code": 0,
			"status": "success",
			"data": {
				"enterprise": {
					"id": enterprise.id,
					"zone": enterprise.zone,
					"city": enterprise.city,
					"name": enterprise.name,
					"brief": enterprise.brief,
					"upper": enterprise.upper,
					"level": enterprise.level,
					"sector": enterprise.sector,
					"field": enterprise.field,
					"tag": enterprise.tag,
					"website1": enterprise.website1,
					"website2": enterprise.website2,
					"shortname": enterprise.shortname,
					"englishname": getattr(enterprise, "englishname", "") or "",
					"icon": enterprise.icon,
					"images": enterprise.images,
					"enttype": enterprise.enttype,
					"financial": enterprise.financial,
					"growth": enterprise.growth,
					"article1": function.articles_to_json(enterprise.article1),
					"article2": function.articles_to_json(enterprise.article2),
					"mapping": enterprise.mapping,
				}
			},
		})
	return JSONResponse(content = {
		"code": 1,
		"status": "enterprise_not_found",
	})

@app.get("/query_article1")
async def query_article1(req: Request):
	link = []
	for i in range(len(data.enterpriselist)):
		enterprise = data.enterpriselist[i]
		for article in enterprise.article1:
				link.append(article.to_dict())

	return JSONResponse(content = {
		"code": 0,
		"status": "success",
		"data": {
			"link": link,
		},
	})

@app.get("/query_article2")
async def query_article2(req: Request):
	link = []
	for i in range(len(data.enterpriselist)):
		enterprise = data.enterpriselist[i]
		for article in enterprise.article2:
				link.append(article.to_dict())

	return JSONResponse(content = {
		"code": 0,
		"status": "success",
		"data": {
			"link": link,
		},
	})

@app.post("/query_case")
async def query_case(req: Request):
	json = await req.json()
	enterprise_id = json.get("enterprise")
	level = json.get("level")
	sector = json.get("sector")
	field = json.get("field")
	stag1 = json.get("stag1")
	stag2 = json.get("stag2")
	year = json.get("year")
	page = json.get("page", 1)
	caselist = []
	enterprise = Linq(data.enterpriselist).find(lambda e: e.id == enterprise_id, None)
	if enterprise_id != 0 and enterprise is None:
		return JSONResponse(content = {
			"code": 1,
			"status": "enterprise_not_found",
		})

	count = 0
	for case in data.caselist:
		ent = Linq(data.enterpriselist).find(lambda e: e.id == case.enterprise)
		if ent is None: continue
		if level != 0 and ent.level != level: continue
		if sector != 0 and ent.sector != sector: continue
		if field != 0 and case.field != field: continue
		if enterprise_id != 0 and enterprise != None and enterprise.id != case.enterprise: continue
		if stag1 != 0 and case.stag1 != stag1: continue
		if stag2 != 0 and case.stag2 != stag2: continue
		if year == 1 and case.year != 2026: continue
		if year == 2 and case.year == 2026: continue
		count += 1
		if page > 0 and count <= (page - 1) * const.page_size: continue
		if page > 0 and count > page * const.page_size: break
		caselist.append(serialize_case(case, ent))
	return JSONResponse(content = {
		"code": 0,
		"status": "success",
		"data": {
			"caselist": caselist,
			"pagesize": const.page_size,
		},
	})

@app.post("/query_case_display")
async def query_case_display(req: Request):
	json = await req.json()
	enterprise_id = json.get("enterprise", 0) or 0
	level = json.get("level", 0) or 0
	sector = json.get("sector", 0) or 0
	field = json.get("field", 0) or 0
	stag1 = json.get("stag1", 0) or 0
	stag2 = json.get("stag2", 0) or 0
	year = json.get("year", 0) or 0
	page = json.get("page", 1) or 1
	exclude_id = json.get("exclude_id", 0) or 0
	reference_id = json.get("reference_id", 0) or 0

	result = _query_case_display(
		enterprise_id, level, sector, field, stag1, stag2, year,
		page, exclude_id, reference_id,
	)
	if result is None:
		return JSONResponse(content = {
			"code": 1,
			"status": "enterprise_not_found",
		})
	return JSONResponse(content = {
		"code": 0,
		"status": "success",
		"data": result,
	})

@app.post("/query_casedetail")
async def query_casedetail(req: Request):
	json = await req.json()
	case_id = json.get("id", 0) or 0
	case = None
	ent = None
	for row in data.caselist:
		if row.id == case_id:
			case = row
			ent = Linq(data.enterpriselist).find(lambda e: e.id == row.enterprise)
			break
	if case is None or ent is None:
		return JSONResponse(content = {
			"code": 1,
			"status": "case_not_found",
		})
	case_dict = serialize_case(case, ent)
	display = _query_case_display(
		case.enterprise, 0, 0, 0, 0, 0, 0, 1, case.id, case.id,
	)
	similarlist = display["similarlist"] if display else []
	similar_total = display["similar_total"] if display else 0
	if similar_total == 0 and case.field:
		fallback = _query_case_display(
			0, 0, 0, case.field, 0, 0, 0, 1, case.id, case.id,
		)
		if fallback:
			similarlist = fallback["similarlist"]
			similar_total = fallback["similar_total"]
	return JSONResponse(content = {
		"code": 0,
		"status": "success",
		"data": {
			"case": case_dict,
			"similarlist": similarlist,
			"similar_total": similar_total,
			"pagesize": const.page_size,
		},
	})

@app.post("/insert_enterprise")
async def insert_enterprise(req: Request):
	json = await req.json()
	zone = json.get("zone")
	city = json.get("city")
	name = json.get("name")
	shortname = json.get("shortname")
	englishname = json.get("englishname") or ""
	brief = json.get("brief")
	upper = json.get("upper")
	sector = json.get("sector")
	level = json.get("level")
	field = json.get("field")
	tag = json.get("tag")
	website1 = json.get("website1")
	website2 = json.get("website2")
	icon = json.get("icon")
	images = json.get("images")
	enttype = json.get("enttype")
	financial = json.get("financial")
	growth = json.get("growth") or '否'
	article1 = json.get("article1")
	article2 = json.get("article2")

	enterprise = Linq(data.enterpriselist).find(lambda e: e.name == name)
	if enterprise is not None:
		return JSONResponse(content = {
			"code": 0,
			"status": "enterprise exists",
			"id": enterprise.id,
		})

	zone_item = Linq(data.zonelist).find(lambda z: z.name == zone, None)
	if zone_item is None:
		return JSONResponse(content = {"status": f"zone_not_found: {zone}"})

	level_item = Linq(data.levellist).find(lambda l: l.name == level, None)
	if level_item is None:
		return JSONResponse(content = {"status": f"level_not_found: {level}"})

	sector_item = Linq(data.sectorlist).find(lambda s: s.name == sector, None)
	if sector_item is None:
		return JSONResponse(content = {"status": f"sector_not_found: {sector}"})

	fieldlist = []
	for f in field.split(','):
		if f.strip() == "": continue
		field_item = Linq(data.fieldlist).find(lambda fld: field_matches_token(fld, f), None)
		if field_item is None:
			return JSONResponse(content = {"status": f"field_not_found: {f}"})
		if field_item.id not in fieldlist: fieldlist.append(field_item.id)

	conn = data.mysql_pool.apply()
	cursor = conn.cursor()

	cursor.execute(
		"INSERT INTO qzj_enterprise (zone, city, name, shortname, brief, upper, level, sector, tag, website1, website2, icon, images, enttype, financial, growth, mapping, englishname) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
		(zone_item.id, city, name, shortname, brief, upper, level_item.id, sector_item.id, tag, website1, website2, icon, images, enttype, financial, growth, field, englishname)
	)
	enterprise_id = cursor.lastrowid
	enterprise = Enterprise(enterprise_id, zone_item.id, city, name, shortname, brief, upper, sector_item.id, level_item.id, website1, website2, tag.split(','), icon, images, enttype, financial, growth, field, englishname)
	for fid in fieldlist:
		cursor.execute(
			"INSERT IGNORE INTO qzj_enterprise_field (enterprise_id, field) VALUES (%s, %s)",
			(enterprise_id, fid)
		)
		enterprise.addfield(fid)
	for article in article1.split(','):
		if article == "": continue
		info = enterprise.addarticle(1, function.create_article(article))
		cursor.execute(
			function.ARTICLE_INSERT_SQL,
			function.article_insert_params(enterprise_id, 1, info),
		)
	for article in article2.split(','):
		if article == "": continue
		info = enterprise.addarticle(2, function.create_article(article))
		cursor.execute(
			function.ARTICLE_INSERT_SQL,
			function.article_insert_params(enterprise_id, 2, info),
		)
	data.enterpriselist.append(enterprise)

	cursor.close()
	data.mysql_pool.release(conn)

	return JSONResponse(content = {
		"code": 0,
		"status": "success",
		"id": enterprise_id,
	})

@app.post("/insert_case")
async def insert_case(req: Request):
	json = await req.json()
	case_id = json.get("id")
	if case_id is None:
		return JSONResponse(content = {"code": 1, "status": "id_required"})
	case_id = int(case_id)
	name = json.get("name")
	enterprise = json.get("enterprise")
	field = json.get("field")
	tags = json.get("tags")
	student = json.get("student")
	school1 = json.get("school1")
	tag = json.get("school1_tag")
	stag1 = 0
	if tag == 'C9': stag1 = 1
	if tag == '985': stag1 = 2
	if tag == '211': stag1 = 3
	if tag == '双非': stag1 = 4
	if tag == '海外Top10': stag1 = 5
	if tag == '海外Top50': stag1 = 6
	if tag == '海外Top100': stag1 = 7
	if tag == '其他海外院校': stag1 = 8
	field1 = json.get("field1")
	school2 = json.get("school2")
	tag = json.get("school2_tag")
	stag2 = 0
	if tag == 'C9': stag2 = 1
	if tag == '985': stag2 = 2
	if tag == '211': stag2 = 3
	if tag == '双非': stag2 = 4
	if tag == '海外Top10': stag2 = 5
	if tag == '海外Top50': stag2 = 6
	if tag == '海外Top100': stag2 = 7
	if tag == '其他海外院校': stag2 = 8
	field2 = json.get("field2")
	year = json.get("year")
	detail_raw = json.get("detail")
	dep = json.get("dep")

	einfo = Linq(data.enterpriselist).find(lambda e: e.name == enterprise)
	if einfo is None:
		return JSONResponse(content = {"status": "enterprise_not_found"})

	finfo = Linq(data.fieldlist).find(lambda f: f.name == field)
	if finfo is None:
		return JSONResponse(content = {"status": "field_not_found"})

	try:
		detail = normalize_detail_for_storage(detail_raw, data.enterpriselist)
	except ValueError as err:
		return JSONResponse(content = {"code": 1, "status": str(err)})

	conn = data.mysql_pool.apply()
	cursor = conn.cursor()

	cursor.execute("SELECT id FROM qzj_case WHERE id=%s", (case_id,))
	if cursor.fetchone() is not None:
		cursor.close()
		data.mysql_pool.release(conn)
		return JSONResponse(content = {
			"code": 0,
			"status": "skipped",
		})

	try:
		cursor.execute(
			"INSERT INTO qzj_case (id, name, enterprise, field, tags, student, school1, stag1, field1, school2, stag2, field2, year, detail, dep) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
			(case_id, name, einfo.id, finfo.id, tags, student, school1, stag1, field1, school2, stag2, field2, year, detail, dep)
		)
	except Exception as e:
		print(e)
		cursor.close()
		data.mysql_pool.release(conn)
		return JSONResponse(content = {"code": 1, "status": str(e)})
	data.caselist.append(Case(case_id, name, einfo.id, finfo.id, tags, student, school1, stag1, field1, school2, stag2, field2, year, detail, dep))

	cursor.close()
	data.mysql_pool.release(conn)

	return JSONResponse(content = {
		"code": 0,
		"status": "success",
	})

@app.post("/set_zone")
async def set_zone(req: Request):
	json = await req.json()
	zone_list = json

	conn = data.mysql_pool.apply()
	cursor = conn.cursor()

	for zone in zone_list:
		if Linq(data.zonelist).find(lambda z: z.name == zone) is not None: continue
		cursor.execute("INSERT IGNORE INTO qzj_zone (zone) VALUES (%s)", (zone,))
		last_id = cursor.lastrowid
		if last_id != 0: data.zonelist.append(Zone(last_id, zone))

	cursor.close()
	data.mysql_pool.release(conn)
	return JSONResponse(content = {
		"code": 0,
		"status": "success",
	})

@app.post("/set_level")
async def set_level(req: Request):
	json = await req.json()
	level_list = json

	conn = data.mysql_pool.apply()
	cursor = conn.cursor()

	for level in level_list:
		if Linq(data.levellist).find(lambda l: l.name == level, None) is not None: continue
		cursor.execute("INSERT IGNORE INTO qzj_level (level) VALUES (%s)", (level,))
		last_id = cursor.lastrowid
		if last_id != 0: data.levellist.append(Level(last_id, level))

	cursor.close()
	data.mysql_pool.release(conn)
	return JSONResponse(content = {
		"code": 0,
		"status": "success",
	})

@app.post("/set_sector")
async def set_sector(req: Request):
	json = await req.json()
	sector_list = json

	conn = data.mysql_pool.apply()
	cursor = conn.cursor()

	for sector in sector_list:
		if Linq(data.sectorlist).find(lambda s: s.name == sector, None) is not None: continue
		cursor.execute("INSERT IGNORE INTO qzj_sector (sector) VALUES (%s)", (sector,))
		last_id = cursor.lastrowid
		if last_id != 0: data.sectorlist.append(Sector(last_id, sector))

	cursor.close()
	data.mysql_pool.release(conn)
	return JSONResponse(content = {
		"code": 0,
		"status": "success",
	})

@app.post("/set_field")
async def set_field(req: Request):
	json = await req.json()
	field_list = json

	conn = data.mysql_pool.apply()
	cursor = conn.cursor()

	for field in field_list:
		if field['name'].strip() == "": continue
		if Linq(data.fieldlist).find(lambda fld: field['name'].strip() in fld.mapping, None) is not None: continue
		cursor.execute("INSERT IGNORE INTO qzj_field (field, mapping, type, star, content) VALUES (%s,%s,%s,%s,%s)", (field['name'], ','.join(field['mapname']), field['type'], field['star'], field['content']))
		last_id = cursor.lastrowid
		if last_id != 0: data.fieldlist.append(Field(last_id, field['name'], field['mapname'], field['type'], field['star'], field['content']))

	cursor.close()
	data.mysql_pool.release(conn)
	return JSONResponse(content = {
		"code": 0,
		"status": "success",
	})

@app.get("/query_questions")
async def query_questions(req: Request):
	agent = req.query_params.get("agent", "")
	if not agent:
		return JSONResponse(content = {
			"code": 1,
			"status": "agent_required",
		})
	questions = []
	for item in data.questionlist:
		if item.agent != agent: continue
		questions.append({
			"id": item.id,
			"agent": item.agent,
			"question": item.question,
		})
	return JSONResponse(content = {
		"code": 0,
		"status": "success",
		"data": {
			"questions": questions,
		},
	})

@app.post("/set_question")
async def set_question(req: Request):
	question_list = await req.json()

	conn = data.mysql_pool.apply()
	cursor = conn.cursor()

	for item in question_list:
		agent = (item.get("agent") or "").strip()
		question = (item.get("question") or "").strip()
		if agent == "" or question == "": continue
		if Linq(data.questionlist).find(lambda q: q.agent == agent and q.question == question, None) is not None: continue
		cursor.execute(
			"INSERT INTO qzj_questions (agent, question) VALUES (%s, %s)",
			(agent, question),
		)
		last_id = cursor.lastrowid
		if last_id != 0:
			data.questionlist.append(Question(last_id, agent, question))

	cursor.close()
	data.mysql_pool.release(conn)
	return JSONResponse(content = {
		"code": 0,
		"status": "success",
	})

@app.post("/edit_question")
async def edit_question(req: Request):
	json = await req.json()
	id = json.get("id")
	agent = (json.get("agent") or "").strip()
	question = (json.get("question") or "").strip()

	question_item = Linq(data.questionlist).find(lambda q: q.id == id, None)
	if question_item is None:
		return JSONResponse(content = {"status": "not exists"})

	conn = data.mysql_pool.apply()
	cursor = conn.cursor()

	cursor.execute(
		"UPDATE qzj_questions SET agent=%s, question=%s WHERE id=%s",
		(agent, question, id),
	)
	question_item.agent = agent
	question_item.question = question

	cursor.close()
	data.mysql_pool.release(conn)
	return JSONResponse(content = {
		"code": 0,
		"status": "success",
	})

@app.post("/delete_question")
async def delete_question(req: Request):
	json = await req.json()
	id = json.get("id")

	question_item = Linq(data.questionlist).find(lambda q: q.id == id, None)
	if question_item is None:
		return JSONResponse(content = {"status": "not exists"})

	conn = data.mysql_pool.apply()
	cursor = conn.cursor()

	cursor.execute("DELETE FROM qzj_questions WHERE id=%s", (id,))
	data.questionlist.remove(question_item)

	cursor.close()
	data.mysql_pool.release(conn)
	return JSONResponse(content = {
		"code": 0,
		"status": "success",
	})

@app.post("/edit_zone")
async def edit_zone(req: Request):
	json = await req.json()
	id = json.get("id")
	zone = json.get("zone")

	zone_item = Linq(data.zonelist).find(lambda z: z.id == id, None)
	if zone_item is None: return JSONResponse(content = {"status": "not exists"})

	conn = data.mysql_pool.apply()
	cursor = conn.cursor()

	cursor.execute("UPDATE qzj_zone SET zone=%s WHERE id=%s", (zone, id))
	zone_item.name = zone

	cursor.close()
	data.mysql_pool.release(conn)
	return JSONResponse(content = {
		"code": 0,
		"status": "success",
	})

@app.post("/delete_zone")
async def delete_zone(req: Request):
	json = await req.json()
	id = json.get("id")

	zone_item = Linq(data.zonelist).find(lambda z: z.id == id, None)
	if zone_item is None: return JSONResponse(content = {"status": "not exists"})

	conn = data.mysql_pool.apply()
	cursor = conn.cursor()

	cursor.execute("DELETE FROM qzj_zone WHERE id=%s", (id,))
	data.zonelist.remove(zone_item)

	cursor.close()
	data.mysql_pool.release(conn)
	return JSONResponse(content = {
		"code": 0,
		"status": "success",
	})

@app.post("/edit_level")
async def edit_level(req: Request):
	json = await req.json()
	id = json.get("id")
	level = json.get("level")

	level_item = Linq(data.levellist).find(lambda l: l.id == id, None)
	if level_item is None: return JSONResponse(content = {"status": "not exists"})

	conn = data.mysql_pool.apply()
	cursor = conn.cursor()

	cursor.execute("UPDATE qzj_level SET level=%s WHERE id=%s", (level, id))
	level_item.name = level

	cursor.close()
	data.mysql_pool.release(conn)
	return JSONResponse(content = {
		"code": 0,
		"status": "success",
	})

@app.post("/delete_level")
async def delete_level(req: Request):
	json = await req.json()
	id = json.get("id")

	level_item = Linq(data.levellist).find(lambda l: l.id == id, None)
	if level_item is None: return JSONResponse(content = {"status": "not exists"})


	conn = data.mysql_pool.apply()
	cursor = conn.cursor()

	cursor.execute("DELETE FROM qzj_level WHERE id=%s", (id,))
	data.levellist.remove(level_item)

	cursor.close()
	data.mysql_pool.release(conn)
	return JSONResponse(content = {
		"code": 0,
		"status": "success",
	})

@app.post("/edit_sector")
async def edit_sector(req: Request):
	json = await req.json()
	id = json.get("id")
	sector = json.get("sector")

	sector_item = Linq(data.sectorlist).find(lambda s: s.id == id, None)
	if sector_item is None: return JSONResponse(content = {"status": "not exists"})

	conn = data.mysql_pool.apply()
	cursor = conn.cursor()

	cursor.execute("UPDATE qzj_sector SET sector=%s WHERE id=%s", (sector, id))
	sector_item.name = sector

	cursor.close()
	data.mysql_pool.release(conn)
	return JSONResponse(content = {
		"code": 0,
		"status": "success",
	})

@app.post("/delete_sector")
async def delete_sector(req: Request):
	json = await req.json()
	id = json.get("id")

	sector_item = Linq(data.sectorlist).find(lambda s: s.id == id, None)
	if sector_item is None: return JSONResponse(content = {"status": "not exists"})

	conn = data.mysql_pool.apply()
	cursor = conn.cursor()

	cursor.execute("DELETE FROM qzj_sector WHERE id=%s", (id,))
	data.sectorlist.remove(sector_item)

	cursor.close()
	data.mysql_pool.release(conn)
	return JSONResponse(content = {
		"code": 0,
		"status": "success",
	})

@app.post("/edit_field")
async def edit_field(req: Request):
	json = await req.json()
	id = json.get("id")
	field = json.get("field")
	mapping = json.get("mapping")
	type = json.get("type")
	star = json.get("star")
	content = json.get("content")

	field_item = Linq(data.fieldlist).find(lambda f: f.id == id, None)
	if field_item is None: return JSONResponse(content = {"status": "not exists"})

	conn = data.mysql_pool.apply()
	cursor = conn.cursor()

	cursor.execute("UPDATE qzj_field SET field=%s, mapping=%s, type=%s, star=%s, content=%s WHERE id=%s", (field, ','.join(mapping), type, star, content, id))
	field_item.name = field
	field_item.mapname = mapping
	field_item.type = type
	field_item.star = star
	field_item.content = content

	cursor.close()
	data.mysql_pool.release(conn)
	return JSONResponse(content = {
		"code": 0,
		"status": "success",
	})

@app.post("/delete_field")
async def delete_field(req: Request):
	json = await req.json()
	id = json.get("id")

	field_item = Linq(data.fieldlist).find(lambda f: f.id == id, None)
	if field_item is None: return JSONResponse(content = {"status": "not exists"})

	conn = data.mysql_pool.apply()
	cursor = conn.cursor()

	cursor.execute("DELETE FROM qzj_field WHERE id=%s", (id,))
	data.fieldlist.remove(field_item)

	cursor.close()
	data.mysql_pool.release(conn)
	return JSONResponse(content = {
		"code": 0,
		"status": "success",
	})

@app.post("/edit_enterprise")
async def edit_enterprise(req: Request):
	json = await req.json()
	id = json.get("id")
	zone = json.get("zone")
	city = json.get("city")
	name = json.get("name")
	shortname = json.get("shortname")
	englishname = json.get("englishname") or ""
	brief = json.get("brief")
	upper = json.get("upper")
	level = json.get("level")
	sector = json.get("sector")
	field = json.get("field")
	tag = json.get("tag")
	website1 = json.get("website1")
	website2 = json.get("website2")
	icon = json.get("icon")
	images = json.get("images")
	enttype = json.get("enttype")
	financial = json.get("financial")
	growth = json.get("growth") or '否'
	article1 = json.get("article1")
	article2 = json.get("article2")

	enterprise = Linq(data.enterpriselist).find(lambda e: e.id == id, None)
	if enterprise is None: return JSONResponse(content = {"status": "not exists"})

	zone_id = Linq(data.zonelist).find(lambda z: z.name == zone, None)
	if zone_id is None:
		return JSONResponse(content = {"status": f"zone_not_found: {zone}"})

	level_id = Linq(data.levellist).find(lambda l: l.name == level, None)
	if level_id is None:
		return JSONResponse(content = {"status": f"level_not_found: {level}"})

	sector_id = Linq(data.sectorlist).find(lambda s: s.name == sector, None)
	if sector_id is None:
		return JSONResponse(content = {"status": f"sector_not_found: {sector}"})

	fieldlist = []
	for f in field.split(','):
		if f.strip() == "": continue
		field_item = Linq(data.fieldlist).find(lambda fld: field_matches_token(fld, f), None)
		if field_item is None:
			return JSONResponse(content = {"status": f"field_not_found: {f}"})
		if field_item.id not in fieldlist: fieldlist.append(field_item.id)

	conn = data.mysql_pool.apply()
	cursor = conn.cursor()

	cursor.execute(
		"UPDATE qzj_enterprise SET zone=%s, city=%s, name=%s, shortname=%s, brief=%s, upper=%s, level=%s, sector=%s, tag=%s, website1=%s, website2=%s, icon=%s, images=%s, enttype=%s, financial=%s, growth=%s, mapping=%s, englishname=%s WHERE id=%s",
		(zone_id.id, city, name, shortname, brief, upper, level_id.id, sector_id.id, tag, website1, website2, icon, images, enttype, financial, growth, field, englishname, id)
	)
	enterprise.zone = zone_id.id
	enterprise.city = city
	enterprise.name = name
	enterprise.shortname = shortname
	enterprise.englishname = englishname
	enterprise.brief = brief
	enterprise.upper = upper
	enterprise.level = level_id.id
	enterprise.sector = sector_id.id
	enterprise.mapping = field
	enterprise.tag = tag
	enterprise.website1 = website1
	enterprise.website2 = website2
	enterprise.icon = icon
	enterprise.images = images
	enterprise.enttype = enttype
	enterprise.financial = financial
	enterprise.growth = growth
	cursor.execute("DELETE FROM qzj_enterprise_field WHERE enterprise_id=%s", (id,))
	for fid in fieldlist:
		cursor.execute(
			"INSERT IGNORE INTO qzj_enterprise_field(enterprise_id, field) VALUES (%s, %s)",
			(id, fid)
		)
	enterprise.field = fieldlist
	cursor.execute("DELETE FROM qzj_enterprise_article WHERE enterprise_id=%s", (id,))
	enterprise.article1 = []
	for article in article1:
		if article == "": continue
		info = enterprise.addarticle(1, function.create_article(article))
		cursor.execute(
			function.ARTICLE_INSERT_IGNORE_SQL,
			function.article_insert_params(id, 1, info),
		)
	enterprise.article2 = []
	for article in article2:
		if article == "": continue
		info = enterprise.addarticle(2, function.create_article(article))
		cursor.execute(
			function.ARTICLE_INSERT_IGNORE_SQL,
			function.article_insert_params(id, 2, info),
		)

	cursor.close()
	data.mysql_pool.release(conn)
	return JSONResponse(content = {
		"code": 0,
		"status": "success",
	})

@app.post("/delete_enterprise")
async def delete_enterprise(req: Request):
	json = await req.json()
	id = json.get("id")

	enterprise = Linq(data.enterpriselist).find(lambda e: e.id == id, None)
	if enterprise is None: return JSONResponse(content = {"status": "not exists"})

	conn = data.mysql_pool.apply()
	cursor = conn.cursor()

	cursor.execute("DELETE FROM qzj_enterprise WHERE id=%s", (id,))
	cursor.execute("DELETE FROM qzj_enterprise_field WHERE enterprise_id=%s", (id,))
	data.enterpriselist.remove(enterprise)

	cursor.close()
	data.mysql_pool.release(conn)
	return JSONResponse(content = {
		"code": 0,
		"status": "success",
	})

@app.post('/delete_case')
async def delete_case(req: Request):
	json = await req.json()
	id = json.get("id")

	conn = data.mysql_pool.apply()
	cursor = conn.cursor()

	cursor.execute("DELETE FROM qzj_case WHERE id=%s", (id,))
	data.caselist = [c for c in data.caselist if c.id != id]

	cursor.close()
	data.mysql_pool.release(conn)
	return JSONResponse(content = {
		"code": 0,
		"status": "success",
	})

@app.post("/edit_case")
async def edit_case(req: Request):
	json = await req.json()
	id = json.get("id")
	name = json.get("name")
	enterprise = json.get("enterprise")
	field = json.get("field")
	tags = json.get("tags")
	student = json.get("student")
	school1 = json.get("school1")
	tag = json.get("school1_tag")
	stag1 = 0
	if tag == 'C9': stag1 = 1
	if tag == '985': stag1 = 2
	if tag == '211': stag1 = 3
	if tag == '双非': stag1 = 4
	if tag == '海外Top10': stag1 = 5
	if tag == '海外Top50': stag1 = 6
	if tag == '海外Top100': stag1 = 7
	if tag == '其他海外院校': stag1 = 8
	field1 = json.get("field1")
	school2 = json.get("school2")
	tag = json.get("school2_tag")
	stag2 = 0
	if tag == 'C9': stag2 = 1
	if tag == '985': stag2 = 2
	if tag == '211': stag2 = 3
	if tag == '双非': stag2 = 4
	if tag == '海外Top10': stag2 = 5
	if tag == '海外Top50': stag2 = 6
	if tag == '海外Top100': stag2 = 7
	if tag == '其他海外院校': stag2 = 8
	field2 = json.get("field2")
	year = json.get("year")
	detail_raw = json.get("detail")
	dep = json.get("dep")

	case = Linq(data.caselist).find(lambda c: c.id == id, None)
	if case is None: return JSONResponse(content = {"status": "not exists"})

	try:
		detail = normalize_detail_for_storage(detail_raw, data.enterpriselist)
	except ValueError as err:
		return JSONResponse(content = {"code": 1, "status": str(err)})

	conn = data.mysql_pool.apply()
	cursor = conn.cursor()

	cursor.execute(
		"UPDATE qzj_case SET name=%s, enterprise=%s, field=%s, tags=%s, student=%s, school1=%s, school1_tag=%s, field1=%s, school2=%s, school2_tag=%s, field2=%s, year=%s, detail=%s, dep=%s WHERE id=%s",
		(name, enterprise, field, tags, student, school1, stag1, field1, school2, stag2, field2, year, detail, dep, id)
	)
	case.name = name
	case.enterprise = enterprise
	case.field = field
	case.tags = tags
	case.student = student
	case.school1 = school1
	case.stag1 = stag1
	case.field1 = field1
	case.school2 = school2
	case.stag2 = stag2
	case.field2 = field2
	case.year = year
	case.detail = detail
	case.dep = dep

	cursor.close()
	data.mysql_pool.release(conn)
	return JSONResponse(content = {
		"code": 0,
		"status": "success",
	})

_import_job_running = False

def _import_progress_module():
	config_dir = resolve_config_dir()
	if config_dir not in sys.path:
		sys.path.insert(0, config_dir)
	import import_progress
	return import_progress

async def _run_import_excel(raw: bytes, timestamp: str):
	global _import_job_running
	prog = _import_progress_module()
	try:
		prog.write_import_progress(running = True, phase = "prepare", message = "清空旧数据…")

		conn = data.mysql_pool.apply()
		cursor = conn.cursor()
		cursor.execute("SET FOREIGN_KEY_CHECKS=0")
		cursor.execute("TRUNCATE TABLE qzj_enterprise_article")
		cursor.execute("TRUNCATE TABLE qzj_enterprise_field")
		cursor.execute("TRUNCATE TABLE qzj_case")
		cursor.execute("TRUNCATE TABLE qzj_enterprise")
		cursor.execute("TRUNCATE TABLE qzj_field")
		cursor.execute("TRUNCATE TABLE qzj_zone")
		cursor.execute("TRUNCATE TABLE qzj_level")
		cursor.execute("TRUNCATE TABLE qzj_sector")
		cursor.execute("SET FOREIGN_KEY_CHECKS=1")
		cursor.close()
		data.mysql_pool.release(conn)

		data.zonelist.clear()
		data.sectorlist.clear()
		data.levellist.clear()
		data.fieldlist.clear()
		data.enterpriselist.clear()
		data.caselist.clear()

		prog.write_import_progress(phase = "save", message = "保存企业列表.xlsx…")
		os.makedirs('./upload', exist_ok = True)
		with open(f'./upload/{timestamp}.xlsx', 'wb') as f:
			f.write(raw)

		config_dir = resolve_config_dir()
		config_xlsx = os.path.join(config_dir, '企业列表.xlsx')
		shutil.copy(f'./upload/{timestamp}.xlsx', config_xlsx)

		prog.write_import_progress(phase = "parse", message = "启动 parse.py…")
		process = await asyncio.create_subprocess_exec(
			sys.executable, 'parse.py',
			cwd = config_dir,
			stdout = asyncio.subprocess.PIPE,
			stderr = asyncio.subprocess.PIPE,
		)
		stdout, stderr = await process.communicate()
		if process.returncode != 0:
			status = f"out: {stdout.decode()} error: {stderr.decode()}"
			prog.write_import_progress(
				running = False,
				phase = "error",
				status = status,
				message = "导入失败",
			)
		else:
			prog.write_import_progress(
				running = False,
				phase = "done",
				status = "success",
				message = "导入成功，服务即将重启",
			)
			def restart():
				subprocess.Popen(
					['sudo', 'systemctl', 'restart', 'qiuzhijia'],
					stdout = subprocess.DEVNULL,
					stderr = subprocess.DEVNULL,
				)
			asyncio.get_running_loop().call_later(0.5, restart)
	except Exception as e:
		print("import_excel job failed:", e, flush = True)
		prog.write_import_progress(
			running = False,
			phase = "error",
			status = str(e),
			message = "导入异常",
		)
	finally:
		_import_job_running = False

@app.post("/import_excel")
@app.post("/api/import_excel")
async def import_excel(req: Request):
	global _import_job_running
	json = await req.json()
	filedata = json.get("filedata")
	encoding = json.get("encoding")
	if _import_job_running:
		return JSONResponse(content = {
			"code": -1,
			"status": "已有导入任务进行中",
		})

	timestamp = datetime.datetime.now().strftime("%Y%m%d%H%M%S")
	try:
		if encoding == 'base64':
			raw = base64.b64decode(filedata)
		else:
			raw = filedata.encode('latin1')
	except Exception as e:
		return JSONResponse(content = {
			"code": -1,
			"status": f"文件解码失败: {e}",
		})

	_import_job_running = True
	prog = _import_progress_module()
	prog.write_import_progress(running = True, phase = "upload", message = "已接收文件，准备导入…")
	asyncio.create_task(_run_import_excel(raw, timestamp))

	return JSONResponse(content = {
		"code": 0,
		"status": "started",
	})

@app.post("/query_import_progress")
@app.post("/api/query_import_progress")
async def query_import_progress(req: Request):
	prog = _import_progress_module()
	payload = prog.read_import_progress()
	return JSONResponse(content = {
		"code": 0,
		"status": "success",
		"data": payload,
	})

@app.post("/export_excel")
async def export_excel(req: Request):
	config_dir = resolve_config_dir()
	try:
		process = await asyncio.create_subprocess_exec(
			sys.executable, 'export.py',
			cwd = config_dir,
			stdout = asyncio.subprocess.PIPE,
			stderr = asyncio.subprocess.PIPE,
		)
		stdout, stderr = await process.communicate()
		if process.returncode != 0:
			return JSONResponse(content = {
				"code": -1,
				"status": f"out: {stdout.decode()} error: {stderr.decode()}",
			})
		lines = [line.strip() for line in stdout.decode().splitlines() if line.strip()]
		if len(lines) == 0:
			return JSONResponse(content = {
				"code": -1,
				"status": "export.py 未返回文件名",
			})
		filename = os.path.basename(lines[-1])
		if not filename.endswith('.xlsx') or filename != lines[-1]:
			return JSONResponse(content = {
				"code": -1,
				"status": f"非法导出文件名: {lines[-1]}",
			})
		export_xlsx = os.path.join(config_dir, filename)
		with open(export_xlsx, 'rb') as f:
			raw = f.read()
	except Exception as e:
		return JSONResponse(content = {
			"code": -1,
			"status": str(e),
		})
	return JSONResponse(content = {
		"code": 0,
		"status": "success",
		"filename": filename,
		"encoding": "base64",
		"filedata": base64.b64encode(raw).decode('ascii'),
	})

@app.post("/import_dbti_excel")
@app.post("/api/import_dbti_excel")
async def import_dbti_excel(req: Request):
	body = await req.json()
	try:
		raw = decode_xlsx_upload(body)
	except Exception as e:
		return JSONResponse(content = {
			"code": -1,
			"status": str(e),
		})
	timestamp = datetime.datetime.now().strftime("%Y%m%d%H%M%S")
	os.makedirs("./upload", exist_ok = True)
	staging = f"./upload/{timestamp}.xlsx"
	with open(staging, "wb") as f:
		f.write(raw)
	config_dir = resolve_config_dir()
	dest = os.path.join(config_dir, function.DBTI_XLSX_FILENAME)
	try:
		shutil.copy(staging, dest)
		function.load_dbti_from_xlsx(dest)
	except Exception as e:
		return JSONResponse(content = {
			"code": -1,
			"status": str(e),
		})
	return JSONResponse(content = {
		"code": 0,
		"status": "success",
	})

@app.post("/export_dbti_excel")
@app.post("/api/export_dbti_excel")
async def export_dbti_excel(req: Request):
	path = function.dbti_config_path()
	if not os.path.isfile(path):
		return JSONResponse(content = {
			"code": -1,
			"status": f"文件不存在: {path}",
		})
	try:
		return xlsx_download_response(path, function.DBTI_XLSX_FILENAME)
	except Exception as e:
		return JSONResponse(content = {
			"code": -1,
			"status": str(e),
		})

@app.post("/query_dbti")
@app.post("/api/query_dbti")
async def query_dbti(req: Request):
	return JSONResponse(content = {
		"code": 0,
		"status": "success",
		"data": function.dbti_config_to_json(),
	})

@app.post("/get_dbti_wxacode")
@app.post("/api/get_dbti_wxacode")
async def get_dbti_wxacode(req: Request):
	try:
		body = await req.json()
	except Exception:
		body = {}
	if not isinstance(body, dict):
		body = {}
	env_version = str(body.get("envVersion") or body.get("env_version") or "release").strip()
	try:
		raw = function.fetch_dbti_wxacode(env_version = env_version)
	except Exception as e:
		return JSONResponse(content = {
			"code": -1,
			"status": str(e),
		})
	return JSONResponse(content = {
		"code": 0,
		"status": "success",
		"data": {
			"encoding": "base64",
			"image": base64.b64encode(raw).decode("ascii"),
			"page": function.DBTI_WXACODE_PAGE,
		},
	})

def _normalize_phone(s: str) -> Optional[str]:
	if not s or not isinstance(s, str):
		return None
	digits = re.sub(r'\D', '', s.strip())
	if len(digits) == 11 and re.match(r'^1[3-9]\d{9}$', digits):
		return digits
	return None

@app.post("/submit_dbti_appointment")
@app.post("/api/submit_dbti_appointment")
async def submit_dbti_appointment(req: Request):
	body = await req.json()
	phone = _normalize_phone(body.get("phone", ""))
	if not phone:
		return JSONResponse(content = {
			"code": -1,
			"status": "请输入正确的11位手机号",
		})
	dbti_type = str(body.get("dbtiType", "") or body.get("dbti_type", "") or "").strip().upper()[:8]
	if not dbti_type:
		return JSONResponse(content = {
			"code": -1,
			"status": "缺少DBTI类型",
		})
	target_raw = body.get("targetDirection", body.get("target_direction", []))
	if isinstance(target_raw, str):
		s = target_raw.strip()
		if "、" in s:
			targets = [x.strip() for x in s.split("、") if x.strip()]
		else:
			targets = [x.strip() for x in s.replace("，", ",").split(",") if x.strip()]
	elif isinstance(target_raw, list):
		targets = [str(x).strip() for x in target_raw if str(x).strip()]
	else:
		targets = []
	target_direction = "、".join(targets)
	current_stage = str(body.get("currentStage", "") or body.get("current_stage", "") or "").strip()
	contact_time = str(body.get("contactTime", "") or body.get("contact_time", "") or "").strip()
	lead_level = str(body.get("leadLevel", "") or body.get("lead_level", "") or "high").strip() or "high"
	diff_raw = body.get("difficulties", body.get("currentDifficulties", []))
	if isinstance(diff_raw, str):
		difficulties = [x.strip() for x in diff_raw.replace("，", ",").split(",") if x.strip()]
	elif isinstance(diff_raw, list):
		difficulties = [str(x).strip() for x in diff_raw if str(x).strip()]
	else:
		difficulties = []
	if len(difficulties) == 0:
		return JSONResponse(content = {
			"code": -1,
			"status": "请选择当前困难",
		})
	if len(targets) == 0:
		return JSONResponse(content = {
			"code": -1,
			"status": "请选择目标方向",
		})
	if not current_stage:
		return JSONResponse(content = {
			"code": -1,
			"status": "请选择当前阶段",
		})
	if not contact_time:
		return JSONResponse(content = {
			"code": -1,
			"status": "请选择联系时间",
		})
	jobs_raw = body.get("recommendedJobs", body.get("jobs", body.get("recommended_jobs", [])))
	if isinstance(jobs_raw, str):
		recommended_jobs = jobs_raw.strip()
	else:
		recommended_jobs = "、".join(str(x).strip() for x in (jobs_raw or []) if str(x).strip())

	conn = data.mysql_pool.apply()
	cursor = conn.cursor()
	try:
		diff_json = json.dumps(difficulties, ensure_ascii = False)
		cursor.execute(
			"""
			INSERT INTO qzj_dbti_appointment
				(phone, dbti_type, recommended_jobs, target_direction, current_stage, difficulties, contact_time, lead_level)
			VALUES (%s, %s, %s, %s, %s, CAST(%s AS JSON), %s, %s)
			ON DUPLICATE KEY UPDATE
				dbti_type = VALUES(dbti_type),
				recommended_jobs = VALUES(recommended_jobs),
				target_direction = VALUES(target_direction),
				current_stage = VALUES(current_stage),
				difficulties = VALUES(difficulties),
				contact_time = VALUES(contact_time),
				lead_level = VALUES(lead_level)
			""",
			(
				phone,
				dbti_type,
				recommended_jobs,
				target_direction,
				current_stage,
				diff_json,
				contact_time,
				lead_level,
			),
		)
		conn.conn.commit()
	except Exception as e:
		try:
			conn.conn.rollback()
		except:
			pass
		print("submit_dbti_appointment failed:", e, flush = True)
		cursor.close()
		data.mysql_pool.release(conn)
		return JSONResponse(content = {
			"code": -1,
			"status": str(e),
		})
	cursor.close()
	data.mysql_pool.release(conn)
	asyncio.create_task(asyncio.to_thread(
		mail.send_dbti_appointment_notification,
		phone = phone,
		dbti_type = dbti_type,
		recommended_jobs = recommended_jobs,
		target_direction = target_direction,
		current_stage = current_stage,
		difficulties = difficulties,
		contact_time = contact_time,
		lead_level = lead_level,
	))
	return JSONResponse(content = {
		"code": 0,
		"status": "success",
	})

@app.post("/query_dbti_appointments")
@app.post("/api/query_dbti_appointments")
async def query_dbti_appointments(req: Request):
	try:
		body = await req.json()
	except:
		body = {}
	if not isinstance(body, dict):
		body = {}
	try:
		limit = int(body.get("limit", 200))
	except (TypeError, ValueError):
		limit = 200
	try:
		offset = int(body.get("offset", 0))
	except (TypeError, ValueError):
		offset = 0
	limit = max(1, min(limit, 500))
	offset = max(0, offset)

	conn = data.mysql_pool.apply()
	cursor = conn.cursor()
	try:
		cursor.execute(
			"""
			SELECT id, phone, dbti_type, recommended_jobs, target_direction, current_stage,
			       difficulties, contact_time, lead_level, created_at, updated_at
			FROM qzj_dbti_appointment
			ORDER BY updated_at DESC, id DESC
			LIMIT %s OFFSET %s
			""",
			(limit, offset),
		)
		rows = cursor.fetchall()
		cursor.execute("SELECT COUNT(*) FROM qzj_dbti_appointment")
		total_row = cursor.fetchone()
		total = int(total_row[0]) if total_row else 0
	except Exception as e:
		print("query_dbti_appointments failed:", e, flush = True)
		cursor.close()
		data.mysql_pool.release(conn)
		return JSONResponse(content = {
			"code": -1,
			"status": str(e),
		})

	def parse_diff(cell):
		if cell is None:
			return []
		if isinstance(cell, list):
			return cell
		if isinstance(cell, (bytes, bytearray)):
			cell = cell.decode("utf-8", errors = "replace")
		if isinstance(cell, str):
			s = cell.strip()
			if not s:
				return []
			try:
				v = json.loads(s)
				return v if isinstance(v, list) else [s]
			except:
				return [s]
		return [str(cell)]

	out = []
	for row in rows:
		out.append({
			"id": row[0],
			"phone": row[1],
			"dbtiType": row[2] or "",
			"recommendedJobs": row[3] or "",
			"targetDirection": row[4] or "",
			"currentStage": row[5] or "",
			"difficulties": parse_diff(row[6]),
			"contactTime": row[7] or "",
			"leadLevel": row[8] or "",
			"createdAt": row[9].isoformat(sep = " ", timespec = "seconds") if row[9] else "",
			"updatedAt": row[10].isoformat(sep = " ", timespec = "seconds") if row[10] else "",
		})

	cursor.close()
	data.mysql_pool.release(conn)
	return JSONResponse(content = {
		"code": 0,
		"status": "success",
		"data": {
			"list": out,
			"total": total,
			"limit": limit,
			"offset": offset,
		},
	})

@app.post("/query_dbti_notify_emails")
@app.post("/api/query_dbti_notify_emails")
async def query_dbti_notify_emails(req: Request):
	try:
		emails = mail.get_dbti_notify_emails()
	except Exception as e:
		print("query_dbti_notify_emails failed:", e, flush = True)
		return JSONResponse(content = {
			"code": -1,
			"status": str(e),
		})
	return JSONResponse(content = {
		"code": 0,
		"status": "success",
		"data": {
			"emails": emails,
		},
	})

@app.post("/set_dbti_notify_emails")
@app.post("/api/set_dbti_notify_emails")
async def set_dbti_notify_emails(req: Request):
	try:
		body = await req.json()
	except:
		body = {}
	if not isinstance(body, dict):
		body = {}
	raw = body.get("emails", body.get("notifyEmails", []))
	try:
		emails = mail.set_dbti_notify_emails(raw)
	except ValueError as e:
		return JSONResponse(content = {
			"code": -1,
			"status": str(e),
		})
	except Exception as e:
		print("set_dbti_notify_emails failed:", e, flush = True)
		return JSONResponse(content = {
			"code": -1,
			"status": str(e),
		})
	return JSONResponse(content = {
		"code": 0,
		"status": "success",
		"data": {
			"emails": emails,
		},
	})

@app.post("/wxcode")
async def wxcode(req: Request):
	response  = requests.get(f"https://api.weixin.qq.com/cgi-bin/token?appid={data.appid}&secret={data.appsecret}&grant_type=client_credential")
	access_token = response.json().get("access_token")

	json = await req.json()
	code = json.get("code")
	url = f"https://api.weixin.qq.com/wxa/business/getuserphonenumber?access_token={access_token}"
	params = {
		"code": code,
	}

	response = requests.post(url, json = params)
	json = response.json()

	if "errcode" in json and json["errcode"] != 0:
		print("微信接口错误:", json)
		return JSONResponse(content = {
			"code": -1,
			"status": "微信接口错误",
		})

	openid = json.get("phone_info").get("phoneNumber")
	session_key = json.get("session_key")
	unionid = json.get("unionid")

	if data.userlist.__contains__(openid):
		user = data.userlist[openid]
		conn = data.mysql_pool.apply()
		cursor = conn.cursor()
		cursor.execute("SELECT nickname, avatar, field, enterprise FROM qzj_user WHERE openid=%s", (openid,))
		row = cursor.fetchone()
		cursor.close()
		data.mysql_pool.release(conn)
		if row:
			user.nickname = row[0] or ""
			user.avatar = row[1] or ""
			user.field = row[2].split(",") if row[2] else []
			user.enterprise = row[3].split(",") if row[3] else []
	else:
		conn = data.mysql_pool.apply()
		cursor = conn.cursor()
		cursor.execute("INSERT INTO qzj_user (openid) VALUES (%s)", (openid,))
		lastid = cursor.lastrowid
		cursor.close()
		data.mysql_pool.release(conn)

		user = User(lastid, openid)
		data.userlist[openid] = user

	return JSONResponse(content = {
		"code": 0,
		"status": "success",
		"data": {
			"id": user.id,
			"openid": openid,
			"unionid": unionid,
			"nickname": user.nickname,
			"avatar": user.avatar,
			"field": function.favorite_ids_to_json(user.field),
			"enterprise": function.favorite_ids_to_json(user.enterprise),
		},
	})

AVATAR_PUBLIC_BASE = 'https://qiuzhijia.xipuseeker.cn:22006/avatars'

@app.post("/upload_avatar")
async def upload_avatar(openid: str = Form(...), file: UploadFile = File(...)):
	if not data.userlist.__contains__(openid):
		return JSONResponse(content = {
			"code": -1,
			"status": "用户不存在",
		})
	user = data.userlist[openid]
	content = await file.read()
	if len(content) == 0:
		return JSONResponse(content = {
			"code": -1,
			"status": "文件为空",
		})
	filename = f'{user.id}.jpg'
	path = os.path.join('upload', 'avatars', filename)
	with open(path, 'wb') as f:
		f.write(content)
	avatar_url = f'{AVATAR_PUBLIC_BASE}/{filename}'
	user.avatar = avatar_url
	conn = data.mysql_pool.apply()
	cursor = conn.cursor()
	cursor.execute("UPDATE qzj_user SET avatar=%s WHERE openid=%s", (avatar_url, openid))
	cursor.close()
	data.mysql_pool.release(conn)
	return JSONResponse(content = {
		"code": 0,
		"status": "success",
		"data": {
			"url": avatar_url,
		},
	})

@app.post("/userinfo")
async def userinfo(req: Request):
	json = await req.json()
	openid = json.get("openid")
	nickname = json.get("nickname") or ""
	avatar = json.get("avatar") or ""
	field = json.get("field") or []
	enterprise = json.get("enterprise") or []
	fstr = ''
	for f in field:
		fstr += f"{f},"
	fstr = fstr.rstrip(',')
	estr = ''
	for e in enterprise:
		estr += f"{e},"
	estr = estr.rstrip(',')

	if not data.userlist.__contains__(openid):
		return JSONResponse(content = {
			"code": -1,
			"status": "用户不存在",
		})

	user = data.userlist[openid]
	user.nickname = nickname
	user.avatar = avatar
	user.field = field
	user.enterprise = enterprise

	conn = data.mysql_pool.apply()
	cursor = conn.cursor()
	cursor.execute("UPDATE qzj_user SET nickname=%s, avatar=%s, field=%s, enterprise=%s WHERE openid=%s", (nickname, avatar, fstr, estr, openid))
	cursor.close()
	data.mysql_pool.release(conn)

	return JSONResponse(content = {
		"code": 0,
		"status": "success",
	})

@app.post("/favorite")
async def favorite(req: Request):
	json = await req.json()
	enterprises = json.get("enterprise")
	fields = json.get("field")

	fieldlist = []
	for id in fields:
		for field in data.fieldlist:
			if field.id == id:
				fieldlist.append({
					"id": field.id,
					"name": field.name,
					"mapping": field.mapping,
					"type": field.type,
					"star": field.star,
					"content": field.content,
				})

	enterpriselist = []
	for id in enterprises:
		for enterprise in data.enterpriselist:
			if enterprise.id == id:
				enterpriselist.append({
					"id": enterprise.id,
					"zone": enterprise.zone,
					"city": enterprise.city,
					"name": enterprise.name,
					"brief": enterprise.brief,
					"upper": enterprise.upper,
					"level": enterprise.level,
					"sector": enterprise.sector,
					"field": enterprise.field,
					"tag": enterprise.tag,
					"website1": enterprise.website1,
					"website2": enterprise.website2,
					"shortname": enterprise.shortname,
					"englishname": getattr(enterprise, "englishname", "") or "",
					"icon": enterprise.icon,
					"images": enterprise.images,
					"enttype": enterprise.enttype,
					"financial": enterprise.financial,
					"growth": enterprise.growth,
					"article1": function.articles_to_json(enterprise.article1),
					"article2": function.articles_to_json(enterprise.article2),
				})

	return JSONResponse(content = {
		"code": 0,
		"status": "success",
		"data": {
			"field": fieldlist,
			"enterprise": enterpriselist,
		},
	})

@app.post("/chatai_auth")
async def chatai_auth(req: Request):
	json = await req.json()
	miniappid = json.get("miniappid", "")
	if miniappid != data.appid:
		return JSONResponse(content = {
			"code": -1,
			"status": "miniappid 不匹配",
		})

	phone = json.get("phone", "")
	if not phone:
		return JSONResponse(content = {
			"code": -1,
			"status": "缺少 phone",
		})

	body = chatai.build_auth_body(json)
	timestamp = int(time.time())
	signature = chatai.generate_signature(body, timestamp, data.chatai_secret_key, data.chatai_auth_path)
	headers = {
		"x-provider-code": data.chatai_provider_code,
		"x-signature": signature,
		"x-timestamp": str(timestamp),
		"Content-Type": "application/json",
	}
	url = f"{data.chatai_base_url}{data.chatai_auth_path}"
	response = requests.post(url, json = body, headers = headers)
	result = response.json()['data']

	if result.get("success"):
		return JSONResponse(content = {
			"code": 0,
			"status": "success",
			"data": result.get("data", {}),
		})

	print("chatai auth failed:", result)
	return JSONResponse(content = {
		"code": -1,
		"status": result.get("message", "鉴权失败"),
	})

@app.get("/aichat_history")
async def aichat_history(req: Request):
	openid = req.query_params.get("openid", "")
	agent = req.query_params.get("agent", "resume")
	before_raw = req.query_params.get("before", "")
	limit_raw = req.query_params.get("limit", "10")
	if not openid:
		return JSONResponse(content = {
			"code": -1,
			"status": "缺少 openid",
		})
	if agent not in data.chatai_agents:
		return JSONResponse(content = {
			"code": -1,
			"status": "无效的 agent",
		})
	before = None
	if before_raw:
		try:
			before = int(before_raw)
		except ValueError:
			return JSONResponse(content = {
				"code": -1,
				"status": "无效的 before",
			})
	try:
		limit = int(limit_raw)
	except ValueError:
		limit = 10
	messages, conversation_id, has_more = chatai.load_aichat_history(openid, agent, before, limit)
	return JSONResponse(content = {
		"code": 0,
		"status": "success",
		"data": {
			"messages": messages,
			"conversationId": conversation_id,
			"hasMore": has_more,
		},
	})

@app.post("/chatai_chat")
async def chatai_chat(req: Request):
	json = await req.json()
	openid = json.get("openid", "")
	token = json.get("token", "")
	message = json.get("message", "")
	conversation_id = json.get("conversationId", "")
	agent = json.get("agent", "resume")

	if not openid:
		return JSONResponse(content = {"code": -1, "status": "缺少 openid"})
	if not token:
		return JSONResponse(content = {"code": -1, "status": "缺少 token"})
	if not message:
		return JSONResponse(content = {"code": -1, "status": "缺少 message"})
	if agent not in data.chatai_agents:
		return JSONResponse(content = {"code": -1, "status": "无效的 agent"})

	body = {
		"responseMode": "blocking",
		"messages": [{"role": "user", "content": message}],
		"includeReferences": False,
		"generateSuggestions": False,
	}
	if conversation_id:
		body["conversationId"] = conversation_id

	api_key = chatai.get_api_key(agent)
	headers = {
		"Authorization": f"Bearer {api_key}",
		"x-sso-token": token,
		"Content-Type": "application/json",
	}
	url = f"{data.chatai_base_url}{data.chatai_chat_path}"
	response = requests.post(url, json = body, headers = headers)
	result = response.json()

	if "response" not in result:
		print("chatai chat failed:", result)
		return JSONResponse(content = {
			"code": -1,
			"status": result.get("message", "对话失败"),
		})

	reply = result.get("response", "")
	new_conversation_id = result.get("conversationId", conversation_id)
	timestamp = int(time.time())

	chatai.save_aichat_messages(openid, agent, message, reply, timestamp)
	if new_conversation_id:
		chatai.save_aichat_session(openid, agent, new_conversation_id, timestamp)

	return JSONResponse(content = {
		"code": 0,
		"status": "success",
		"data": {
			"response": reply,
			"conversationId": new_conversation_id,
		},
	})
