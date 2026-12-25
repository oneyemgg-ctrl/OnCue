OnCue 4.3 Android source, Android 8+.
Original Bash: build.sh requires JDK, Android SDK platform 34/build-tools 34.0.0, ZXing Core 3.5.3, private release keystore and password file. Optional R8.
Windows: use build-windows.py --help. The tested build used Android Studio JBR JDK 25 and its bundled r8.jar (provide --d8-jar); API 34 and Build Tools 34.0.0 provide aapt, zipalign and apksigner. Supply your existing PKCS#8 private key and signing certificate, never publish the private key. Existing keys can also sign the aligned unsigned APK using apksigner with a keystore.
Use the original signing identity for updating installed versions. A replacement identity requires uninstall/reinstall and may lose pairing.
Android does not request secure-window capture blocking. The PC retains optional capture privacy.
