# Security policy

Current release: 4.3.0. Please use GitHub private vulnerability reporting if enabled, or request a private reporting method in an issue without including sensitive information. Do not post credentials, stream keys, real pairing QR/PIN codes or private relay information.

Use Local on trusted networks; it uses HTTP. Keep OBS WebSocket authentication enabled and do not directly expose its port. Anywhere uses a temporary third-party HTTPS relay with an expiring high-entropy QR token. Revoke untrusted devices. Capture privacy depends on Windows and the capture method.

Windows currently lacks trusted Authenticode signing. APK signatures establish project-key integrity, not Google Play review. If you suspect a false positive, report it to the security vendor and maintainer. Do not bypass protective settings.
