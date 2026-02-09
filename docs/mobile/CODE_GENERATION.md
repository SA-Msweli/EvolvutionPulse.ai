# Code Generation Guide

Setup and usage of code generation in Flutter mobile app.

## Overview

The project uses code generation for:
- **Freezed** - Immutable model classes
- **JSON Serializable** - JSON serialization/deserialization
- **Build Runner** - Orchestrates code generation

## Initial Setup

### Install Dependencies
```bash
cd mobile
flutter pub get
```

### Generate Code
```bash
flutter pub run build_runner build --delete-conflicting-outputs
```

## Watch Mode (Development)

For continuous code generation during development:

```bash
flutter pub run build_runner watch --delete-conflicting-outputs
```

This automatically regenerates code when you save files.

## Creating Models with Freezed

Freezed generates immutable model classes with copyWith, equality, and toString.

### Example Model
```dart
import 'package:freezed_annotation/freezed_annotation.dart';

part 'user.freezed.dart';
part 'user.g.dart';

@freezed
class User with _$User {
  const factory User({
    required String id,
    required String name,
    required String email,
    @Default('active') String status,
  }) = _User;

  factory User.fromJson(Map<String, dynamic> json) => _$UserFromJson(json);
}
```

### Generated Methods
```dart
// Equality
user1 == user2

// Copy with
user.copyWith(name: 'New Name')

// To JSON
user.toJson()

// From JSON
User.fromJson(json)

// toString
print(user)
```

## Creating Models with JSON Serializable

For simpler models without freezed:

```dart
import 'package:json_annotation/json_annotation.dart';

part 'goal.g.dart';

@JsonSerializable()
class Goal {
  final String id;
  final String title;
  final String description;

  Goal({
    required this.id,
    required this.title,
    required this.description,
  });

  factory Goal.fromJson(Map<String, dynamic> json) => _$GoalFromJson(json);
  Map<String, dynamic> toJson() => _$GoalToJson(this);
}
```

## Common Issues

### Generated Files Not Found
**Problem**: `part` files not found after adding new model

**Solution**:
```bash
flutter pub run build_runner build --delete-conflicting-outputs
```

### Circular Dependencies
**Problem**: Code generation fails with circular dependency error

**Solution**:
- Move shared models to separate files
- Use abstract classes or interfaces
- Avoid importing models that import each other

### Freezed Conflicts
**Problem**: Freezed and json_serializable conflicts

**Solution**:
```dart
@freezed
class User with _$User {
  const factory User({...}) = _User;

  factory User.fromJson(Map<String, dynamic> json) => _$UserFromJson(json);
}
```

## Best Practices

### 1. Use Freezed for Complex Models
```dart
@freezed
class Plan with _$Plan {
  const factory Plan({
    required String id,
    required String goalId,
    required List<Task> tasks,
    @Default('medium') String difficulty,
  }) = _Plan;

  factory Plan.fromJson(Map<String, dynamic> json) => _$PlanFromJson(json);
}
```

### 2. Use JSON Serializable for Simple Models
```dart
@JsonSerializable()
class SimpleModel {
  final String id;
  final String name;

  SimpleModel({required this.id, required this.name});

  factory SimpleModel.fromJson(Map<String, dynamic> json) =>
      _$SimpleModelFromJson(json);
  Map<String, dynamic> toJson() => _$SimpleModelToJson(this);
}
```

### 3. Handle Nested Objects
```dart
@freezed
class Goal with _$Goal {
  const factory Goal({
    required String id,
    required String title,
    required List<Plan> plans,
  }) = _Goal;

  factory Goal.fromJson(Map<String, dynamic> json) => _$GoalFromJson(json);
}
```

### 4. Custom JSON Keys
```dart
@freezed
class User with _$User {
  const factory User({
    required String id,
    @JsonKey(name: 'full_name') required String fullName,
    @JsonKey(name: 'created_at') required DateTime createdAt,
  }) = _User;

  factory User.fromJson(Map<String, dynamic> json) => _$UserFromJson(json);
}
```

## Troubleshooting

### Build Runner Hangs
```bash
# Kill any running build_runner processes
pkill -f build_runner

# Clean and rebuild
flutter clean
flutter pub get
flutter pub run build_runner clean
flutter pub run build_runner build --delete-conflicting-outputs
```

### Generated Code Out of Date
```bash
# Delete generated files
find . -name "*.g.dart" -delete
find . -name "*.freezed.dart" -delete

# Regenerate
flutter pub run build_runner build --delete-conflicting-outputs
```

### Pub Get Fails
```bash
# Clear pub cache
flutter pub cache clean

# Get dependencies again
flutter pub get
```

## Useful Commands

```bash
# Generate code once
flutter pub run build_runner build

# Generate with delete conflicting outputs
flutter pub run build_runner build --delete-conflicting-outputs

# Watch for changes
flutter pub run build_runner watch

# Clean generated files
flutter pub run build_runner clean

# Format code
dart format lib/

# Analyze code
flutter analyze
```

## Using Makefile

```bash
make generate          # Generate code once
make generate-watch    # Watch for changes
make clean            # Clean build artifacts
make format           # Format code
make analyze          # Analyze code
```

## References

- [Freezed Documentation](https://pub.dev/packages/freezed)
- [JSON Serializable Documentation](https://pub.dev/packages/json_serializable)
- [Build Runner Documentation](https://pub.dev/packages/build_runner)
