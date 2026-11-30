import 'package:flutter/material.dart';

import 'package:frontend/tapah/option.dart' as tapah;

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
		_loadOption();
	}

	Future<void> _loadOption() async {
		try {
			await tapah.loadOption();
			if (!mounted) return;
			setState(() {
				_optionLoading = false;
				_optionLoadFailed = tapah.mainpagePassword == null;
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
			child: SizedBox(
				width: 320,
				child: Column(
					mainAxisAlignment: MainAxisAlignment.center,
					children: [
						const Text(
							'求职家后台',
							style: TextStyle(fontSize: 24, fontWeight: FontWeight.bold),
						),
						const SizedBox(height: 32),
						if (_optionLoadFailed)
							const Padding(
								padding: EdgeInsets.only(bottom: 16),
								child: Text(
									'配置加载失败',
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
								border: const OutlineInputBorder(),
							),
							onSubmitted: (_) => _submitPassword(),
						),
						const SizedBox(height: 16),
						SizedBox(
							width: double.infinity,
							child: FilledButton(
								onPressed: _optionLoadFailed ? null : _submitPassword,
								child: const Text('进入'),
							),
						),
					],
				),
			),
		);
	}

	static const double _menuItemGap = 12;

	Widget _menuLink(String label, String route) {
		return Row(
			mainAxisAlignment: MainAxisAlignment.start,
			children: [
				const SizedBox(width: 50),
				GestureDetector(
					onTap: () => Navigator.of(context).pushNamed(route),
					child: Text(
						label,
						style: const TextStyle(
							color: Colors.blue,
							decoration: TextDecoration.underline,
						),
					),
				),
			],
		);
	}

	Widget _buildMenu() {
		const entries = <(String, String)>[
			('地区列表', '/zone'),
			('层级列表', '/level'),
			('大类列表', '/sector'),
			('学科列表', '/field'),
			('企业列表', '/enterprise'),
			('问题列表', '/question'),
			('导入数据', '/import'),
			('DBTI 配置', '/import_mbti'),
			('DBTI 预约列表', '/dbti_appointments'),
		];
		return Column(
			crossAxisAlignment: CrossAxisAlignment.start,
			children: [
				const SizedBox(height: 24),
				for (var i = 0; i < entries.length; i++) ...[
					if (i > 0) const SizedBox(height: _menuItemGap),
					_menuLink(entries[i].$1, entries[i].$2),
				],
			],
		);
	}

	@override
	Widget build(BuildContext context) {
		return Scaffold(
			body: _authenticated ? _buildMenu() : _buildPasswordGate(),
		);
	}
}
