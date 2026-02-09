# Offline Support Guide

Complete guide for implementing offline support in EvoPulse.ai Flutter mobile app.

## Overview

The app supports full offline functionality with automatic sync when connectivity is restored. Users can create, edit, and delete goals and tasks offline, and all changes are synced to the server when online.

## Architecture

### Offline Queue System

```
┌─────────────────────────────────────────┐
│         User Interaction                │
└────────────────┬────────────────────────┘
                 │
        ┌────────▼────────┐
        │  Check Network  │
        └────────┬────────┘
                 │
        ┌────────▼────────────────┐
        │  Online?                │
        └────────┬────────────────┘
                 │
        ┌────────┴────────┐
        │                 │
    ┌───▼───┐         ┌───▼───┐
    │ Yes   │         │  No   │
    └───┬───┘         └───┬───┘
        │                 │
    ┌───▼──────────┐  ┌───▼──────────┐
    │ Send to API  │  │ Queue Locally │
    └───┬──────────┘  └───┬──────────┘
        │                 │
    ┌───▼──────────┐  ┌───▼──────────┐
    │ Update Local │  │ Update Local │
    │ Cache        │  │ Cache        │
    └──────────────┘  └──────────────┘
```

## Implementation

### Offline Queue Model

```dart
// lib/models/offline_operation.dart
class OfflineOperation {
  final String id;
  final String operationType; // create, update, delete
  final String resourceType;  // goal, task, plan
  final String resourceId;
  final Map<String, dynamic> data;
  final DateTime createdAt;
  final int retryCount;

  OfflineOperation({
    required this.id,
    required this.operationType,
    required this.resourceType,
    required this.resourceId,
    required this.data,
    required this.createdAt,
    this.retryCount = 0,
  });

  Map<String, dynamic> toJson() => {
    'id': id,
    'operationType': operationType,
    'resourceType': resourceType,
    'resourceId': resourceId,
    'data': data,
    'createdAt': createdAt.toIso8601String(),
    'retryCount': retryCount,
  };

  factory OfflineOperation.fromJson(Map<String, dynamic> json) =>
      OfflineOperation(
        id: json['id'],
        operationType: json['operationType'],
        resourceType: json['resourceType'],
        resourceId: json['resourceId'],
        data: json['data'],
        createdAt: DateTime.parse(json['createdAt']),
        retryCount: json['retryCount'] ?? 0,
      );
}
```

### Sync Provider

```dart
// lib/providers/sync_provider.dart
class SyncProvider extends ChangeNotifier {
  final ApiClient _apiClient;
  final LocalStorage _localStorage;
  final Connectivity _connectivity;

  List<OfflineOperation> _queue = [];
  bool _isSyncing = false;
  bool _isOnline = true;
  String? _syncError;

  List<OfflineOperation> get queue => _queue;
  bool get isSyncing => _isSyncing;
  bool get isOnline => _isOnline;
  String? get syncError => _syncError;
  int get queuedOperations => _queue.length;

  SyncProvider({
    required ApiClient apiClient,
    required LocalStorage localStorage,
    required Connectivity connectivity,
  })  : _apiClient = apiClient,
        _localStorage = localStorage,
        _connectivity = connectivity;

  Future<void> initialize() async {
    // Load queued operations from storage
    _queue = await _localStorage.getOfflineQueue();

    // Monitor connectivity
    _connectivity.onConnectivityChanged.listen((result) {
      _isOnline = result != ConnectivityResult.none;
      notifyListeners();

      if (_isOnline) {
        sync();
      }
    });

    // Check initial connectivity
    final result = await _connectivity.checkConnectivity();
    _isOnline = result != ConnectivityResult.none;
    notifyListeners();
  }

  Future<void> queueOperation(
    String operationType,
    String resourceType,
    String resourceId,
    Map<String, dynamic> data,
  ) async {
    final operation = OfflineOperation(
      id: const Uuid().v4(),
      operationType: operationType,
      resourceType: resourceType,
      resourceId: resourceId,
      data: data,
      createdAt: DateTime.now(),
    );

    _queue.add(operation);
    await _localStorage.saveOfflineQueue(_queue);
    notifyListeners();

    // Try to sync if online
    if (_isOnline) {
      await sync();
    }
  }

  Future<void> sync() async {
    if (_isSyncing || _queue.isEmpty || !_isOnline) {
      return;
    }

    _isSyncing = true;
    _syncError = null;
    notifyListeners();

    try {
      for (int i = 0; i < _queue.length; i++) {
        final operation = _queue[i];

        try {
          await _processOperation(operation);
          _queue.removeAt(i);
          i--;
        } catch (e) {
          // Increment retry count
          final updated = OfflineOperation(
            id: operation.id,
            operationType: operation.operationType,
            resourceType: operation.resourceType,
            resourceId: operation.resourceId,
            data: operation.data,
            createdAt: operation.createdAt,
            retryCount: operation.retryCount + 1,
          );

          _queue[i] = updated;

          // Stop syncing if max retries exceeded
          if (updated.retryCount >= 3) {
            _syncError = 'Failed to sync: ${operation.resourceType}';
            break;
          }
        }
      }

      // Save updated queue
      await _localStorage.saveOfflineQueue(_queue);
    } finally {
      _isSyncing = false;
      notifyListeners();
    }
  }

  Future<void> _processOperation(OfflineOperation operation) async {
    switch (operation.operationType) {
      case 'create':
        await _apiClient.create(
          operation.resourceType,
          operation.data,
        );
        break;
      case 'update':
        await _apiClient.update(
          operation.resourceType,
          operation.resourceId,
          operation.data,
        );
        break;
      case 'delete':
        await _apiClient.delete(
          operation.resourceType,
          operation.resourceId,
        );
        break;
    }
  }

  Future<void> clearQueue() async {
    _queue.clear();
    await _localStorage.saveOfflineQueue(_queue);
    notifyListeners();
  }
}
```

