# Write test on an erased flash region: check it is 0xFF, write a pattern, verify, erase, verify. Every read is accepted
# only when two consecutive reads agree (the FEL link is flaky). Usage: .\flash-region-test.ps1 [-Address 2097152] [-Length 4096]
param([uint32]$Address = 2097152, [uint32]$Length = 4096)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$x    = Join-Path $root 'work\xfel-build\xfel.exe'
$tmp  = Join-Path $root 'work\regiontest'
New-Item -ItemType Directory -Force $tmp | Out-Null

function Invoke-Xfel { param([string[]]$XfelArgs)
    $ErrorActionPreference = 'Continue'
    $out = & $x @XfelArgs 2>&1
    if ($LASTEXITCODE -ne 0) { throw "xfel $($XfelArgs -join ' ') failed: $out" }
}

function Read-Stable([uint32]$addr, [uint32]$len) {
    for ($try = 0; $try -lt 8; $try++) {
        $f1 = Join-Path $tmp 'r1.bin'; $f2 = Join-Path $tmp 'r2.bin'
        Remove-Item -LiteralPath $f1, $f2 -ErrorAction SilentlyContinue
        Invoke-Xfel @('spinor', 'read', "$addr", "$len", $f1)
        Invoke-Xfel @('spinor', 'read', "$addr", "$len", $f2)
        $b1 = [IO.File]::ReadAllBytes($f1); $b2 = [IO.File]::ReadAllBytes($f2)
        if ($b1.Length -eq $len -and [Convert]::ToBase64String($b1) -ceq [Convert]::ToBase64String($b2)) { return ,$b1 }
    }
    throw "no stable read at $addr"
}

function Test-AllFF([byte[]]$b) { foreach ($v in $b) { if ($v -ne 255) { return $false } } return $true }

# context window: one sector before and after must not change
$ctxBefore = Read-Stable ($Address - 4096) 4096
$ctxAfter  = Read-Stable ($Address + $Length) 4096

"1. region before test"
$before = Read-Stable $Address $Length
if (-not (Test-AllFF $before)) { throw "region is not erased (0xFF): aborting, nothing was written" }
"   all 0xFF, stable"

$pattern = New-Object byte[] $Length
for ($i = 0; $i -lt $Length; $i++) { $pattern[$i] = [byte](($i * 7 + 0x5A) -band 0xFE) }   # never 0xFF
$pfile = Join-Path $tmp 'pattern.bin'
[IO.File]::WriteAllBytes($pfile, $pattern)

"2. write pattern"
Invoke-Xfel @('spinor', 'write', "$Address", $pfile)
$after = Read-Stable $Address $Length
if ([Convert]::ToBase64String($after) -cne [Convert]::ToBase64String($pattern)) { throw "readback differs from pattern after write" }
"   readback equals pattern (two agreeing reads)"

"3. erase region"
Invoke-Xfel @('spinor', 'erase', "$Address", "$Length")
$erased = Read-Stable $Address $Length
if (-not (Test-AllFF $erased)) { throw "region is not 0xFF after erase" }
"   all 0xFF again"

"4. neighbours unchanged"
$cb = Read-Stable ($Address - 4096) 4096
$ca = Read-Stable ($Address + $Length) 4096
if ([Convert]::ToBase64String($cb) -cne [Convert]::ToBase64String($ctxBefore)) { throw "sector before the region changed" }
if ([Convert]::ToBase64String($ca) -cne [Convert]::ToBase64String($ctxAfter)) { throw "sector after the region changed" }
"   both neighbouring sectors unchanged"
"RESULT: write test passed at address $Address length $Length"
