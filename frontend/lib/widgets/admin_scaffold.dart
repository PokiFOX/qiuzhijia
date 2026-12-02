import 'package:flutter/material.dart';

class AdminScaffold extends StatelessWidget {
	const AdminScaffold({
		super.key,
		required this.title,
		required this.body,
		this.actions,
		this.showHome = true,
	});

	final String title;
	final Widget body;
	final List<Widget>? actions;
	/// 首页控制台不设返回
	final bool showHome;

	@override
	Widget build(BuildContext context) {
		return Scaffold(
			appBar: AppBar(
				title: Text(title),
				leading: showHome
						? IconButton(
								icon: const Icon(Icons.home_outlined),
								tooltip: '返回首页',
								onPressed: () {
									Navigator.of(context).pushNamedAndRemoveUntil(
										'/mainpage',
										(route) => false,
									);
								},
							)
						: null,
				automaticallyImplyLeading: showHome,
				actions: actions,
			),
			body: body,
		);
	}
}

/// 白底内容卡片，常用于工具页
class AdminSurfaceCard extends StatelessWidget {
	const AdminSurfaceCard({
		super.key,
		required this.child,
		this.padding = const EdgeInsets.all(20),
	});

	final Widget child;
	final EdgeInsetsGeometry padding;

	@override
	Widget build(BuildContext context) {
		return Card(
			child: Padding(
				padding: padding,
				child: child,
			),
		);
	}
}