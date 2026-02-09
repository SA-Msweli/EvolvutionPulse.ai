# State Management Guide

Complete guide for state management in EvoPulse.ai Flutter mobile app using Provider pattern.

## Overview

The app uses Provider for reactive state management. Each feature has a dedicated provider that manages its state and notifies listeners when state changes.

## Architecture

### Provider Structure

```
lib/providers/
├── auth_provider.dart       # Authentication state
├── goal_provider.dart       # Goals state
├── plan_provider.dart       # Plans state
├── task_provider.dart       # Tasks state
├── theme_provider.dart      # Theme state
└── sync_provider.dart       # Offline sync state
```

## Core Providers

### AuthProvider

Manages user authentication state.

```dart
class AuthProvider extends ChangeNotifier {
  final ApiClient _apiClient;
  final LocalStorage _localStorage;
  
  User? _user;
  String? _accessToken;
  String? _refreshToken;
  bool _isLoading = false;
  String? _error;

  User? get user => _user;
  String? get accessToken => _accessToken;
  bool get isLoading => _isLoading;
  String? get error => _error;
  bool get isAuthenticated => _user != null;

  AuthProvider({
    required ApiClient apiClient,
    required LocalStorage localStorage,
  })  : _apiClient = apiClient,
        _localStorage = localStorage;

  Future<void> register(String email, String password, String name) async {
    _isLoading = true;
    _error = null;
    notifyListeners();

    try {
      final response = await _apiClient.register(email, password, name);
      _user = response.user;
      _accessToken = response.accessToken;
      _refreshToken = response.refreshToken;
      
      await _localStorage.saveUser(_user!);
      await _localStorage.saveTokens(_accessToken!, _refreshToken!);
    } catch (e) {
      _error = e.toString();
    } finally {
      _isLoading = false;
      notifyListeners();
    }
  }

  Future<void> login(String email, String password) async {
    _isLoading = true;
    _error = null;
    notifyListeners();

    try {
      final response = await _apiClient.login(email, password);
      _user = response.user;
      _accessToken = response.accessToken;
      _refreshToken = response.refreshToken;
      
      await _localStorage.saveUser(_user!);
      await _localStorage.saveTokens(_accessToken!, _refreshToken!);
    } catch (e) {
      _error = e.toString();
    } finally {
      _isLoading = false;
      notifyListeners();
    }
  }

  Future<void> logout() async {
    try {
      await _apiClient.logout();
    } finally {
      _user = null;
      _accessToken = null;
      _refreshToken = null;
      await _localStorage.clearUser();
      await _localStorage.clearTokens();
      notifyListeners();
    }
  }

  Future<void> refreshToken() async {
    if (_refreshToken == null) return;

    try {
      final response = await _apiClient.refreshToken(_refreshToken!);
      _accessToken = response.accessToken;
      _refreshToken = response.refreshToken;
      
      await _localStorage.saveTokens(_accessToken!, _refreshToken!);
      notifyListeners();
    } catch (e) {
      // Refresh failed, logout user
      await logout();
    }
  }
}
```

### GoalProvider

Manages goals state.

