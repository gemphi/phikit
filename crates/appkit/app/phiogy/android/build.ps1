# Build Phiogy for Android: a signed debug package, with no Gradle.
# Usage: android\build.ps1 [-Abi arm64-v8a|x86_64] [-Check] [-Install]
#   -Abi     the processor: arm64-v8a (a phone, the default) or x86_64
#            (the emulator on a PC, android\emulator.ps1).
#   -Check   only type-checks the library for Android, then stops.
#   -Install puts the package on the phone adb sees (USB debugging on).
#   -NoRtc   leaves the real WebRTC out (the `rtc` feature): a call then
#            joins and carries nothing. A person's package always has it:
#            the library's build fetches the prebuilt WebRTC for Android
#            from GitHub once (zed-industries/livekit-rust-sdks,
#            webrtc-android-arm64-release, into target\mobile) unless
#            LK_CUSTOM_WEBRTC names a copy, and needs the NDK
#            (ANDROID_NDK_HOME, set here). Only the emulator's x86_64
#            build has reason to leave it out.
# What it uses, all under the person's folder (README "On a phone"):
#   Android\android-ndk-r27c, Android\sdk (build-tools 34.0.0,
#   platforms android-34, platform-tools), .jdks\jdk-17*.
# The package lands at target\mobile\phiogy.apk (x86_64: phiogy-x86_64.apk).
param([ValidateSet('arm64-v8a', 'x86_64')][string]$Abi = 'arm64-v8a', [switch]$Check, [switch]$Install, [switch]$NoRtc)
# The tools say what they do on stderr; each one's exit code is checked.
$ErrorActionPreference = 'Continue'
$crate = $PSScriptRoot | Split-Path
$root = Resolve-Path "$crate\..\..\..\.."
$home_ = $env:USERPROFILE
$ndk = "$home_\Android\android-ndk-r27c\toolchains\llvm\prebuilt\windows-x86_64\bin"
$sdk = "$home_\Android\sdk"
$tools = "$sdk\build-tools\34.0.0"
$jar = "$sdk\platforms\android-34\android.jar"
$env:JAVA_HOME = (Get-ChildItem "$home_\.jdks" -Directory -Filter 'jdk-17*' | Select-Object -First 1).FullName
$env:Path = "$env:JAVA_HOME\bin;$env:Path"
$out = "$root\target\mobile"
# Each processor's Rust target.
$target = @{ 'arm64-v8a' = 'aarch64-linux-android'; 'x86_64' = 'x86_64-linux-android' }[$Abi]
$under = $target.Replace('-', '_')
$api = 26

# The NDK's compiler for the C in Phiogy's crates (ring, psm), and its linker.
$clang = "$ndk\$target$api-clang.cmd"
Set-Item "env:CC_$under" $clang
Set-Item "env:CXX_$under" "$ndk\$target$api-clang++.cmd"
Set-Item "env:AR_$under" "$ndk\llvm-ar.exe"
Set-Item "env:CARGO_TARGET_$($under.ToUpper())_LINKER" $clang

# The library, optimised (the `quick` profile), at normal priority: a cargo below normal that holds the package cache's lock starves under any other work and holds every other cargo (7 December 2026).
$verb = if ($Check) { 'check' } else { 'build' }
$argument = @($verb, '-p', 'phiogy', '--lib', '--target', $target, '--profile', 'quick', '--target-dir', $out, '-j', '4', '--message-format', 'short')
if (-not $NoRtc) {
  $argument += @('--features', 'rtc')
  $env:ANDROID_NDK_HOME = "$home_\Android\android-ndk-r27c"
}
# clang and link.exe write temporary files where TMP says: a folder of
# this build's own, made here, so a cleaned temp folder never stops a link.
$env:TMP = "$env:LOCALAPPDATA\Temp\phiogy-build"
New-Item -ItemType Directory -Force $env:TMP | Out-Null
$env:TEMP = $env:TMP
$process = Start-Process cargo -ArgumentList $argument -WorkingDirectory $root -NoNewWindow -PassThru -RedirectStandardOutput "$out\android-$Abi.out" -RedirectStandardError "$out\android-$Abi.err"
# Read now, or PowerShell 5.1 forgets the exit code.
$null = $process.Handle
$process.PriorityClass = 'Normal'
$process.WaitForExit()
if ($process.ExitCode -ne 0) { Get-Content "$out\android-$Abi.err" | Select-String -Pattern '^(error|warning: unused)|error\[|failed' | Select-Object -First 40; throw "cargo $verb failed ($($process.ExitCode)): $out\android-$Abi.err" }
if ($Check) { 'checked'; return }

