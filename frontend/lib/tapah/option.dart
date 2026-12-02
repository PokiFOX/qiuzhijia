import 'dart:convert';

import 'package:flutter/services.dart';

const _optionAssetPath = 'assets/option.json';

String? mainpagePassword;

/// 本次打开后台期间已通过密码验证（返回首页不清除）
bool adminAuthenticatedSession = false;

Future<void> loadOption() async {
	final raw = await rootBundle.loadString(_optionAssetPath);
	final json = jsonDecode(raw) as Map<String, dynamic>;
	mainpagePassword = json['password'] as String?;
}
