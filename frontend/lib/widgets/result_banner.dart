import 'package:flutter/material.dart';

enum ResultBannerKind { idle, success, error, info }

class ResultBanner extends StatelessWidget {
	const ResultBanner({
		super.key,
		this.code = '',
		this.status = '',
	});

	final String code;
	final String status;

	ResultBannerKind get _kind {
		if (status.isEmpty && code.isEmpty) return ResultBannerKind.idle;
		if (code == '0' || status == 'success' || status == 'started') {
			return ResultBannerKind.success;
		}
		if (code == '-1') return ResultBannerKind.error;
		return ResultBannerKind.info;
	}

	@override
	Widget build(BuildContext context) {
		if (_kind == ResultBannerKind.idle) return const SizedBox.shrink();

		final (Color bg, Color fg, IconData icon) = switch (_kind) {
			ResultBannerKind.success => (
					const Color(0xFFE8F5E9),
					const Color(0xFF2E7D32),
					Icons.check_circle_outline,
				),
			ResultBannerKind.error => (
					const Color(0xFFFFEBEE),
					const Color(0xFFC62828),
					Icons.error_outline,
				),
			ResultBannerKind.info => (
					const Color(0xFFE3F2FD),
					const Color(0xFF1565C0),
					Icons.info_outline,
				),
			ResultBannerKind.idle => (Colors.transparent, Colors.black, Icons.info),
		};

		return Container(
			width: double.infinity,
			padding: const EdgeInsets.all(16),
			decoration: BoxDecoration(
				color: bg,
				borderRadius: BorderRadius.circular(12),
				border: Border.all(color: fg.withValues(alpha: 0.25)),
			),
			child: Row(
				crossAxisAlignment: CrossAxisAlignment.start,
				children: [
					Icon(icon, color: fg, size: 22),
					const SizedBox(width: 12),
					Expanded(
						child: Column(
							crossAxisAlignment: CrossAxisAlignment.start,
							children: [
								if (code.isNotEmpty)
									Text(
										'code: $code',
										style: TextStyle(
											fontSize: 12,
											fontWeight: FontWeight.w600,
											color: fg,
										),
									),
								if (status.isNotEmpty) ...[
									if (code.isNotEmpty) const SizedBox(height: 4),
									SelectableText(
										status,
										style: TextStyle(fontSize: 13, height: 1.4, color: fg.withValues(alpha: 0.9)),
									),
								],
							],
						),
					),
				],
			),
		);
	}
}