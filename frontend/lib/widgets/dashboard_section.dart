import 'package:flutter/material.dart';

import 'package:frontend/theme/app_theme.dart';

class DashboardNavItem {
	const DashboardNavItem({
		required this.title,
		required this.route,
		required this.icon,
		this.subtitle,
	});

	final String title;
	final String route;
	final IconData icon;
	final String? subtitle;
}

class DashboardSection extends StatelessWidget {
	const DashboardSection({
		super.key,
		required this.title,
		required this.items,
	});

	final String title;
	final List<DashboardNavItem> items;

	@override
	Widget build(BuildContext context) {
		return Column(
			crossAxisAlignment: CrossAxisAlignment.stretch,
			children: [
				Padding(
					padding: const EdgeInsets.only(left: 4, bottom: 12),
					child: Text(
						title,
						style: const TextStyle(
							fontSize: 15,
							fontWeight: FontWeight.w600,
							color: Color(0xFF3D3D3D),
						),
					),
				),
				LayoutBuilder(
					builder: (context, constraints) {
						final crossCount = constraints.maxWidth >= 720 ? 2 : 1;
						return GridView.builder(
							shrinkWrap: true,
							physics: const NeverScrollableScrollPhysics(),
							gridDelegate: SliverGridDelegateWithFixedCrossAxisCount(
								crossAxisCount: crossCount,
								mainAxisExtent: 72,
								crossAxisSpacing: 12,
								mainAxisSpacing: 12,
							),
							itemCount: items.length,
							itemBuilder: (context, index) {
								final item = items[index];
								return Material(
									color: Colors.white,
									borderRadius: BorderRadius.circular(16),
									child: InkWell(
										borderRadius: BorderRadius.circular(16),
										onTap: () => Navigator.of(context).pushNamed(item.route),
										child: Container(
											decoration: BoxDecoration(
												borderRadius: BorderRadius.circular(16),
												border: Border.all(color: Colors.black.withValues(alpha: 0.06)),
											),
											padding: const EdgeInsets.symmetric(horizontal: 16),
											child: Row(
												children: [
													Container(
														width: 44,
														height: 44,
														decoration: BoxDecoration(
															color: kBrandPrimary.withValues(alpha: 0.1),
															borderRadius: BorderRadius.circular(12),
														),
														child: Icon(item.icon, color: kBrandPrimary, size: 24),
													),
													const SizedBox(width: 14),
													Expanded(
														child: Column(
															mainAxisAlignment: MainAxisAlignment.center,
															crossAxisAlignment: CrossAxisAlignment.start,
															children: [
																Text(
																	item.title,
																	style: const TextStyle(
																		fontSize: 15,
																		fontWeight: FontWeight.w600,
																		color: Color(0xFF262626),
																	),
																),
																if (item.subtitle != null)
																	Text(
																		item.subtitle!,
																		style: TextStyle(
																			fontSize: 12,
																			color: Colors.grey.shade600,
																		),
																		maxLines: 1,
																		overflow: TextOverflow.ellipsis,
																	),
															],
														),
													),
													Icon(Icons.chevron_right, color: Colors.grey.shade400),
												],
											),
										),
									),
								);
							},
						);
					},
				),
			],
		);
	}
}