# The package's own files: Phiogy's asset folder, and the list of them
# that the app copies out by (data/app.tsv, phone.list).
$stage = "$out\android-stage-$Abi"
if (Test-Path $stage) { Move-Item $stage "$stage.old.$(Get-Date -Format yyyyMMddHHmmss)" }
New-Item -ItemType Directory -Force "$stage\assets", "$stage\lib\$Abi" | Out-Null
$list = (Select-String -Path "$crate\data\app.tsv" -Pattern '^phone\.list\t(.+)$').Matches[0].Groups[1].Value
Copy-Item "$crate\asset\*" "$stage\assets" -Recurse
$names = Get-ChildItem "$stage\assets" -Recurse -File | ForEach-Object { $_.FullName.Substring("$stage\assets\".Length).Replace('\', '/') }
# What stays out of the package (data/app.tsv, phone.leave): scenes and pictures, which the phone reads
# from the server as it needs them; the package carries the tables and the icons.
$leave = (Select-String -Path "$crate\data\app.tsv" -Pattern '^phone\.leave\t(.+)$').Matches[0].Groups[1].Value -split ' '
$names = @($names | Where-Object { $name = $_; -not ($leave | Where-Object { $name -like $_ }) })
[IO.File]::WriteAllText("$stage\assets\$list", ($names -join "`n") + "`n")

# The library, without its symbols.
& "$ndk\llvm-strip.exe" --strip-unneeded -o "$stage\lib\$Abi\libphiogy.so" "$out\$target\quick\libphiogy.so"

# The manifest and the files, then the library beside them.
$name = @{ 'arm64-v8a' = 'phiogy'; 'x86_64' = 'phiogy-x86_64' }[$Abi]
$bare = "$out\$name.bare.apk"
# The window's theme (android\res) first, compiled, then linked in with the manifest.
$res = "$out\android-res-$Abi.zip"
& "$tools\aapt2.exe" compile --dir "$crate\android\res" -o $res
if ($LASTEXITCODE -ne 0) { throw 'aapt2 compile failed' }
& "$tools\aapt2.exe" link -o $bare -I $jar --manifest "$crate\android\AndroidManifest.xml" $res
if ($LASTEXITCODE -ne 0) { throw 'aapt2 link failed' }
# The app's few lines of Java (android\java: the picker of files, Pick), compiled against the platform and made
# into the package's classes.dex.
$classes = "$out\android-java-$Abi"
if (Test-Path $classes) { Move-Item $classes "$classes.old.$(Get-Date -Format yyyyMMddHHmmss)" }
New-Item -ItemType Directory -Force "$classes\class", "$classes\dex" | Out-Null
$java = @(Get-ChildItem "$crate\android\java" -Recurse -Filter *.java | ForEach-Object { $_.FullName })
& javac -source 8 -target 8 -classpath $jar -d "$classes\class" $java 2>&1 | Out-Host
if ($LASTEXITCODE -ne 0) { throw 'javac failed' }
$built = @(Get-ChildItem "$classes\class" -Recurse -Filter *.class | ForEach-Object { $_.FullName })
& "$tools\d8.bat" --lib $jar --min-api $api --output "$classes\dex" $built 2>&1 | Out-Host
if ($LASTEXITCODE -ne 0) { throw 'd8 failed' }
Add-Type -AssemblyName System.IO.Compression, System.IO.Compression.FileSystem
$zip = [IO.Compression.ZipFile]::Open($bare, 'Update')
[void][IO.Compression.ZipFileExtensions]::CreateEntryFromFile($zip, "$classes\dex\classes.dex", 'classes.dex')
[void][IO.Compression.ZipFileExtensions]::CreateEntryFromFile($zip, "$stage\lib\$Abi\libphiogy.so", "lib/$Abi/libphiogy.so")
# The files by their paths with forward slashes, which aapt2 on Windows
# writes with backslashes, where the phone finds nothing.
$names + $list | ForEach-Object { [void][IO.Compression.ZipFileExtensions]::CreateEntryFromFile($zip, "$stage\assets\$($_.Replace('/', '\'))", "assets/$_") }
$zip.Dispose()

# Aligned, then signed with the debug key (made once, Android's usual one).
$aligned = "$out\$name.aligned.apk"
& "$tools\zipalign.exe" -p -f 4 $bare $aligned
if ($LASTEXITCODE -ne 0) { throw 'zipalign failed' }
$key = "$home_\.android\debug.keystore"
if (-not (Test-Path $key)) {
  New-Item -ItemType Directory -Force (Split-Path $key) | Out-Null
  & keytool -genkeypair -keystore $key -storepass android -keypass android -alias androiddebugkey -keyalg RSA -keysize 2048 -validity 10000 -dname 'CN=Android Debug,O=Android,C=US' 2>&1 | Out-Null
}
$apk = "$out\$name.apk"
& "$tools\apksigner.bat" sign --ks $key --ks-pass pass:android --key-pass pass:android --out $apk $aligned 2>&1 | Out-Host
if ($LASTEXITCODE -ne 0) { throw 'apksigner failed' }
"{0} ({1:N1} MB)" -f $apk, ((Get-Item $apk).Length / 1MB)

if ($Install) { & "$sdk\platform-tools\adb.exe" install -r $apk }
