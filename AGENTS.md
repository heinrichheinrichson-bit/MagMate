# MagMate releases

Use this repository as the version history for the native Android app.

For each new finished version, increment the Android version code and version name, verify the signed APK, commit the matching sources and tag the commit as `v<versionName>`. Publish a GitHub release for that tag with the tested APK and relevant user documentation. Confirm the release assets are downloadable. Keep previous tags and releases intact.

Preserve the application ID and signing identity for in-place updates. Keep signing keys, credentials, and local databases out of Git and release assets.

## Windows

Keep Windows sources under `windows/`. Use tags `windows-v<version>` for desktop releases so Android tags remain independent. Attach the verified Windows executable and the matching user guide. Keep installed databases and generated build output out of Git.

## Product scope

Keep every new MagMate module straightforward and usable as a first version. Prefer one clear everyday workflow, explicit labels, few mandatory fields, and familiar controls. Verify the normal flow in the actual app. Defer advanced options and additional process steps until a real workplace need is known.
