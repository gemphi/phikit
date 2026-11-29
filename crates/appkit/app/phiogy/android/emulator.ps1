# Run Phiogy on the Android emulator, on this PC.
# Usage: android\emulator.ps1 [-Build] [-Phone phiogy]
#   -Build  builds the emulator's package first (build.ps1 -Abi x86_64).
#   -Phone  the emulator's phone to start (avdmanager's name), made once:
#           avdmanager create avd -n phiogy -k "system-images;android-34;google_apis;x86_64" -d pixel_7
# Starts the phone unless it is running, waits for it to boot, puts
# target\mobile\phiogy-x86_64.apk on it and opens Phiogy. What the app
# says is in the phone's log: adb logcat -s phiogy RustStdoutStderr
param([switch]$Build, [string]$Phone = 'phiogy')
$ErrorActionPreference = 'Continue'
$crate = $PSScriptRoot | Split-Path
$root = Resolve-Path "$crate\..\..\..\.."
$sdk = "$env:USERPROFILE\Android\sdk"
$adb = "$sdk\platform-tools\adb.exe"
$apk = "$root\target\mobile\phiogy-x86_64.apk"
# The package's name and its one activity (AndroidManifest.xml).
$activity = 'com.phiegg.phiogy/android.app.NativeActivity'

if ($Build) { & "$PSScriptRoot\build.ps1" -Abi x86_64 }

# The phone, in a window of its own, drawing on the PC's GPU.
$running = (& $adb devices) -match '^emulator-\d+\s+device'
if (-not $running) {
  Start-Process "$sdk\emulator\emulator.exe" -ArgumentList @('-avd', $Phone, '-gpu', 'host', '-no-snapshot-save') -WindowStyle Normal
}
& $adb wait-for-device
while ((& $adb shell getprop sys.boot_completed 2>$null) -notmatch '1') { Start-Sleep -Seconds 2 }
'booted'

& $adb install -r $apk
if ($LASTEXITCODE -ne 0) { throw "the package did not go on: $apk" }
& $adb shell am start -n $activity
