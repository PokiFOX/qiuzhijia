import 'package:flutter/material.dart';

import 'package:frontend/tapah/request.dart' as tapah;
import 'package:frontend/widgets/admin_page_body.dart';
import 'package:frontend/widgets/admin_scaffold.dart';

class DbtiAppointmentsWidget extends StatefulWidget {
	const DbtiAppointmentsWidget({super.key});

	@override
	State<DbtiAppointmentsWidget> createState() => DbtiAppointmentsState();
}

class DbtiAppointmentsState extends State<DbtiAppointmentsWidget> {
	bool _loading = true;
	String? _error;
	List<Map<String, dynamic>> _rows = [];
	int _total = 0;

	@override
	void initState() {
		super.initState();
		_load();
	}

	Future<void> _load() async {
		setState(() {
			_loading = true;
			_error = null;
		});
		try {
			final data = await tapah.RequestQueryDbtiAppointments(limit: 200, offset: 0);
			final list = data['list'];
			if (list is! List) {
				throw Exception('响应格式错误');
			}
			if (!mounted) return;
			setState(() {
				_rows = list
						.map((e) => Map<String, dynamic>.from((e as Map).cast<String, dynamic>()))
						.toList();
				_total = (data['total'] is int) ? data['total'] as int : _rows.length;
				_loading = false;
			});
		} catch (e) {
			if (!mounted) return;
			setState(() {
				_error = e.toString();
				_loading = false;
			});
		}
	}

	Future<void> _openMailSettings() async {
		final controller = TextEditingController();
		var loading = true;
		String? loadError;

		try {
			final emails = await tapah.RequestQueryDbtiNotifyEmails();
			controller.text = emails.join('\n');
		} catch (e) {
			loadError = e.toString();
		} finally {
			loading = false;
		}

		if (!mounted) return;

		await showDialog<void>(
			context: context,
			builder: (ctx) {
				var saving = false;
				return StatefulBuilder(
					builder: (context, setLocal) {
						return AlertDialog(
							title: const Text('通知邮件设置'),
							content: SizedBox(
								width: 420,
								child: Column(
									mainAxisSize: MainAxisSize.min,
									crossAxisAlignment: CrossAxisAlignment.stretch,
									children: [
										const Text(
											'每行一个邮箱，或用逗号分隔。有新 DBTI 预约时发送到这些地址。',
											style: TextStyle(fontSize: 13, height: 1.4),
										),
										const SizedBox(height: 12),
										if (loading)
											const Padding(
												padding: EdgeInsets.symmetric(vertical: 24),
												child: Center(child: CircularProgressIndicator()),
											)
										else ...[
											if (loadError != null)
												Padding(
													padding: const EdgeInsets.only(bottom: 8),
													child: Text(
														loadError!,
														style: const TextStyle(color: Colors.red, fontSize: 12),
													),
												),
											TextField(
												controller: controller,
												maxLines: 8,
												decoration: const InputDecoration(
													border: OutlineInputBorder(),
													hintText: 'weiwei@example.com',
												),
											),
										],
									],
								),
							),
							actions: [
								TextButton(
									onPressed: saving ? null : () => Navigator.of(ctx).pop(),
									child: const Text('取消'),
								),
								TextButton(
									onPressed: (saving || loading)
											? null
											: () async {
													final raw = controller.text.trim();
													final parts = raw
															.split(RegExp(r'[,，;\s\n]+'))
															.map((e) => e.trim())
															.where((e) => e.isNotEmpty)
															.toList();
													if (parts.isEmpty) {
														ScaffoldMessenger.of(context).showSnackBar(
															const SnackBar(content: Text('请至少填写一个邮箱')),
														);
														return;
													}
													setLocal(() => saving = true);
													try {
														await tapah.RequestSetDbtiNotifyEmails(parts);
														if (ctx.mounted) Navigator.of(ctx).pop();
														if (mounted) {
															ScaffoldMessenger.of(context).showSnackBar(
																const SnackBar(content: Text('已保存')),
															);
														}
													} catch (e) {
														setLocal(() => saving = false);
														if (ctx.mounted) {
															ScaffoldMessenger.of(context).showSnackBar(
																SnackBar(content: Text(e.toString())),
															);
														}
													}
												},
									child: saving
											? const SizedBox(
													width: 18,
													height: 18,
													child: CircularProgressIndicator(strokeWidth: 2),
												)
											: const Text('保存'),
								),
							],
						);
					},
				);
			},
		);

		controller.dispose();
	}

