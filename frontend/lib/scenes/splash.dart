import 'package:flutter/material.dart';

import 'package:frontend/theme/app_theme.dart';

class SplashWidget extends StatefulWidget {
	const SplashWidget({super.key});

	@override
	State<SplashWidget> createState() => SplashState();
}

class SplashState extends State<SplashWidget> {
	@override
	void initState() {
		super.initState();
		WidgetsBinding.instance.addPostFrameCallback((_) async {
			if (mounted == false) return;
			await Future.delayed(const Duration(seconds: 1));
			if (!mounted) return;
			Navigator.of(context).pushReplacementNamed('/mainpage');
		});
	}

	@override
	Widget build(BuildContext context) {
		return Scaffold(
			backgroundColor: kPageBackground,
			body: Center(
				child: Column(
					mainAxisAlignment: MainAxisAlignment.center,
					children: [
						Container(
							width: 72,
							height: 72,
							decoration: BoxDecoration(
								color: kBrandPrimary.withValues(alpha: 0.12),
								borderRadius: BorderRadius.circular(20),
							),
							child: const Icon(Icons.work_outline, size: 40, color: kBrandPrimary),
						),
						const SizedBox(height: 24),
						const Text(
							'求职家后台',
							style: TextStyle(
								fontSize: 22,
								fontWeight: FontWeight.w700,
								color: Color(0xFF262626),
							),
						),
						const SizedBox(height: 8),
						Text(
							'内容管理系统',
							style: TextStyle(fontSize: 14, color: Colors.grey.shade600),
						),
						const SizedBox(height: 32),
						const SizedBox(
							width: 28,
							height: 28,
							child: CircularProgressIndicator(strokeWidth: 2.5),
						),
					],
				),
			),
		);
	}
}