### Local Storage with Offline Queue

```dart
// lib/services/local_storage.dart
class LocalStorage {
  static const String _offlineQueueKey = 'offline_queue';

  final Database _db;

  LocalStorage(this._db);

  Future<void> saveOfflineQueue(List<OfflineOperation> operations) async {
    final json = jsonEncode(operations.map((op) => op.toJson()).toList());
    await _db.saveString(_offlineQueueKey, json);
  }

  Future<List<OfflineOperation>> getOfflineQueue() async {
    final json = await _db.getString(_offlineQueueKey);
    if (json == null) return [];

    final list = jsonDecode(json) as List;
    return list
        .map((item) => OfflineOperation.fromJson(item))
        .toList();
  }

  Future<void> clearOfflineQueue() async {
    await _db.remove(_offlineQueueKey);
  }
}
```

## Using Offline Support

### Create Goal Offline

```dart
// lib/screens/create_goal_screen.dart
class CreateGoalScreen extends StatefulWidget {
  @override
  State<CreateGoalScreen> createState() => _CreateGoalScreenState();
}

class _CreateGoalScreenState extends State<CreateGoalScreen> {
  final _titleController = TextEditingController();
  final _descriptionController = TextEditingController();

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Create Goal')),
      body: Column(
        children: [
          TextField(
            controller: _titleController,
            decoration: const InputDecoration(labelText: 'Title'),
          ),
          TextField(
            controller: _descriptionController,
            decoration: const InputDecoration(labelText: 'Description'),
          ),
          ElevatedButton(
            onPressed: _createGoal,
            child: const Text('Create'),
          ),
        ],
      ),
    );
  }

  Future<void> _createGoal() async {
    final goal = Goal(
      id: const Uuid().v4(),
      title: _titleController.text,
      description: _descriptionController.text,
      status: 'active',
    );

    try {
      // Try to create on server
      await context.read<GoalProvider>().createGoal(goal);
      Navigator.pop(context);
    } catch (e) {
      // Queue for offline sync
      await context.read<SyncProvider>().queueOperation(
        'create',
        'goal',
        goal.id,
        goal.toJson(),
      );

      // Update local state
      context.read<GoalProvider>().addGoalLocally(goal);

      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(text: 'Goal saved offline. Will sync when online.'),
        );
        Navigator.pop(context);
      }
    }
  }

  @override
  void dispose() {
    _titleController.dispose();
    _descriptionController.dispose();
    super.dispose();
  }
}
```

## Offline Indicator

### Show Offline Status

