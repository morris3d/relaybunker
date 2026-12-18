# Relay Bunker

A single-file HTML5 canvas game about holding the perimeter against escalating waves. This repo wraps it in a **Capacitor** iOS app and includes a GitHub Actions workflow that builds an unsigned app by default, or a signed IPA when Apple signing secrets are configured.

The game itself is unchanged aside from being moved into `www/` and a couple of mobile viewport/safe-area tweaks.

## Project layout

```
RelayBunker/
├─ index.html                  redirect/preview page (opens www/index.html)
├─ www/
│  └─ index.html               the game (Capacitor webDir)
├─ assets/
│  ├─ icon-only.png            1024x1024 app icon source
│  └─ splash.png               2732x2732 splash source
├─ tools/
│  └─ make_assets.py           regenerates the PNG assets with Python stdlib only
├─ scripts/
│  └─ build-ios.sh             macOS CI build/export script
├─ .github/
│  └─ workflows/
│     └─ build-ios.yml         GitHub Actions iOS build
├─ capacitor.config.json
└─ package.json
```

`ios/` is generated on the build machine/CI by `npx cap add ios`. It is not committed here, which keeps the repo small and avoids native project churn. If you prefer to commit it, run `npx cap add ios` locally on macOS and commit the generated folder.

## Run the game locally (Windows)

Requirements: **Node.js 24+** (Capacitor 9 CLI requires it) and npm.

```powershell
npm install
npm start
```

Open the URL printed by `serve` (usually `http://localhost:3000`). This serves `www/` directly, so you can iterate on the game without rebuilding the native project.

## Push to GitHub

If this folder is not a git repository yet:

```bash
git init
git add .
git commit -m "Initial Relay Bunker app"
git branch -M main
git remote add origin <YOUR_REPO_URL>
git push -u origin main
```

Then add the signing secrets (optional) and run the workflow below.

## Build an iOS app with GitHub Actions

iOS builds must run on macOS. The workflow uses GitHub's `macos-latest` runner, so your Windows machine only needs to push the repo. Windows is fine for editing and `npm start` web preview, but it cannot run the iOS build script or produce an IPA.

1. Push this project to a GitHub repository.
2. In GitHub, go to **Actions → Build iOS → Run workflow**.
3. Download the `RelayBunker-IPA` or `RelayBunker-unsigned` artifact from the run summary.
4. If you configured signing, upload the IPA to App Store Connect with Transporter or Xcode, then distribute via TestFlight or App Store.

The workflow:

- installs Node 24 and dependencies,
- adds the Capacitor iOS platform if needed,
- generates icons/splash from `assets/`,
- syncs `www/` into the native project,
- archives and exports an `app-store` IPA when signing secrets are present,
- otherwise builds an unsigned `.app.zip` for validation only.

### App Store signing (optional but required for device/TestFlight distribution)

1. Enroll in the Apple Developer Program (paid; required for TestFlight/App Store distribution).
2. Create the app record in App Store Connect with the bundle ID `com.relaybunker.app` (or change it first).
3. Create an **Apple Distribution** certificate and download the `.p12`.
4. Create an **App Store** provisioning profile for the bundle ID and download the `.mobileprovision`.
5. Add these repository secrets:

| Secret | Value |
| --- | --- |
| `IOS_TEAM_ID` | 10-character Apple Team ID |
| `CERT_P12_BASE64` | Base64 of the distribution `.p12` |
| `CERT_PASSWORD` | Password used for the `.p12` |
| `PROVISIONING_PROFILE_BASE64` | Base64 of the `.mobileprovision` |
| `PROVISIONING_PROFILE_NAME` | Optional; the script derives it from the profile if omitted |

Encode files on Windows with PowerShell:

```powershell
[Convert]::ToBase64String([IO.File]::ReadAllBytes("C:\path\cert.p12")) | Set-Clipboard
[Convert]::ToBase64String([IO.File]::ReadAllBytes("C:\path\profile.mobileprovision")) | Set-Clipboard
```

Paste the clipboard contents into the GitHub secret values. The IPA export uses `method = app-store`, so it is suitable for App Store Connect/TestFlight. For a development build, change `method` to `development` and use an Apple Development certificate/profile in `scripts/build-ios.sh`.

Without these secrets the workflow still succeeds and uploads an unsigned app zip, but that artifact cannot be installed on a physical device or uploaded to App Store Connect.

### Build locally on macOS

Windows cannot compile iOS apps. On a Mac with Xcode:

```bash
npm install
npx cap add ios
npm run assets
npx cap sync ios
npx cap open ios
```

Then build, sign, and archive in Xcode. `npm run assets` requires the iOS platform to already exist (`npx cap add ios` first).

## Changing app metadata

- App name and bundle ID: `capacitor.config.json` (`appName`, `appId`). The GitHub workflow reads the bundle ID from this file, so update it here rather than in the workflow.
- Version: `package.json` (`version`). Capacitor copies this into the iOS project on sync; if you edit the Xcode project version directly, re-sync or update both.
- Display name on the home screen comes from the iOS project/Capacitor app name.

## App icons and splash

The generated assets are in `assets/`. `scripts/build-ios.sh` and the GitHub workflow run `npx @capacitor/assets generate` after the iOS platform exists, so native icons/splash screens are regenerated on every build.

To change the artwork, edit the design in `tools/make_assets.py` and run:

```powershell
python tools/make_assets.py
```

Then run `npm run assets` (after `npx cap add ios`) and `npx cap sync ios`.

## Notes and limits

- This is a WebView wrapper around the existing HTML/JS game. There are no native plugins or server calls; the game runs offline once the bundled assets load.
- Progress uses browser `localStorage`, stored by the iOS app. Uninstalling the app removes it.
- Apple App Review can reject thin WebView wrappers under Guideline 4.2 (Minimum Functionality). If that happens, add native features or a stronger app experience rather than relying only on the wrapper.
- The workflow triggers on pushes to `main` (or `master`) and manual runs. Add `pull_request` if you want builds on pull requests.
- Commit `package-lock.json` after your first `npm install` for reproducible CI builds. The workflow uses `npm install` so it also works before a lockfile exists.
- First run on a new runner can take several minutes because it generates the iOS project and builds with Xcode.