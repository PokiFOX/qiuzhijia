import 'dart:convert';
import 'dart:typed_data';
import 'package:flutter/material.dart';

import 'package:file_picker/file_picker.dart';

import 'package:frontend/tapah/request.dart' as tapah;
import 'package:frontend/widgets/admin_page_body.dart';
import 'package:frontend/widgets/admin_scaffold.dart';
import 'package:frontend/widgets/result_banner.dart';

class ImportDbtiWidget extends StatefulWidget {
	const ImportDbtiWidget({super.key});

	@override
	State<ImportDbtiWidget> createState() => ImportDbtiState();
}

class ImportDbtiState extends State<ImportDbtiWidget> {
	String resultCode = '';
	String resultStatus = '';

	void _applyResponse(dynamic response) {
		final data = response?.data;
		if (data is! Map) {
			setState(() {
				resultCode = '-1';
				resultStatus = '响应格式错误';
			});
			return;
		}
		setState(() {
			resultCode = data['code']?.toString() ?? '';
			resultStatus = data['status']?.toString() ?? '';
		});
	}

	void _applyError(Object e) {
		setState(() {
			resultCode = '-1';
			resultStatus = e.toString();
		});
	}

	@override
	Widget build(BuildContext context) {
		return AdminScaffold(
			title: 'DBTI 配置',
			body: AdminPageBody(
				scrollable: true,
				child: Column(
					crossAxisAlignment: CrossAxisAlignment.stretch,
					children: [
						AdminSurfaceCard(
							child: Column(
								crossAxisAlignment: CrossAxisAlignment.start,
								children: [
									const Text(
										'DBTI.xlsx',
										style: TextStyle(fontSize: 17, fontWeight: FontWeight.w600),
									),
									const SizedBox(height: 8),
									Text(
										'上传含「问题 / 结果 / 岗位」的 DBTI.xlsx，保存后立即生效，无需重启服务。',
										style: TextStyle(fontSize: 13, height: 1.45, color: Colors.grey.shade700),
									),
									const SizedBox(height: 20),
									Wrap(
										spacing: 12,
										runSpacing: 12,
										children: [
											FilledButton.icon(
												onPressed: () async {
													try {
														final result = await FilePicker.platform.pickFiles(
															type: FileType.custom,
															allowedExtensions: ['xlsx'],
															withData: true,
														);
														if (result == null || result.files.isEmpty) return;
														final file = result.files.single;
														final bytes = file.bytes;
														if (bytes == null || bytes.isEmpty) {
															_applyError(StateError('未能读取文件内容'));
															return;
														}
														final response = await tapah.RequestImportDbti(file.name, bytes);
														_applyResponse(response);
													} catch (e) {
														_applyError(e);
													}
												},
												icon: const Icon(Icons.upload_file_outlined, size: 20),
												label: const Text('上传 DBTI.xlsx'),
											),
											ElevatedButton.icon(
												onPressed: () async {
													try {
														final response = await tapah.RequestExportDbti();
														final data = response?.data;
														if (data is! Map || data['code'] != 0) {
															_applyResponse(response);
															return;
														}
														final encoding = data['encoding'] as String? ?? '';
														final filedata = data['filedata'] as String? ?? '';
														if (filedata.isEmpty) {
															setState(() {
																resultCode = '-1';
																resultStatus = 'filedata 为空';
															});
															return;
														}
														final filename = data['filename'] as String? ?? 'DBTI.xlsx';
														final Uint8List bytes = encoding == 'base64'
																? base64Decode(filedata)
																: Uint8List.fromList(filedata.codeUnits);
														await tapah.saveExportedExcel(filename, bytes);
														_applyResponse(response);
													} catch (e) {
														_applyError(e);
													}
												},
												icon: const Icon(Icons.download_outlined, size: 20),
												label: const Text('下载 DBTI.xlsx'),
											),
										],
									),
								],
							),
						),
						const SizedBox(height: 16),
						ResultBanner(code: resultCode, status: resultStatus),
					],
				),
			),
		);
	}
}