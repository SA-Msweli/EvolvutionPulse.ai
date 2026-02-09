# Mobile Deployment Guide

Complete guide for deploying EvoPulse.ai Flutter mobile app to iOS and Android.

## Overview

The app is deployed using Expo EAS (Expo Application Services) for building and submitting to app stores.

## Prerequisites

### Required Accounts
- Expo account (https://expo.dev)
- Apple Developer account ($99/year)
- Google Play Developer account ($25 one-time)

### Required Tools
- Flutter 3.16.0+
- Dart 3.2.0+
- EAS CLI
- Xcode (for iOS)
- Android Studio (for Android)

## Setup

### 1. Install EAS CLI

```bash
npm install -g eas-cli
```

### 2. Login to Expo

```bash
eas login
```

### 3. Configure Project

```bash
cd mobile
eas build:configure
```

### 4. Update app.json

```json
{
  "expo": {
    "name": "EvoPulse",
    "slug": "evopulse",
    "version": "1.0.0",
    "orientation": "portrait",
    "icon": "./assets/icon.png",
    "userInterfaceStyle": "light",
    "splash": {
      "image": "./assets/splash.png",
      "resizeMode": "contain",
      "backgroundColor": "#ffffff"
    },
    "assetBundlePatterns": ["**/*"],
    "ios": {
      "supportsTabletMode": true,
      "bundleIdentifier": "com.evopulse.app",
      "buildNumber": "1"
    },
    "android": {
      "adaptiveIcon": {
        "foregroundImage": "./assets/adaptive-icon.png",
        "backgroundColor": "#ffffff"
      },
      "package": "com.evopulse.app",
      "versionCode": 1
    },
    "web": {
      "favicon": "./assets/favicon.png"
    }
  }
}
```

## iOS Deployment

### 1. Create Apple Developer Account

1. Go to [Apple Developer](https://developer.apple.com/)
2. Enroll in Apple Developer Program ($99/year)
3. Create App ID
4. Create provisioning profiles

### 2. Create App in App Store Connect

1. Go to [App Store Connect](https://appstoreconnect.apple.com/)
2. Click "My Apps"
3. Click "+"
4. Select "New App"
5. Fill in app information:
   - Platform: iOS
   - Name: EvoPulse
   - Primary Language: English
   - Bundle ID: com.evopulse.app
   - SKU: evopulse-001

### 3. Build for iOS

```bash
# Build for App Store
eas build --platform ios --auto-submit

# Or build without auto-submit
eas build --platform ios
```

### 4. Submit to App Store

```bash
# Auto-submit during build
eas build --platform ios --auto-submit

# Or submit after build
eas submit --platform ios
```

### 5. Monitor Review

1. Go to App Store Connect
2. Check "App Review" section
3. Respond to any review feedback
4. App will be available after approval (usually 1-2 days)

### iOS Build Profiles

```json
{
  "build": {
    "preview": {
      "ios": {
        "buildType": "simulator"
      }
    },
    "production": {
      "ios": {
        "buildType": "archive"
      }
    }
  }
}
```

## Android Deployment

### 1. Create Google Play Account

1. Go to [Google Play Console](https://play.google.com/console)
2. Create developer account ($25 one-time)
3. Create app

### 2. Create App in Google Play Console

1. Go to Google Play Console
2. Click "Create app"
3. Fill in app information:
   - App name: EvoPulse
   - Default language: English
   - App or game: App
   - Category: Productivity

### 3. Generate Signing Key

```bash
# Generate keystore
keytool -genkey -v -keystore ~/evopulse-key.jks \
  -keyalg RSA -keysize 2048 -validity 10000 \
  -alias evopulse-key
```

### 4. Build for Android

```bash
# Build for Play Store
eas build --platform android --auto-submit

# Or build without auto-submit
eas build --platform android
```

### 5. Submit to Play Store

```bash
# Auto-submit during build
eas build --platform android --auto-submit

# Or submit after build
eas submit --platform android
```

### 6. Monitor Review

1. Go to Google Play Console
2. Check "App review" section
3. App will be available after approval (usually 2-4 hours)

### Android Build Profiles

```json
{
  "build": {
    "preview": {
      "android": {
        "buildType": "apk"
      }
    },
    "production": {
      "android": {
        "buildType": "aab"
      }
    }
  }
}
```

## Over-the-Air Updates

### Publish Update

```bash
# Publish update
eas update

# Or publish to specific branch
eas update --branch production
```

### Configure Update Strategy

```json
{
  "expo": {
    "updates": {
      "enabled": true,
      "checkAutomatically": "ON_LOAD",
      "fallbackToCacheTimeout": 0,
      "url": "https://u.expo.dev/your-project-id"
    }
  }
}
```

### Monitor Updates

1. Go to Expo Dashboard
2. Check "Updates" section
3. View update adoption and analytics
4. Rollback if needed

## Version Management

### Update Version

```bash
# Update version in app.json
{
  "expo": {
    "version": "1.1.0",
    "ios": {
      "buildNumber": "2"
    },
    "android": {
      "versionCode": 2
    }
  }
}
```

### Version Numbering
- Major: Breaking changes (1.0.0)
- Minor: New features (1.1.0)
- Patch: Bug fixes (1.1.1)

## Testing Before Deployment

### Local Testing

```bash
# Run on iOS simulator
flutter run -d ios

# Run on Android emulator
flutter run -d android

# Run on physical device
flutter run
```

### Build Testing

```bash
# Test iOS build locally
eas build --platform ios --local

# Test Android build locally
eas build --platform android --local
```

### TestFlight (iOS)

```bash
# Build for TestFlight
eas build --platform ios --profile preview

# Submit to TestFlight
eas submit --platform ios --profile preview
```

### Play Internal Testing (Android)

```bash
# Build for internal testing
eas build --platform android --profile preview

# Submit to internal testing
eas submit --platform android --profile preview
```

## Deployment Checklist

### Pre-Deployment
- [ ] All tests passing
- [ ] Code reviewed and approved
- [ ] Version updated
- [ ] Changelog updated
- [ ] Screenshots prepared
- [ ] App description updated
- [ ] Privacy policy updated
- [ ] Terms of service updated

### iOS Deployment
- [ ] App Store Connect app created
- [ ] App information filled in
- [ ] Screenshots uploaded
- [ ] Privacy policy provided
- [ ] Build submitted
- [ ] Review status monitored

### Android Deployment
- [ ] Google Play Console app created
- [ ] App information filled in
- [ ] Screenshots uploaded
- [ ] Privacy policy provided
- [ ] Build submitted
- [ ] Review status monitored

### Post-Deployment
- [ ] App available in stores
- [ ] Download and test
- [ ] Monitor crash reports
- [ ] Monitor user reviews
- [ ] Plan next update

## Troubleshooting

### Build Failures

#### iOS Build Failed
```
Error: Xcode build failed
Solution: Check Xcode logs and fix issues
eas build --platform ios --verbose
```

#### Android Build Failed
```
Error: Gradle build failed
Solution: Check Gradle logs and fix issues
eas build --platform android --verbose
```

### Submission Failures

#### App Rejected
```
Error: App rejected by review
Solution: Address review feedback and resubmit
```

#### Build Not Found
```
Error: Build not found for submission
Solution: Ensure build completed successfully
eas build --platform ios
eas submit --platform ios
```

## Monitoring

### Crash Reports

#### iOS Crashes
1. Go to App Store Connect
2. Check "Crashes" section
3. Review crash logs
4. Fix issues and deploy update

#### Android Crashes
1. Go to Google Play Console
2. Check "Crashes & ANRs" section
3. Review crash logs
4. Fix issues and deploy update

### User Reviews

#### iOS Reviews
1. Go to App Store Connect
2. Check "Reviews" section
3. Respond to reviews
4. Address feedback

#### Android Reviews
1. Go to Google Play Console
2. Check "Reviews" section
3. Respond to reviews
4. Address feedback

## Performance Optimization

### App Size

#### Reduce iOS App Size
- Remove unused assets
- Enable code stripping
- Use dynamic delivery

#### Reduce Android App Size
- Use App Bundle (AAB)
- Enable code shrinking
- Remove unused resources

### Startup Time

#### Optimize Startup
- Lazy load screens
- Defer non-critical initialization
- Use FutureBuilder for async data

## Security

### Code Signing

#### iOS Code Signing
- Use provisioning profiles
- Keep certificates secure
- Rotate certificates regularly

#### Android Code Signing
- Use keystore file
- Keep keystore secure
- Use same key for all versions

### Secrets Management

- Never commit secrets
- Use environment variables
- Use secure storage for API keys

## Resources

- [Expo Documentation](https://docs.expo.dev/)
- [EAS Build](https://docs.expo.dev/build/introduction/)
- [EAS Submit](https://docs.expo.dev/submit/introduction/)
- [App Store Connect](https://appstoreconnect.apple.com/)
- [Google Play Console](https://play.google.com/console)
- [Flutter Deployment](https://flutter.dev/docs/deployment)
