# Relay Bunker V1

A single-file HTML5 canvas game about holding the perimeter against escalating waves. This repo wraps it in a **Capacitor** iOS app and includes a GitHub Actions workflow that builds an unsigned IPA using the same approach as the `scrap-yard-app` project: add the Capacitor iOS platform, build the `.app` with `xcodebuild`, and package it into an IPA.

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
├─ .github/
│  └─ workflows/
│     └─ build-ios.yml         GitHub Actions iOS IPA build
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

Then run the workflow below.

## Build an iOS IPA with GitHub Actions

iOS builds must run on macOS. The workflow uses GitHub's `macos-15` runner, so your Windows machine only needs to push the repo. Windows is fine for editing and `npm start` web preview, but it cannot compile iOS or produce an IPA.

1. Push this project to a GitHub repository.
2. In GitHub, go to **Actions → Build iOS → Run workflow**.
3. Download the `RelayBunker-Unsigned-IPA` artifact from the run.

The workflow:

- installs Node 24 and dependencies,
- adds the Capacitor iOS platform if needed and syncs `www/` into the native project,
- generates icons/splash from `assets/`,
- builds an unsigned `.app` with `xcodebuild -project ios/App/App.xcodeproj -scheme App`,
- packages `Payload/App.app` into `RelayBunker.ipa`,
- uploads the IPA as an artifact.

This produces an unsigned IPA, matching `scrap-yard-app`. Install it with a signing/sideloading service (for example Sideloadly or AltStore). An unsigned IPA cannot be installed directly by all devices and cannot be uploaded to App Store Connect or TestFlight.

### Signed builds / App Store

This workflow does not sign the app. For App Store or TestFlight distribution you need a paid Apple Developer Program, a distribution certificate and provisioning profile, and an archive/export step with signing. That is a separate setup from this unsigned build.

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

- App name and bundle ID: `capacitor.config.json` (`appName`, `appId`).
- Version: `package.json` (`version`). Capacitor copies this into the iOS project on sync; if you edit the Xcode project version directly, re-sync or update both.
- Display name on the home screen comes from the iOS project/Capacitor app name.

## App icons and splash

The generated assets are in `assets/`. The GitHub workflow runs `npx @capacitor/assets generate` after the iOS platform exists, so native icons/splash screens are regenerated on every build.

To change the artwork, edit the design in `tools/make_assets.py` and run:

```powershell
python tools/make_assets.py
```

Then run `npm run assets` (after `npx cap add ios`) and `npx cap sync ios`.

## Notes and limits

- This is a WebView wrapper around the existing HTML/JS game. There are no native plugins or server calls; the game runs offline once the bundled assets load.
- Progress uses browser `localStorage`, stored by the iOS app. Uninstalling the app removes it.
- The workflow produces an unsigned IPA. It must be installed through a signing/sideloading service and cannot be uploaded to App Store Connect/TestFlight.
- Apple App Review can reject thin WebView wrappers under Guideline 4.2 (Minimum Functionality). If that happens, add native features or a stronger app experience rather than relying only on the wrapper.
- The workflow triggers on pushes to `main` (or `master`) and manual runs. Add `pull_request` if you want builds on pull requests.
- Commit `package-lock.json` after your first `npm install` for reproducible CI builds. The workflow uses `npm install` so it also works before a lockfile exists.
- First run on a new runner can take several minutes because it generates the iOS project and builds with Xcode.