# PathPilot Physical Android Build & USB Debugging Guide
**Owner:** Deep Pathak (`feature/mobile-ui`)  
**Target:** Physical Android Phone over USB Debugging

---

## 1. Host Prerequisites
To compile the native Android APK and debug on a physical phone, ensure your workstation has:
- **Node.js** 18+ / 20+ / 26+ (verified: Node `v26.13.1`, npm `11.20.0`)
- **JDK 17** (recommended for Android Gradle Plugin 8.2.2; note that JDK 26+ is newer than AGP 8.2/Gradle 8.6 supports — set `JAVA_HOME` to JDK 17 when building)
- **Android SDK** (`ANDROID_HOME` / `ANDROID_SDK_ROOT`) with:
  - Android SDK Platform 34
  - Android SDK Build-Tools 34.0.0
  - Android NDK `26.1.10909125`
  - Android SDK Platform-Tools (`adb`)

---

## 2. Enable USB Debugging on Physical Phone
1. Open **Settings → About Phone → Software Information**.
2. Tap **Build Number** 7 times until *"You are now a developer!"* appears.
3. Open **Settings → Developer Options** and enable **USB Debugging**.
4. Connect phone via USB data cable and tap **Allow** on the *"Allow USB debugging?"* prompt.
5. Verify connection:
   ```powershell
   adb devices
   ```

---

## 3. Run Local Laptop Backend Bridge + `adb reverse`
1. From the repository root, start the USB integration bridge (or Ayushman's FastAPI server once merged):
   ```powershell
   python tests/mobile/mock_backend_server.py
   ```
2. Forward port `8000` over USB so the phone can reach `http://localhost:8000/api/v1`:
   ```powershell
   adb reverse tcp:8000 tcp:8000
   ```
3. (For Metro live reloading & JS/React Native debugger on physical phone):
   ```powershell
   adb reverse tcp:8081 tcp:8081
   ```

---

## 4. Build Debug APK & Install Over USB
From `mobile/`:
```powershell
npm.cmd install
npx.cmd react-native run-android
```
Or build the standalone debug APK directly with Gradle:
```powershell
cd mobile\android
.\gradlew.bat assembleDebug
adb install -r app\build\outputs\apk\debug\app-debug.apk
```
*(No signing keys or `.keystore` files are committed to Git; Gradle uses the local `~/.android/debug.keystore` automatically for debug builds).*

---

## 5. Debugging on Physical Phone
- Shake the phone (or run `adb shell input keyevent 82`) to open the **React Native Developer Menu**.
- Tap **Open DevTools** / **Reload** / **Toggle Element Inspector**.
- In the app, go to **Settings → Backend & USB Debugging** to toggle `Mock Mode`, edit the backend URL, tap **Probe Health**, or exercise the built-in **Device QA & Failure State Simulator** (GPS off, permission denied, offline, 503 API error, no route, stale data, mic denied).
