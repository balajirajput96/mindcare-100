[app]
title = MindCare 100
package.name = mindcare100
package.domain = com.mindcare100
source.dir = .
source.include_exts = py,png,jpg,kv,atlas,json
version = 1.0.0

requirements = python3,kivy==2.3.0,requests,urllib3,charset-normalizer,idna,certifi,openssl

orientation = portrait
fullscreen = 0

# Android settings for Google Play Store (.aab)
android.permissions = INTERNET
android.api = 34
android.minapi = 24
android.ndk = 28c
android.accept_sdk_license = True
android.archs = arm64-v8a, armeabi-v7a
android.allow_backup = True
android.release_artifact = aab
android.debug_artifact = apk

# Uncomment and provide PNGs (512x512 icon, 1024x1024 presplash) before Play Store build:
# icon.filename = %(source.dir)s/assets/icon.png
# presplash.filename = %(source.dir)s/assets/presplash.png

[buildozer]
log_level = 2
warn_on_root = 1
