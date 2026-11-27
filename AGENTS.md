# MagMate releases

Use this repository as the version history for the native Android app.

For each new finished version, increment the Android version code and version name, verify the signed APK, commit the matching sources and tag the commit as `v<versionName>`. Publish a GitHub release for that tag with the tested APK and relevant user documentation. Confirm the release assets are downloadable. Keep previous tags and releases intact.

Preserve the application ID and signing identity for in-place updates. Keep signing keys, credentials, and local databases out of Git and release assets.
