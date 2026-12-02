import 'package:flutter/material.dart';

import 'package:frontend/theme/app_theme.dart';

class AdminPageBody extends StatelessWidget {
	const AdminPageBody({
		super.key,
		required this.child,
		this.scrollable = false,
		this.padding,
	});

	final Widget child;
	final bool scrollable;
	final EdgeInsetsGeometry? padding;

	@override
	Widget build(BuildContext context) {
		final inset = padding ?? const EdgeInsets.fromLTRB(16, 16, 16, 24);
		final content = ConstrainedBox(
			constraints: const BoxConstraints(maxWidth: kContentMaxWidth),
			child: child,
		);
		return Align(
			alignment: Alignment.topCenter,
			child: scrollable
					? SingleChildScrollView(
							padding: inset,
							child: content,
						)
					: Padding(
							padding: inset,
							child: content,
						),
		);
	}
}