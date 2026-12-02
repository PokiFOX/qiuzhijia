import 'dart:async';
import 'dart:convert';
import 'dart:typed_data';

import 'package:flutter/material.dart';
import 'package:file_picker/file_picker.dart';

import 'package:frontend/tapah/request.dart' as tapah;
import 'package:frontend/widgets/admin_page_body.dart';
import 'package:frontend/widgets/admin_scaffold.dart';
import 'package:frontend/widgets/result_banner.dart';

class ImportWidget extends StatefulWidget {
	const ImportWidget({super.key});

	@override
	State<ImportWidget> createState() => ImportState();
}

class ImportState extends State<ImportWidget> {
	String resultCode = '';
	String resultStatus = '';
	bool _importing = false;
	double? _uploadProgress;
	double? _taskProgress;
	String _progressMessage = '';
	Timer? _pollTimer;

	@override
	void dispose() {
		_pollTimer?.cancel();
		super.dispose();
	}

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
			_importing = false;
			resultCode = '-1';
			resultStatus = e.toString();
		});
	}

	void _stopPolling() {
		_pollTimer?.cancel();
		_pollTimer = null;
	}

	Future<void> _pollImportProgress() async {
		try {
			final data = await tapah.RequestQueryImportProgress();
			if (!mounted) return;
			final running = data['running'] == true;
			final current = _asInt(data['current']);
			final total = _asInt(data['total']);
			final message = data['message']?.toString() ?? '';
			final status = data['status']?.toString() ?? '';
			final phase = data['phase']?.toString() ?? '';

			setState(() {
				_progressMessage = message.isNotEmpty ? message : phase;
				if (total > 0) {
					_taskProgress = (current / total).clamp(0.0, 1.0);
				}
			});

			if (!running) {
				_stopPolling();
				setState(() {
					_importing = false;
					_uploadProgress = null;
					resultCode = (phase == 'done' && status == 'success') ? '0' : '-1';
					resultStatus = status.isNotEmpty ? status : message;
				});
			}
		} catch (e) {
			if (!mounted) return;
			_stopPolling();
			_applyError(e);
		}
	}

	int _asInt(dynamic v) {
		if (v is int) return v;
		if (v is num) return v.toInt();
		return int.tryParse(v?.toString() ?? '') ?? 0;
	}

	Future<void> _pickAndImport() async {
		if (_importing) return;
		try {
			final result = await FilePicker.platform.pickFiles(
				type: FileType.any,
				withData: true,
			);
			if (result == null || result.files.isEmpty) return;
			final file = result.files.single;
			final bytes = file.bytes;
			if (bytes == null || bytes.isEmpty) {
				_applyError(StateError('未能读取文件内容'));
				return;
			}

			setState(() {
				_importing = true;
				_uploadProgress = 0;
				_taskProgress = null;
				_progressMessage = '正在上传文件…';
				resultCode = '';
				resultStatus = '';
			});

			final response = await tapah.RequestImport(
				file.name,
				bytes,
				onSendProgress: (sent, total) {
					if (!mounted || total <= 0) return;
					setState(() {
						_uploadProgress = (sent / total).clamp(0.0, 1.0);
						_progressMessage = '上传 ${(100 * _uploadProgress!).toStringAsFixed(0)}%';
					});
				},
			);

			final data = response?.data;
			if (data is! Map || data['code'] != 0) {
				_applyError(Exception(data?['status']?.toString() ?? '启动导入失败'));
				return;
			}

			if (!mounted) return;
			setState(() {
				_uploadProgress = 1;
				_taskProgress = 0;
				_progressMessage = '上传完成，正在导入…';
				resultCode = '0';
				resultStatus = 'started';
			});

			_stopPolling();
			_pollTimer = Timer.periodic(const Duration(seconds: 1), (_) => _pollImportProgress());
			await _pollImportProgress();
		} catch (e) {
			_stopPolling();
			_applyError(e);
		}
	}

	@override
	Widget build(BuildContext context) {
		return AdminScaffold(
			title: '导入数据',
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
										'企业列表 Excel',
										style: TextStyle(fontSize: 17, fontWeight: FontWeight.w600),
									),
									const SizedBox(height: 8),
									Text(
										'上传后将清空并重建企业/学科等主数据，导入过程可能较久，请保持页面打开。',
										style: TextStyle(fontSize: 13, height: 1.45, color: Colors.grey.shade700),
									),
									const SizedBox(height: 20),
									Wrap(
										spacing: 12,
										runSpacing: 12,
										children: [
											FilledButton.icon(
												onPressed: _importing ? null : _pickAndImport,
												icon: const Icon(Icons.upload_file_outlined, size: 20),
												label: const Text('选择文件并导入'),
											),
											ElevatedButton.icon(
												onPressed: _importing
														? null
														: () async {
												try {
													final response = await tapah.RequestExport();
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
													final filename = data['filename'] as String? ?? '企业列表.xlsx';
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
												label: const Text('导出当前表格'),
											),
										],
									),
									if (_importing) ...[
										const SizedBox(height: 24),
										Text(
											_progressMessage,
											style: TextStyle(fontSize: 13, color: Colors.grey.shade800),
										),
										const SizedBox(height: 8),
										if (_uploadProgress != null && (_taskProgress == null || _uploadProgress! < 1))
											LinearProgressIndicator(value: _uploadProgress)
										else if (_taskProgress != null)
											LinearProgressIndicator(value: _taskProgress)
										else
											const LinearProgressIndicator(),
									],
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