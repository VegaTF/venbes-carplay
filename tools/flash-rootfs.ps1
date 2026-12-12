# Writes the ROOTFS partition of a full 16 MiB image to the SPI NOR through the patched xfel, in 64 KiB chunks.
# Chunks equal in -Image and -Baseline (the image the flash holds now) are skipped. Every written chunk is accepted
# only when two consecutive reads agree with the expected bytes (the FEL link is flaky), else it is rewritten (3 tries).
# Install:  .\flash-rootfs.ps1 -Image work\pack\d_repack.bin -Baseline dumps\nor_16m_a.bin
# Restore:  .\flash-rootfs.ps1 -Image dumps\nor_16m_a.bin  -Baseline work\pack\d_repack.bin
param(
    [Parameter(Mandatory)][string]$Image,
    [Parameter(Mandatory)][string]$Baseline,
    [uint32]$Start = 0x284000,   # ROOTFS start in the GPT image
    [uint32]$End   = 0xF64000    # ROOTFS end (UDISK starts here and is never written)
)
$ErrorActionPreference = 'Stop'
$root  = Split-Path -Parent $PSScriptRoot
$x     = Join-Path $root 'work\xfel-build\xfel.exe'
$tmp   = Join-Path $root 'work\flash'
$chunk = 65536
New-Item -ItemType Directory -Force $tmp | Out-Null

function Resolve-InRoot([string]$p) { if ([IO.Path]::IsPathRooted($p)) { $p } else { Join-Path $root $p } }
$img  = [IO.File]::ReadAllBytes((Resolve-InRoot $Image))
$base = [IO.File]::ReadAllBytes((Resolve-InRoot $Baseline))
if ($img.Length -ne 16777216 -or $base.Length -ne 16777216) { throw 'both images must be 16 MiB' }
if ($Start % 4096 -ne 0 -or ($End - $Start) % $chunk -ne 0) { throw 'range must be chunk aligned' }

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

function Get-Slice([byte[]]$data, [uint32]$off) { $s = New-Object byte[] $chunk; [Array]::Copy($data, $off, $s, 0, $chunk); ,$s }
function Same([byte[]]$a, [byte[]]$b) { [Convert]::ToBase64String($a) -ceq [Convert]::ToBase64String($b) }

$todo = @()
for ($a = $Start; $a -lt $End; $a += $chunk) {
    if (-not (Same (Get-Slice $img $a) (Get-Slice $base $a))) { $todo += $a }
}
"chunks to write: $($todo.Count) of $(($End - $Start) / $chunk)"
if ($todo.Count -eq 0) { 'nothing to do'; return }

# sanity: the first chunk to rewrite must currently hold the baseline bytes, otherwise this is not the expected device state
$first = $todo[0]
if (-not (Same (Read-Stable $first $chunk) (Get-Slice $base $first))) {
    $cur = Read-Stable $first $chunk
    if (-not (Same $cur (Get-Slice $img $first))) { throw "flash at 0x$($first.ToString('X')) matches neither baseline nor image: aborting, nothing was written" }
    'first chunk already holds the new image (resuming)'
}

$n = 0; $watch = [Diagnostics.Stopwatch]::StartNew()
foreach ($a in $todo) {
    $want = Get-Slice $img $a
    $f = Join-Path $tmp 'chunk.bin'; [IO.File]::WriteAllBytes($f, $want)
    $ok = $false
    for ($try = 1; $try -le 3 -and -not $ok; $try++) {
        Invoke-Xfel @('spinor', 'erase', "$a", "$chunk")
        Invoke-Xfel @('spinor', 'write', "$a", $f)
        $ok = Same (Read-Stable $a $chunk) $want
        if (-not $ok) { "  chunk 0x$($a.ToString('X')) try $try did not verify" }
    }
    if (-not $ok) { throw "chunk 0x$($a.ToString('X')) failed 3 times: STOP, the flash is in a mixed state; restore with the original image" }
    $n++
    if ($n % 10 -eq 0 -or $n -eq $todo.Count) { "{0}/{1} chunks verified ({2:N0} s)" -f $n, $todo.Count, $watch.Elapsed.TotalSeconds }
}
"DONE: $n chunks written and verified (two agreeing reads each)"
