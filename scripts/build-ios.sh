#!/usr/bin/env bash
set -euo pipefail

BUNDLE_ID="${BUNDLE_ID:-com.relaybunker.app}"
TARGET="${TARGET:-App}"
PROJECT="${PROJECT:-ios/App/App.xcodeproj}"

if [[ -f "ios/App/App.xcworkspace" ]]; then
  XCODE_ARGS=(-workspace "ios/App/App.xcworkspace")
else
  XCODE_ARGS=(-project "$PROJECT")
fi
TEMP_DIR="${RUNNER_TEMP:-$PWD/build}"
DERIVED="$TEMP_DIR/DerivedData"
ARCHIVE="$TEMP_DIR/RelayBunker.xcarchive"
EXPORT_DIR="$TEMP_DIR/export"

mkdir -p "$TEMP_DIR" "$EXPORT_DIR"

has_signing=false
if [[ -n "${TEAM_ID:-}" && -n "${CERT_P12:-}" && -n "${PROFILE_BASE64:-}" ]]; then
  has_signing=true
fi

if [[ "$has_signing" != true ]]; then
  echo "No signing secrets found. Building an unsigned app artifact."
  echo "A signed profile is required to install on a device or upload to App Store Connect."
fi

if [[ "$has_signing" == true ]]; then
  echo "==> Building signed IPA"

  KEYCHAIN="build.keychain-db"
  KEYCHAIN_PASSWORD="relaybunker-ci"

  security create-keychain -p "$KEYCHAIN_PASSWORD" "$KEYCHAIN"
  security set-keychain-settings -lut 3600 "$KEYCHAIN"
  security unlock-keychain -p "$KEYCHAIN_PASSWORD" "$KEYCHAIN"

  printf '%s' "$CERT_P12" | openssl base64 -d -out "$TEMP_DIR/cert.p12"
  security import "$TEMP_DIR/cert.p12" -k "$KEYCHAIN" -P "$CERT_PASSWORD" -T /usr/bin/codesign
  security set-key-partition-list -S apple-tool:,apple: -s -k "$KEYCHAIN_PASSWORD" "$KEYCHAIN"

  printf '%s' "$PROFILE_BASE64" | openssl base64 -d -out "$TEMP_DIR/profile.mobileprovision"
  mkdir -p "$HOME/Library/MobileDevice/Provisioning Profiles"
  cp "$TEMP_DIR/profile.mobileprovision" "$HOME/Library/MobileDevice/Provisioning Profiles/"

  if [[ -z "${PROFILE_NAME:-}" ]]; then
    security cms -D -i "$TEMP_DIR/profile.mobileprovision" > "$TEMP_DIR/profile.plist"
    PROFILE_NAME="$(/usr/libexec/PlistBuddy -c "Print :Name" "$TEMP_DIR/profile.plist")"
  fi
  echo "Using provisioning profile: $PROFILE_NAME"

  security list-keychains -s "$KEYCHAIN" login.keychain-db

  cat > "$TEMP_DIR/ExportOptions.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>method</key>
    <string>app-store</string>
    <key>teamID</key>
    <string>${TEAM_ID}</string>
    <key>signingStyle</key>
    <string>manual</string>
    <key>provisioningProfiles</key>
    <dict>
        <key>${BUNDLE_ID}</key>
        <string>${PROFILE_NAME}</string>
    </dict>
    <key>uploadSymbols</key>
    <true/>
    <key>stripSwiftSymbols</key>
    <true/>
    <key>enableBitcode</key>
    <false/>
</dict>
</plist>
PLIST

  xcodebuild \
    "${XCODE_ARGS[@]}" \
    -target "$TARGET" \
    -configuration Release \
    -sdk iphoneos \
    -destination 'generic/platform=iOS' \
    -archivePath "$ARCHIVE" \
    -derivedDataPath "$DERIVED" \
    DEVELOPMENT_TEAM="$TEAM_ID" \
    CODE_SIGN_STYLE=Manual \
    CODE_SIGN_IDENTITY="Apple Distribution" \
    PROVISIONING_PROFILE_SPECIFIER="$PROFILE_NAME" \
    clean archive

  xcodebuild \
    -exportArchive \
    -archivePath "$ARCHIVE" \
    -exportPath "$EXPORT_DIR" \
    -exportOptionsPlist "$TEMP_DIR/ExportOptions.plist"

  ls -l "$EXPORT_DIR"
else
  echo "==> Building unsigned app (validation artifact only)"

  xcodebuild \
    "${XCODE_ARGS[@]}" \
    -target "$TARGET" \
    -configuration Release \
    -sdk iphoneos \
    -destination 'generic/platform=iOS' \
    -derivedDataPath "$DERIVED" \
    CODE_SIGNING_ALLOWED=NO \
    CODE_SIGNING_REQUIRED=NO \
    CODE_SIGN_IDENTITY="" \
    build

  APP_PATH="$(find "$DERIVED/Build/Products/Release-iphoneos" -maxdepth 1 -name '*.app' -print -quit)"
  if [[ -z "$APP_PATH" ]]; then
    echo "Error: could not find the built .app" >&2
    exit 1
  fi

  STAGE="$EXPORT_DIR/unsigned"
  rm -rf "$STAGE"
  mkdir -p "$STAGE"
  cp -R "$APP_PATH" "$STAGE/RelayBunker-unsigned.app"
  cd "$STAGE"
  zip -qr RelayBunker-unsigned.app.zip RelayBunker-unsigned.app
  ls -l "$STAGE"
fi