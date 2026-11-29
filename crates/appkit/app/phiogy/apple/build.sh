#!/bin/sh
# Build Phiogy for Apple, on a Mac with Xcode and rustup. One line, from
# anywhere:
#
#   crates/appkit/app/phiogy/apple/build.sh ios TEAMID   the iPhone and iPad app, signed with
#                                                        your team and put on the iPhone plugged in
#   crates/appkit/app/phiogy/apple/build.sh sim          the app in the iOS simulator
#   crates/appkit/app/phiogy/apple/build.sh mac          the Mac app, target/mac/Phiogy.app
#
# TEAMID is the ten letters of your Apple developer team (Xcode,
# Settings, Accounts); PHIOGY_TEAM may hold it instead. Xcode signs
# with it and makes the provisioning profile itself. The Xcode project
# (Phiogy.xcodeproj) can be opened and run from Xcode as well: its first
# phase is `build.sh rust`, which builds the Rust library.
set -e
here="$(cd "$(dirname "$0")" && pwd)"
root="$(cd "$here/../../../../.." && pwd)"
export PATH="$HOME/.cargo/bin:$PATH"
what="${1:-ios}"

# The Rust library for one target, as a static library, and the system
# libraries it needs, for Xcode to link.
library() {
  triple="$1"
  rustup target add "$triple" >/dev/null
  cd "$root"
  cargo rustc -p phiogy --lib --crate-type staticlib --target "$triple" --profile quick \
    --target-dir "$root/target/ios" -- --print native-static-libs 2> "$root/target/ios-$triple.log" \
    || { tail -40 "$root/target/ios-$triple.log"; exit 1; }
  system="$(sed -n 's/.*native-static-libs: //p' "$root/target/ios-$triple.log" | tail -1)"
  if [ -n "$system" ]; then
    printf 'RUST_SYSTEM = %s\n' "$system" > "$here/local.system.xcconfig"
  fi
}

# What is this Mac's own: the team, and the system libraries last found.
settings() {
  team="$1"
  {
    [ -n "$team" ] && printf 'DEVELOPMENT_TEAM = %s\n' "$team"
    [ -f "$here/local.system.xcconfig" ] && cat "$here/local.system.xcconfig"
  } > "$here/local.xcconfig"
}

case "$what" in
  rust)
    # Xcode's own phase: the library for what Xcode is building.
    library "${2:-aarch64-apple-ios}"
    ;;
  ios)
    team="${2:-$PHIOGY_TEAM}"
    [ -n "$team" ] || { echo "say your team: build.sh ios TEAMID (Xcode, Settings, Accounts)"; exit 1; }
    library aarch64-apple-ios
    settings "$team"
    xcodebuild -project "$here/Phiogy.xcodeproj" -target Phiogy -configuration Release -sdk iphoneos \
      -allowProvisioningUpdates SYMROOT="$root/target/ios/xcode" build
    app="$root/target/ios/xcode/Release-iphoneos/Phiogy.app"
    echo "built $app"
    # Onto the iPhone plugged in, where there is one.
    device="$(xcrun devicectl list devices 2>/dev/null | awk '/available|connected/ && /iPhone|iPad/ {print $3; exit}')"
    if [ -n "$device" ]; then
      xcrun devicectl device install app --device "$device" "$app"
      xcrun devicectl device process launch --device "$device" com.phiegg.phiogy || true
    else
      echo "no iPhone found: plug it in and trust this Mac, or open Phiogy.xcodeproj and press Run"
    fi
    ;;
  sim)
    library aarch64-apple-ios-sim
    settings "${2:-$PHIOGY_TEAM}"
    xcodebuild -project "$here/Phiogy.xcodeproj" -target Phiogy -configuration Release -sdk iphonesimulator \
      CODE_SIGNING_ALLOWED=NO SYMROOT="$root/target/ios/xcode" build
    app="$root/target/ios/xcode/Release-iphonesimulator/Phiogy.app"
    xcrun simctl boot "iPhone 16" 2>/dev/null || true
    open -a Simulator
    xcrun simctl install booted "$app"
    xcrun simctl launch booted com.phiegg.phiogy
    ;;
  mac)
    # The desk app, through gpui's own Mac backend, in a bundle with
    # Phiogy's files beside the program, where it looks for them.
    cd "$root"
    cargo build -p phiogy --profile quick --target-dir "$root/target/mac"
    app="$root/target/mac/Phiogy.app"
    mkdir -p "$app/Contents/MacOS"
    cp "$root/target/mac/quick/phiogy" "$app/Contents/MacOS/phiogy"
    rm -rf "$app/Contents/MacOS/asset"
    cp -R "$here/../asset" "$app/Contents/MacOS/asset"
    cp "$here/Mac-Info.plist" "$app/Contents/Info.plist"
    codesign --force --sign - "$app"
    echo "built $app"
    open "$app"
    ;;
  *)
    echo "build.sh ios TEAMID | sim | mac"
    exit 1
    ;;
esac
