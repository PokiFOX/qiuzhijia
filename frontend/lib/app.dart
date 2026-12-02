import 'package:flutter/gestures.dart';
import 'package:flutter/material.dart';

import 'package:frontend/scenes/mainpage.dart' as scenes;
import 'package:frontend/scenes/splash.dart' as scenes;
import 'package:frontend/scenes/zone.dart' as scenes;
import 'package:frontend/scenes/level.dart' as scenes;
import 'package:frontend/scenes/sector.dart' as scenes;
import 'package:frontend/scenes/field.dart' as scenes;
import 'package:frontend/scenes/enterprise.dart' as scenes;
import 'package:frontend/scenes/import.dart' as scenes;
import 'package:frontend/scenes/import_dbti.dart' as scenes;
import 'package:frontend/scenes/dbti_appointments.dart' as scenes;
import 'package:frontend/scenes/question.dart' as scenes;
import 'package:frontend/theme/app_theme.dart';

class QZJApp extends StatelessWidget {
	const QZJApp({super.key});
	@override
	Widget build(BuildContext context) {
		return MaterialApp(
			title: '求职家后台',
			theme: appTheme(),
			scrollBehavior: const MaterialScrollBehavior().copyWith(
				scrollbars: true,
				dragDevices: {
					PointerDeviceKind.touch,
					PointerDeviceKind.mouse,
					PointerDeviceKind.trackpad,
				},
			),
			home: scenes.SplashWidget(key: GlobalKey()),
			routes: {
				'/splash': (context) => scenes.SplashWidget(key: GlobalKey()),
				'/mainpage': (context) => scenes.MainPageWidget(key: GlobalKey()),
				'/zone': (context) => scenes.ZoneWidget(key: GlobalKey()),
				'/level': (context) => scenes.LevelWidget(key: GlobalKey()),
				'/sector': (context) => scenes.SectorWidget(key: GlobalKey()),
				'/field': (context) => scenes.FieldWidget(key: GlobalKey()),
				'/enterprise': (context) => scenes.EnterpriseWidget(key: GlobalKey()),
				'/question': (context) => scenes.QuestionWidget(key: GlobalKey()),
				'/import': (context) => scenes.ImportWidget(key: GlobalKey()),
				'/import_dbti': (context) => scenes.ImportDbtiWidget(key: GlobalKey()),
				'/dbti_appointments': (context) => scenes.DbtiAppointmentsWidget(key: GlobalKey()),
			},
		);
	}
}