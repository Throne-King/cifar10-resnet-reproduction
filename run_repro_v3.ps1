# v3 schedule: the two 56-layer models first (2-way), then the three fast ones.
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
New-Item -ItemType Directory -Force -Path "outputs/logs", "outputs/repro" | Out-Null

function Start-Run($name, $extra) {
    $a = @("src/train_repro.py", "--iters", "64000", "--eval-every", "500", "--out", "outputs/repro/$name") + $extra
    if (Test-Path "outputs/repro/$name/last.pt") { $a += "--resume" }
    Write-Host "=== $name ==="
    Start-Process python -ArgumentList $a -PassThru -NoNewWindow `
        -RedirectStandardOutput "outputs/logs/repro_$name.log" `
        -RedirectStandardError "outputs/logs/repro_$name.err"
}

$r56 = Start-Run "resnet56" @("--depth", "56")
$p56 = Start-Run "plain56" @("--depth", "56", "--plain")
$r56.WaitForExit(); $p56.WaitForExit()

$r20 = Start-Run "resnet20" @("--depth", "20")
$r32 = Start-Run "resnet32" @("--depth", "32")
$p20 = Start-Run "plain20" @("--depth", "20", "--plain")
$r20.WaitForExit(); $r32.WaitForExit(); $p20.WaitForExit()

python src/plot_repro.py
python src/verify_repro.py
Write-Host "V3 DONE"
