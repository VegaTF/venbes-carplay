# Builds the patched xfel (see patches/) with the LLVM clang installed on this PC. Run from the repo root.
$ErrorActionPreference = 'Stop'
$clang = 'C:\Program Files\LLVM\bin\clang.exe'
$root  = Split-Path -Parent $PSScriptRoot
$src   = Join-Path $root 'repos\xfel-src'
$lu    = Join-Path $root 'repos\libusb-1.0.30\x'
$shim  = Join-Path $root 'tools\win-shim'
$out   = Join-Path $root 'work\xfel-build'
New-Item -ItemType Directory -Force $out | Out-Null
& $clang -fsyntax-only -w -I $shim -I $src -I "$lu\include" (Join-Path $shim 'endian_check.c')
if ($LASTEXITCODE -ne 0) { throw "endianness check failed" }
$files = @(Get-ChildItem $src -Filter *.c | ForEach-Object FullName) + @(Get-ChildItem "$src\chips" -Filter *.c | ForEach-Object FullName)
& $clang -O2 -w -I $shim -I $src -I "$lu\include" $files "$lu\VS2022\MS64\dll\libusb-1.0.lib" -o "$out\xfel.exe"
if ($LASTEXITCODE -ne 0) { throw "build failed" }
Copy-Item "$lu\VS2022\MS64\dll\libusb-1.0.dll" $out -Force
"built $out\xfel.exe"
