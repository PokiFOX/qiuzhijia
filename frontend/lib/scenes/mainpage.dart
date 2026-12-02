import 'package:flutter/material.dart';

import 'package:frontend/tapah/option.dart' as tapah;
import 'package:frontend/widgets/admin_page_body.dart';
import 'package:frontend/widgets/admin_scaffold.dart';
import 'package:frontend/widgets/dashboard_section.dart';
import 'package:frontend/theme/app_theme.dart';

class MainPageWidget extends StatefulWidget {
	const MainPageWidget({super.key});

	@override
	State<MainPageWidget> createState() => MainPageState();
}

class MainPageState extends State<MainPageWidget> {
	bool _authenticated = false;
	bool _optionLoading = true;
	bool _optionLoadFailed = false;
	final TextEditingController _passwordController = TextEditingController();
	String? _errorText;

	@override
	void initState() {
		super.initState();
		_authenticated = tapah.adminAuthenticatedSession;
		_loadOption();
	}

	Future<void> _loadOption() async {
		try {
			await tapah.loadOption();
			if (!mounted) return;
			setState(() {
				_optionLoading = false;
				_optionLoadFailed = tapah.mainpagePassword == null;
				if (tapah.adminAuthenticatedSession) {
					_authenticated = true;
				}
			});
		} catch (_) {
			if (!mounted) return;
			setState(() {
				_optionLoading = false;
				_optionLoadFailed = true;
			});
		}
	}

	@override
	void dispose() {
		_passwordController.dispose();
		super.dispose();
	}

	void _submitPassword() {
		if (tapah.mainpagePassword == null) {
			setState(() {
				_errorText = '配置加载失败';
			});
			return;
		}
		if (_passwordController.text == tapah.mainpagePassword) {
			tapah.adminAuthenticatedSession = true;
			setState(() {
				_authenticated = true;
				_errorText = null;
			});
			return;
		}
		setState(() {
			_errorText = '密码错误';
		});
	}

	Widget _buildPasswordGate() {
		if (_optionLoading) {
			return const Center(child: CircularProgressIndicator());
		}
		return Center(
			child: AdminPageBody(
				child: ConstrainedBox(
					constraints: const BoxConstraints(maxWidth: 420),
					child: Card(
						child: Padding(
							padding: const EdgeInsets.all(28),
							child: Column(
								mainAxisSize: MainAxisSize.min,
								crossAxisAlignment: CrossAxisAlignment.stretch,
								children: [
									const Icon(Icons.lock_outline, size: 40, color: kBrandPrimary),
									const SizedBox(height: 16),
									const Text(
										'求职家后台',
										textAlign: TextAlign.center,
										style: TextStyle(fontSize: 22, fontWeight: FontWeight.w700),
									),
									const SizedBox(height: 8),
									Text(
										'请输入管理密码',
										textAlign: TextAlign.center,
										style: TextStyle(fontSize: 14, color: Colors.grey.shade600),
									),
									const SizedBox(height: 24),
									if (_optionLoadFailed)
										const Padding(
											padding: EdgeInsets.only(bottom: 12),
											child: Text(
												'配置加载失败',
												textAlign: TextAlign.center,
												style: TextStyle(color: Colors.red),
											),
										),
									TextField(
										controller: _passwordController,
										obscureText: true,
										enabled: !_optionLoadFailed,
										decoration: InputDecoration(
											labelText: '密码',
											errorText: _errorText,
											prefixIcon: const Icon(Icons.key_outlined),
										),
										onSubmitted: (_) => _submitPassword(),
									),
									const SizedBox(height: 20),
									FilledButton(
										onPressed: _optionLoadFailed ? null : _submitPassword,
										child: const Text('进入'),
									),
								],
							),
						),
					),
				),
			),
		);
	}

	Widget _buildDashboard() {
		const baseItems = [
			DashboardNavItem(title: '地区列表', route: '/zone', icon: Icons.map_outlined, subtitle: '省市区配置'),
			DashboardNavItem(title: '层级列表', route: '/level', icon: Icons.layers_outlined, subtitle: '企业层级'),
			DashboardNavItem(title: '大类列表', route: '/sector', icon: Icons.category_outlined, subtitle: '行业大类'),
			DashboardNavItem(title: '学科列表', route: '/field', icon: Icons.school_outlined, subtitle: '招聘学科'),
		];
		const contentItems = [
			DashboardNavItem(title: '企业列表', route: '/enterprise', icon: Icons.business_outlined, subtitle: '企业主数据'),
			DashboardNavItem(title: '问题列表', route: '/question', icon: Icons.quiz_outlined, subtitle: '题库维护'),
		];
		const dataItems = [
			DashboardNavItem(title: '导入数据', route: '/import', icon: Icons.upload_file_outlined, subtitle: '企业列表 Excel'),
			DashboardNavItem(title: 'DBTI 配置', route: '/import_dbti', icon: Icons.psychology_outlined, subtitle: 'DBTI.xlsx'),
			DashboardNavItem(title: 'DBTI 预约列表', route: '/dbti_appointments', icon: Icons.event_note_outlined, subtitle: '预约与邮件'),
		];

		return AdminPageBody(
			scrollable: true,
			child: Column(
				crossAxisAlignment: CrossAxisAlignment.stretch,
				children: [
					Text(
						'功能导航',
						style: TextStyle(fontSize: 13, color: Colors.grey.shade600),
					),
					const SizedBox(height: 20),
					const DashboardSection(title: '基础数据', items: baseItems),
					const SizedBox(height: 28),
					const DashboardSection(title: '企业与内容', items: contentItems),
					const SizedBox(height: 28),
					const DashboardSection(title: '数据与 DBTI', items: dataItems),
				],
			),
		);
	}

	@override
	Widget build(BuildContext context) {
		if (!_authenticated) {
			return Scaffold(body: _buildPasswordGate());
		}
		return AdminScaffold(
			title: '求职家后台',
			showHome: false,
			body: _buildDashboard(),
		);
	}
}