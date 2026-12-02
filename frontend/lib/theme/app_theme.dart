import 'package:flutter/material.dart';

const Color kBrandPrimary = Color(0xFF4F79FE);
const Color kPageBackground = Color(0xFFF5F7FA);
const double kContentMaxWidth = 1200;

ThemeData appTheme() {
	const colorScheme = ColorScheme(
		brightness: Brightness.light,
		primary: kBrandPrimary,
		onPrimary: Colors.white,
		secondary: Color(0xFF3D5ECC),
		onSecondary: Colors.white,
		error: Color(0xFFE53935),
		onError: Colors.white,
		surface: Colors.white,
		onSurface: Color(0xFF262626),
	);

	return ThemeData(
		useMaterial3: true,
		colorScheme: colorScheme,
		scaffoldBackgroundColor: kPageBackground,
		appBarTheme: const AppBarTheme(
			centerTitle: false,
			elevation: 0,
			scrolledUnderElevation: 1,
			backgroundColor: Colors.white,
			foregroundColor: Color(0xFF262626),
			titleTextStyle: TextStyle(
				fontSize: 18,
				fontWeight: FontWeight.w600,
				color: Color(0xFF262626),
			),
		),
		cardTheme: CardThemeData(
			elevation: 0,
			color: Colors.white,
			shape: RoundedRectangleBorder(
				borderRadius: BorderRadius.circular(16),
				side: BorderSide(color: Colors.black.withValues(alpha: 0.06)),
			),
			margin: EdgeInsets.zero,
		),
		inputDecorationTheme: InputDecorationTheme(
			filled: true,
			fillColor: Colors.white,
			border: OutlineInputBorder(borderRadius: BorderRadius.circular(12)),
			enabledBorder: OutlineInputBorder(
				borderRadius: BorderRadius.circular(12),
				borderSide: BorderSide(color: Colors.black.withValues(alpha: 0.12)),
			),
			focusedBorder: OutlineInputBorder(
				borderRadius: BorderRadius.circular(12),
				borderSide: const BorderSide(color: kBrandPrimary, width: 1.5),
			),
			contentPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
		),
		filledButtonTheme: FilledButtonThemeData(
			style: FilledButton.styleFrom(
				backgroundColor: kBrandPrimary,
				foregroundColor: Colors.white,
				padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 14),
				shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
				textStyle: const TextStyle(fontSize: 15, fontWeight: FontWeight.w600),
			),
		),
		elevatedButtonTheme: ElevatedButtonThemeData(
			style: ElevatedButton.styleFrom(
				elevation: 0,
				backgroundColor: Colors.white,
				foregroundColor: kBrandPrimary,
				side: BorderSide(color: kBrandPrimary.withValues(alpha: 0.35)),
				padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 12),
				shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
			),
		),
		progressIndicatorTheme: const ProgressIndicatorThemeData(
			color: kBrandPrimary,
			linearTrackColor: Color(0xFFE8EDF5),
		),
		listTileTheme: const ListTileThemeData(
			contentPadding: EdgeInsets.symmetric(horizontal: 16, vertical: 4),
		),
		dividerTheme: DividerThemeData(
			color: Colors.black.withValues(alpha: 0.08),
			space: 1,
			thickness: 1,
		),
	);
}