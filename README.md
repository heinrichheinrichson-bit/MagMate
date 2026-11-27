# MagMate

Magazinverwaltung für Windows und Android mit lokaler SQLite-Datenhaltung.

- **Windows** – [Desktop-App, Bedienung und Build](windows/README.md)
- **Android** – [Installation auf dem Galaxy S22](docs/Installation.md)

## Android-Quellcode

Native Android-Oberfläche und Android-Kamera in Java. Die mitgelieferte Python-Logik unter `app/src/main/python/magmate.py` verwaltet die SQLite-Datenbank. Die Android-Kamera übergibt Vorschaubilder an den eingebundenen ZXing-QR-Decoder. Die App benötigt zur Laufzeit keine Netzwerkberechtigung.

## Lokaler Build

- Android Studio mit JDK 17 oder 21 und Android SDK 35 einrichten.
- Das Verzeichnis in Android Studio öffnen und einen Debug-Build erstellen. Unter Windows geht das auch über `gradlew.bat :app:assembleDebug`.
- Die APK erscheint in `app/build/outputs/apk/debug/`. Die mitgelieferte APK ist ein signierter Test-Build für Android-Geräte mit ARM64 sowie x86-64-Emulatoren.

## Installation und Versionen

Die fertige APK und die QR-Testetiketten findest du bei den [GitHub-Releases](https://github.com/heinrichheinrichson-bit/MagMate/releases). Die [Installationsanleitung](docs/Installation.md) beschreibt den Test auf dem Galaxy S22.

Jede fertige Version erhält einen eigenen Git-Tag und ein Release mit der passenden APK.
