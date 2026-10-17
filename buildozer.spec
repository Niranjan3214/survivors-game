[app]
title = Survivors
# Must be globally unique on Google Play and can never change after the first upload.
package.name = survivors
package.domain = com.yourstudio

source.dir = .
source.include_exts = py,png,ttf,wav,txt
source.exclude_dirs = .venv,iterations,save,bin,.buildozer,__pycache__,android
source.exclude_patterns = game.py,game_ui.py,Zoo.py,atmcard_maker.py,onlineshoppingcatsample.py,Atmcard_info.txt,requirements.txt

# Bump version for every Play upload (versionCode is derived from it).
version = 1.0.0

# python-for-android's pygame recipe builds pygame 2.1 on SDL2; the game avoids pygame-ce-only APIs.
requirements = python3,pygame

orientation = landscape
fullscreen = 1
icon.filename = %(source.dir)s/android/icon.png
presplash.filename = %(source.dir)s/android/presplash.png
android.presplash_color = #0C0D14

# Only haptics; no internet, storage or personal-data permissions.
android.permissions = VIBRATE

# Google Play requires a recent target SDK - check Play Console's current requirement before uploading.
android.api = 35
android.minapi = 24
android.archs = arm64-v8a, armeabi-v7a
android.accept_sdk_license = True
android.allow_backup = True

android.release_artifact = aab
android.debug_artifact = apk
p4a.bootstrap = sdl2

[buildozer]
log_level = 2
warn_on_root = 1