```dart
// lib/widgets/offline_indicator.dart
class OfflineIndicator extends StatelessWidget {
  @override
  Widget build(BuildContext context) {
    return Consumer2<SyncProvider, GoalProvider>(
      builder: (context, syncProvider, goalProvider, _) {
        if (syncProvider.isOnline && syncProvider.queuedOperations == 0) {
          return const SizedBox.shrink();
        }

        return Container(
          color: Colors.orange,
          padding: const EdgeInsets.all(8),
          child: Row(
            children: [
              const Icon(Icons.cloud_off, color: Colors.white),
              const SizedBox(width: 8),
              Expanded(
                child: Text(
                  syncProvider.isOnline
                      ? 'Syncing ${syncProvider.queuedOperations} changes...'
                      : 'Offline - ${syncProvider.queuedOperations} pending',
                  style: const TextStyle(color: Colors.white),
                ),
              ),
              if (syncProvider.isSyncing)
                const SizedBox(
                  width: 20,
                  height: 20,
                  child: CircularProgressIndicator(
                    valueColor: AlwaysStoppedAnimation(Colors.white),
                  ),
                ),
            ],
          ),
        );
      },
    );
  }
}
```

### Add to App

```dart
// lib/main.dart
class MyApp extends StatelessWidget {
  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      home: Scaffold(
        body: Column(
          children: [
            OfflineIndicator(),
            Expanded(
              child: HomeScreen(),
            ),
          ],
        ),
      ),
    );
  }
}
```

## Conflict Resolution

### Handle Conflicts

```dart
// lib/services/conflict_resolver.dart
class ConflictResolver {
  /// Resolve conflict between local and server versions
  /// Strategy: Server wins (last-write-wins)
  static Future<T> resolve<T>(
    T localVersion,
    T serverVersion,
    DateTime localTimestamp,
    DateTime serverTimestamp,
  ) async {
    // Server version is newer
    if (serverTimestamp.isAfter(localTimestamp)) {
      return serverVersion;
    }
    // Local version is newer
    else {
      return localVersion;
    }
  }
}
```

## Testing Offline

### Simulate Offline Mode

```dart
// test/offline_test.dart
void main() {
  group('Offline Support', () {
    test('Queue operation when offline', () async {
      final mockConnectivity = MockConnectivity();
      when(mockConnectivity.checkConnectivity())
          .thenAnswer((_) async => ConnectivityResult.none);

      final syncProvider = SyncProvider(
        apiClient: MockApiClient(),
        localStorage: MockLocalStorage(),
        connectivity: mockConnectivity,
      );

      await syncProvider.queueOperation(
        'create',
        'goal',
        'goal-1',
        {'title': 'Test Goal'},
      );

      expect(syncProvider.queuedOperations, 1);
    });

    test('Sync when online', () async {
      final mockConnectivity = MockConnectivity();
      final mockApiClient = MockApiClient();

      when(mockConnectivity.checkConnectivity())
          .thenAnswer((_) async => ConnectivityResult.mobile);
      when(mockApiClient.create(any, any))
          .thenAnswer((_) async => {});

      final syncProvider = SyncProvider(
        apiClient: mockApiClient,
        localStorage: MockLocalStorage(),
        connectivity: mockConnectivity,
      );

      await syncProvider.queueOperation(
        'create',
        'goal',
        'goal-1',
        {'title': 'Test Goal'},
      );

      await syncProvider.sync();

      expect(syncProvider.queuedOperations, 0);
      verify(mockApiClient.create(any, any)).called(1);
    });
  });
}
```

## Best Practices

1. **Always Queue Operations**: Queue all operations that fail due to network errors
2. **Persist Queue**: Save queue to local storage to survive app restarts
3. **Retry Logic**: Implement exponential backoff for retries
4. **Conflict Resolution**: Use server-wins strategy for conflicts
5. **User Feedback**: Show clear offline indicators and sync status
6. **Batch Operations**: Batch multiple operations for efficiency
7. **Monitor Queue**: Track queue size and sync status
8. **Test Thoroughly**: Test offline scenarios extensively

## Resources

- [Connectivity Plus](https://pub.dev/packages/connectivity_plus)
- [Sqflite](https://pub.dev/packages/sqflite)
- [Offline-First Architecture](https://offlinefirst.org/)
