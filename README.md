<p align="center"><img src="docs/assets/icon.png" width="94" alt="OnCue"></p>

# OnCue

**Your stream. In your hands.** A free, open-source OBS Studio remote designed for IRL streamers and creators.

Run the Windows companion on your streaming PC and control OBS from Android — over trusted Wi-Fi or an optional Internet relay.

![OnCue Windows dashboard (sample data)](docs/assets/desktop.png)

## See OnCue in action

Watch the official launch teaser and feature walkthrough. Both videos use OnCue's demo interface and sample data.

| Launch teaser (15 seconds) | Feature walkthrough (24 seconds) |
| --- | --- |
| [<img src="docs/assets/launch-poster.jpg" width="230" alt="OnCue launch teaser">](docs/assets/OnCue-Launch.mp4) | [<img src="docs/assets/feature-poster.jpg" width="230" alt="OnCue feature walkthrough">](docs/assets/OnCue-Feature-Demo.mp4) |
| [Watch / download MP4](docs/assets/OnCue-Launch.mp4) | [Watch / download MP4](docs/assets/OnCue-Feature-Demo.mp4) |

[Watch both videos on the official OnCue website](https://oneyemgg-ctrl.github.io/OnCue/#demo).

## Download

Get matching **OnCue-Setup.exe** (Windows 10/11) and **OnCue.apk** (Android 8+) from the Releases section of this repository. Check SHA256SUMS.txt. All features are free; donations are optional.

## Features
- Start and stop streaming and recording; monitor live status.
- Switch scenes, control Studio mode and transitions.
- Mute inputs, adjust volume, expand scene folders and manage supported sources and filters.
- Edit supported fields in OBS's native broadcast setup using the account already connected to OBS.
- Pair by QR, local discovery or manual local PIN, then reconnect to a saved PC.
- Use Local or enable Anywhere for mobile data with the PC and optional HTTPS relay online. No Tailscale required.

## Setup

1. In OBS Studio, enable authentication in Tools > WebSocket Server Settings (usual port 4455).
2. Install OnCue for Windows and connect to OBS. The installer uses Python 3.10+ and WinGet for missing prerequisites.
3. Install the matching Android APK and scan OnCue's Local or Anywhere QR. Local discovery and manual local PIN also work.
4. Keep OBS and OnCue running on the PC. Closing the OnCue window leaves it in the system tray.

OnCue controls OBS; it does not encode or transport your camera video, including SRTLA bonding. Temporary relay addresses may change. Never directly expose the OBS WebSocket port to the Internet.

## Verify your download

Windows is currently unsigned; Android uses the project's local signing identity. GitHub hosting does not bypass SmartScreen or Play Protect; leave protections enabled. Compare the hashes against SHA256SUMS.txt:

```powershell
Get-FileHash .\OnCue-Setup.exe -Algorithm SHA256
Get-FileHash .\OnCue.apk -Algorithm SHA256
```

Checksums verify integrity, not safety by themselves. See the release's OnCue-Test.txt for test details and limitations.

## Build from source

- Windows/ — C# WinForms, Python companion and Windows UI Automation bridge; see BUILD-NOTES.txt.
- Android/ — Java launcher and responsive phone controls; see README.txt.
- docs/ — GitHub Pages website.
- Tests/ — verification results.

Keep private signing keys, OBS passwords, pairing tokens and Google OAuth credentials outside the repository. Never publish private keys.

## Support

Report bugs and request features using GitHub Issues. Donations will be available once the project owner configures a verified donation destination. Donations are voluntary; there are no paid features.

## License

Original OnCue code is MIT licensed. Dependencies retain their own licenses (THIRD-PARTY-NOTICES.md). Independent project, not affiliated with OBS Studio, YouTube, Microsoft, GitHub or Google.

