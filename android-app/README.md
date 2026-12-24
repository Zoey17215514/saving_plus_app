# Saving Plus for Android

A phone app that connects to your Saving Plus server. Your records live on the server, so every
phone you log in on shows the same data (this is the "sync").

## Before you start
1. The server must be running and reachable from the phone (see the main README):
   `python server.py` + `cloudflared tunnel --url http://localhost:5000`
2. Copy the `https://….trycloudflare.com` address. You type it into the app once.

## Get the APK - easiest way (no Android Studio)
1. Put this whole project in a GitHub repository (the `.github` folder must be at the top).
2. GitHub > Actions > "Build Android APK" > Run workflow.
3. When it finishes (about 3 minutes), download the `SavingPlus-apk` artifact, unzip it, and copy
   `app-debug.apk` to your phone.
4. Open it on the phone. Android will ask to allow "install unknown apps" for your file manager or
   browser. Allow it for this once.

## Or build it yourself with Android Studio
1. Install Android Studio. File > Open > choose the `android-app` folder. Let it sync.
2. Build > Build Bundle(s) / APK(s) > Build APK(s). The file is in `app/build/outputs/apk/debug/`.
3. Or plug in your phone (USB debugging on) and press Run.

## Using the app
- First launch: type your server address, tap Connect, then create your account or log in.
- Menu (top right): Reload, Change server. The free quick tunnel gives a NEW address each restart,
  so use Change server when it changes. A permanent address needs a Cloudflare named tunnel + domain.
- Export CSV and Backup save into the phone's Downloads folder. Import and Restore open the file picker.
- Plain `http://` is only accepted for home-network addresses (like http://192.168.1.20:5000).

## Notes
- Needs Android 7.0 or newer.
- The APK is a debug build signed with a debug key. That is fine for your own use. To publish on
  Google Play you would make a signed release build.
- It has no internet access without your server: if the server is off, the app shows "Can't reach the server".