```dart
class GoalProvider extends ChangeNotifier {
  final ApiClient _apiClient;
  final LocalStorage _localStorage;
  
  List<Goal> _goals = [];
  bool _isLoading = false;
  String? _error;

  List<Goal> get goals => _goals;
  bool get isLoading => _isLoading;
  String? get error => _error;

  GoalProvider({
    required ApiClient apiClient,
    required LocalStorage localStorage,
  })  : _apiClient = apiClient,
        _localStorage = localStorage;

  Future<void> fetchGoals() async {
    _isLoading = true;
    _error = null;
    notifyListeners();

    try {
      _goals = await _apiClient.getGoals();
      await _localStorage.saveGoals(_goals);
    } catch (e) {
      _error = e.toString();
    } finally {
      _isLoading = false;
      notifyListeners();
    }
  }

  Future<void> createGoal(Goal goal) async {
    try {
      final createdGoal = await _apiClient.createGoal(goal);
      _goals.add(createdGoal);
      await _localStorage.saveGoals(_goals);
      notifyListeners();
    } catch (e) {
      _error = e.toString();
      notifyListeners();
      rethrow;
    }
  }

  Future<void> updateGoal(Goal goal) async {
    try {
      final updatedGoal = await _apiClient.updateGoal(goal);
      final index = _goals.indexWhere((g) => g.id == goal.id);
      if (index != -1) {
        _goals[index] = updatedGoal;
        await _localStorage.saveGoals(_goals);
        notifyListeners();
      }
    } catch (e) {
      _error = e.toString();
      notifyListeners();
      rethrow;
    }
  }

  Future<void> deleteGoal(String goalId) async {
    try {
      await _apiClient.deleteGoal(goalId);
      _goals.removeWhere((g) => g.id == goalId);
      await _localStorage.saveGoals(_goals);
      notifyListeners();
    } catch (e) {
      _error = e.toString();
      notifyListeners();
      rethrow;
    }
  }
}
```

### TaskProvider

Manages tasks state.

```dart
class TaskProvider extends ChangeNotifier {
  final ApiClient _apiClient;
  final LocalStorage _localStorage;
  
  List<Task> _tasks = [];
  bool _isLoading = false;
  String? _error;

  List<Task> get tasks => _tasks;
  bool get isLoading => _isLoading;
  String? get error => _error;

  TaskProvider({
    required ApiClient apiClient,
    required LocalStorage localStorage,
  })  : _apiClient = apiClient,
        _localStorage = localStorage;

  Future<void> fetchTasks({String? planId}) async {
    _isLoading = true;
    _error = null;
    notifyListeners();

    try {
      _tasks = await _apiClient.getTasks(planId: planId);
      await _localStorage.saveTasks(_tasks);
    } catch (e) {
      _error = e.toString();
    } finally {
      _isLoading = false;
      notifyListeners();
    }
  }

  Future<void> completeTask(String taskId) async {
    try {
      await _apiClient.completeTask(taskId);
      final index = _tasks.indexWhere((t) => t.id == taskId);
      if (index != -1) {
        _tasks[index] = _tasks[index].copyWith(status: 'completed');
        await _localStorage.saveTasks(_tasks);
        notifyListeners();
      }
    } catch (e) {
      _error = e.toString();
      notifyListeners();
      rethrow;
    }
  }

  Future<void> updateTask(Task task) async {
    try {
      final updatedTask = await _apiClient.updateTask(task);
      final index = _tasks.indexWhere((t) => t.id == task.id);
      if (index != -1) {
        _tasks[index] = updatedTask;
        await _localStorage.saveTasks(_tasks);
        notifyListeners();
      }
    } catch (e) {
      _error = e.toString();
      notifyListeners();
      rethrow;
    }
  }
}
```

## Using Providers

### Read State

```dart
// Read state without listening
final goals = context.read<GoalProvider>().goals;

// Read state and listen for changes
Consumer<GoalProvider>(
  builder: (context, goalProvider, _) {
    return ListView.builder(
      itemCount: goalProvider.goals.length,
      itemBuilder: (context, index) {
        return GoalCard(goal: goalProvider.goals[index]);
      },
    );
  },
)
```

### Update State

```dart
// Update state from widget
ElevatedButton(
  onPressed: () {
    context.read<GoalProvider>().createGoal(goal);
  },
  child: Text('Create Goal'),
)
```

### Listen for Changes

```dart
// Listen for changes
context.read<GoalProvider>().addListener(() {
  if (context.read<GoalProvider>().error != null) {
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(text: context.read<GoalProvider>().error),
    );
  }
});
```

## Multi-Provider Setup

