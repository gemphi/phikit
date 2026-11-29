# Phiogy's Android resources, made from what the app already has, into a
# folder that build.ps1 compiles: the theme (android\res) as it is, and
#   values\phiogy-color.xml  the look's ground and ink (appkit asset\look.tsv,
#                            `phiogy`: window.fill, icon.ink);
#   drawable\mark.xml        the mark (asset\icon\phiogy.svg) as a vector;
#   drawable\mark_icon.xml   the same, inside an adaptive icon's safe circle;
#   drawable\start.xml       what the system shows while the app starts:
#                            the ground with the mark in its middle;
#   mipmap-anydpi-v26\icon.xml  the launcher's icon: the mark on the ground.
# Nothing is drawn by hand here: a new mark or a new look is a new build.
# Usage: android\res.ps1 -Out <folder>
param([Parameter(Mandatory)][string]$Out)
$ErrorActionPreference = 'Stop'
$crate = $PSScriptRoot | Split-Path
$look = "$crate\..\..\asset\look.tsv"
$svg = Get-Content "$crate\asset\icon\phiogy.svg" -Raw

if (Test-Path $Out) { Move-Item $Out "$Out.old.$(Get-Date -Format yyyyMMddHHmmss)" }
Copy-Item "$crate\android\res" $Out -Recurse
New-Item -ItemType Directory -Force "$Out\drawable", "$Out\mipmap-anydpi-v26" | Out-Null
$write = { param($path, $text) [IO.File]::WriteAllText("$Out\$path", $text, (New-Object Text.UTF8Encoding $false)) }

# The look's colours, by token.
function Get-Color([string]$Token) {
  $row = Select-String -Path $look -Pattern "^phiogy\tcolor\t$([regex]::Escape($Token))\t(#[0-9a-fA-F]{6})" | Select-Object -First 1
  if (-not $row) { throw "the look has no phiogy colour $Token" }
  $row.Matches[0].Groups[1].Value
}
& $write 'values\phiogy-color.xml' @"
<?xml version="1.0" encoding="utf-8"?>
<!-- Made by android\res.ps1 from appkit asset\look.tsv. -->
<resources>
    <color name="ground">$(Get-Color 'window.fill')</color>
    <color name="ink">$(Get-Color 'icon.ink')</color>
</resources>
"@

# The mark: its picture's box and its one path, drawn even-odd.
$box = [regex]::Match($svg, 'viewBox="([^"]+)"').Groups[1].Value -split '\s+' | ForEach-Object { [double]::Parse($_, [Globalization.CultureInfo]::InvariantCulture) }
$path = [regex]::Match($svg, ' d="([^"]+)"').Groups[1].Value
if ($box.Count -ne 4 -or -not $path) { throw 'asset\icon\phiogy.svg has no box or no path' }
# A vector of the mark, its box `$Room` times as wide as the mark's.
function Get-Vector([double]$Room, [string]$Shown) {
  $side = $box[2] * $Room
  $shift = ($side - $box[2]) / 2
  $f = { param($n) $n.ToString('0.###', [Globalization.CultureInfo]::InvariantCulture) }
  @"
<?xml version="1.0" encoding="utf-8"?>
<!-- Made by android\res.ps1 from asset\icon\phiogy.svg. -->
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="$Shown" android:height="$Shown"
    android:viewportWidth="$(& $f $side)" android:viewportHeight="$(& $f $side)">
    <group android:translateX="$(& $f ($shift - $box[0]))" android:translateY="$(& $f ($shift - $box[1]))">
        <path android:fillColor="@color/ink" android:fillType="evenOdd" android:pathData="$path" />
    </group>
</vector>
"@
}
& $write 'drawable\mark.xml' (Get-Vector 1 '96dp')
# An adaptive icon is 108 across, and only the 66 in its middle is sure to show.
& $write 'drawable\mark_icon.xml' (Get-Vector (108 / 66) '108dp')
& $write 'drawable\start.xml' @"
<?xml version="1.0" encoding="utf-8"?>
<!-- Made by android\res.ps1: the ground, and the mark in its middle. -->
<layer-list xmlns:android="http://schemas.android.com/apk/res/android">
    <item android:drawable="@color/ground" />
    <item android:drawable="@drawable/mark" android:width="96dp" android:height="96dp" android:gravity="center" />
</layer-list>
"@
& $write 'mipmap-anydpi-v26\icon.xml' @"
<?xml version="1.0" encoding="utf-8"?>
<!-- Made by android\res.ps1: the launcher's icon, the mark on the ground. -->
<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">
    <background android:drawable="@color/ground" />
    <foreground android:drawable="@drawable/mark_icon" />
</adaptive-icon>
"@
"resources in $Out"