	String _diff(dynamic d) {
		if (d is List) {
			return d.map((e) => e.toString()).join('、');
		}
		return d?.toString() ?? '';
	}

	@override
	Widget build(BuildContext context) {
		return AdminScaffold(
			title: 'DBTI 预约列表',
			actions: [
				IconButton(
					icon: const Icon(Icons.settings_outlined),
					tooltip: '通知邮件',
					onPressed: _loading ? null : _openMailSettings,
				),
				IconButton(
					icon: const Icon(Icons.refresh),
					onPressed: _loading ? null : _load,
				),
			],
			body: _loading
					? const Center(child: CircularProgressIndicator())
					: _error != null
							? Center(
									child: Padding(
										padding: const EdgeInsets.all(24),
										child: SelectableText(
											_error!,
											style: const TextStyle(color: Colors.red),
										),
									),
								)
							: _rows.isEmpty
									? const Center(child: Text('暂无记录'))
									: AdminPageBody(
											padding: const EdgeInsets.fromLTRB(16, 8, 16, 16),
											child: Column(
												crossAxisAlignment: CrossAxisAlignment.stretch,
												children: [
													Card(
														child: Padding(
															padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
															child: Text(
																'共 $_total 条（本页 ${_rows.length} 条）',
																style: TextStyle(
																	color: Colors.grey.shade700,
																	fontSize: 13,
																	fontWeight: FontWeight.w500,
																),
															),
														),
													),
													const SizedBox(height: 8),
													Expanded(
														child: Card(
															clipBehavior: Clip.antiAlias,
															child: ListView.separated(
														padding: EdgeInsets.zero,
														itemCount: _rows.length,
														separatorBuilder: (_, __) => Divider(
															height: 0.5,
															thickness: 0.5,
															color: Colors.grey.shade300,
														),
														itemBuilder: (context, index) {
															final r = _rows[index];
															final phone = r['phone']?.toString() ?? '';
															final dbti = r['dbtiType']?.toString() ?? '';
															final jobs = r['recommendedJobs']?.toString() ?? '';
															final target = r['targetDirection']?.toString() ?? '';
															final stage = r['currentStage']?.toString() ?? '';
															final diff = _diff(r['difficulties']);
															final time = r['contactTime']?.toString() ?? '';
															final lead = r['leadLevel']?.toString() ?? '';
															final updated = r['updatedAt']?.toString() ?? '';
															return ExpansionTile(
																dense: true,
																minTileHeight: 36,
																visualDensity: VisualDensity.compact,
																tilePadding: const EdgeInsets.symmetric(horizontal: 12, vertical: 0),
																childrenPadding: EdgeInsets.zero,
																title: Text(
																	'$phone  ·  $dbti',
																	style: const TextStyle(
																		fontWeight: FontWeight.w600,
																		fontSize: 13,
																		height: 1.05,
																	),
																),
																subtitle: Text(
																	'更新 $updated',
																	style: TextStyle(
																		fontSize: 10,
																		height: 1.0,
																		color: Colors.grey.shade600,
																	),
																),
																children: [
																	Padding(
																		padding: const EdgeInsets.fromLTRB(12, 0, 12, 4),
																		child: Align(
																			alignment: Alignment.centerLeft,
																			child: DefaultTextStyle(
																				style: const TextStyle(fontSize: 11, height: 1.2),
																				child: Column(
																					crossAxisAlignment: CrossAxisAlignment.start,
																					children: [
																						Text('推荐岗位：$jobs'),
																						Text('目标方向：$target'),
																						Text('当前阶段：$stage'),
																						Text('当前困难：$diff'),
																						Text('联系时间：$time'),
																						Text('lead：$lead'),
																					],
																				),
																			),
																		),
																	),
																],
															);
														},
															),
														),
													),
												],
											),
										),
		);
	}
}