```dart
// main.dart
void main() {
  runApp(
    MultiProvider(
      providers: [
        ChangeNotifierProvider(
          create: (_) => AuthProvider(
            apiClient: ApiClient(),
            localStorage: LocalStorage(),
          ),
        ),
        ChangeNotifierProvider(
          create: (_) => GoalProvider(
            apiClient: ApiClient(),
            localStorage: LocalStorage(),
          ),
        ),
        ChangeNotifierProvider(
          create: (_) => PlanProvider(
            apiClient: ApiClient(),
            localStorage: LocalStorage(),
          ),
        ),
        ChangeNotifierProvider(
          create: (_) => TaskProvider(
            apiClient: ApiClient(),
            localStorage: LocalStorage(),
          ),
        ),
        ChangeNotifierProvider(
          create: (_) => ThemeProvider(),
        ),
      ],
      child: const MyApp(),
    ),
  );
}
```

## Best Practices

### 1. Single Responsibility
Each provider manages one feature's state.

```dart
// Good: GoalProvider manages only goals
class GoalProvider extends ChangeNotifier {
  List<Goal> _goals = [];
  // ...
}

// Bad: Provider managing multiple features
class AppProvider extends ChangeNotifier {
  List<Goal> _goals = [];
  List<Task> _tasks = [];
  User? _user = null;
  // ...
}
```

### 2. Immutable State
Use copyWith for state updates.

```dart
// Good: Create new instance
_tasks[index] = _tasks[index].copyWith(status: 'completed');

// Bad: Mutate existing instance
_tasks[index].status = 'completed';
```

### 3. Error Handling
Always handle errors and notify listeners.

```dart
// Good: Handle errors
try {
  final goal = await _apiClient.createGoal(goal);
  _goals.add(goal);
} catch (e) {
  _error = e.toString();
} finally {
  notifyListeners();
}

// Bad: Ignore errors
final goal = await _apiClient.createGoal(goal);
_goals.add(goal);
```

### 4. Loading States
Always set loading state during async operations.

```dart
// Good: Set loading state
_isLoading = true;
notifyListeners();
try {
  // Async operation
} finally {
  _isLoading = false;
  notifyListeners();
}

// Bad: No loading state
final goals = await _apiClient.getGoals();
_goals = goals;
```

### 5. Dispose Resources
Clean up resources in dispose method.

```dart
@override
void dispose() {
  _subscription?.cancel();
  super.dispose();
}
```

## Testing Providers

```dart
test('GoalProvider creates goal', () async {
  final mockApiClient = MockApiClient();
  final mockLocalStorage = MockLocalStorage();
  
  when(mockApiClient.createGoal(any))
      .thenAnswer((_) async => Goal(id: '1', title: 'Test'));
  
  final provider = GoalProvider(
    apiClient: mockApiClient,
    localStorage: mockLocalStorage,
  );
  
  await provider.createGoal(Goal(title: 'Test'));
  
  expect(provider.goals.length, 1);
  expect(provider.goals[0].title, 'Test');
});
```

## Performance Optimization

### Selector for Specific State

```dart
// Only rebuild when specific state changes
Selector<GoalProvider, List<Goal>>(
  selector: (_, provider) => provider.goals,
  builder: (_, goals, __) {
    return ListView.builder(
      itemCount: goals.length,
      itemBuilder: (_, index) => GoalCard(goal: goals[index]),
    );
  },
)
```

### Consumer vs Selector

```dart
// Consumer: Rebuilds when any state changes
Consumer<GoalProvider>(
  builder: (_, provider, __) {
    return Text(provider.goals.length.toString());
  },
)

// Selector: Rebuilds only when selected state changes
Selector<GoalProvider, int>(
  selector: (_, provider) => provider.goals.length,
  builder: (_, count, __) {
    return Text(count.toString());
  },
)
```

## Resources

- [Provider Documentation](https://pub.dev/packages/provider)
- [Flutter State Management](https://flutter.dev/docs/development/data-and-backend/state-mgmt)
- [Provider Examples](https://github.com/rrousselGit/provider/tree/master/packages/provider/example)
