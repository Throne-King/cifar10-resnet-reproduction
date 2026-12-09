# Re-run the three remaining CIFAR-10 configurations in parallel.
# Each run checkpoints last.pt every 500 iterations; --resume is used if present.
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
New-Item -ItemType Directory -Force -Path "outputs/logs" | Out-Null

$runs = @(
    @{ name = "resnet56"; args = @("--depth", "56") },
    @{ name = "plain20";  args = @("--depth", "20", "--plain") },
    @{ name = "plain56";  args = @("--depth", "56", "--plain") }
)

$procs = @()
foreach ($r in $runs) {
    $out = "outputs/repro/$($r.name)"
    $a = @("src/train_repro.py") + $r.args + @("--iters", "64000", "--eval-every", "500", "--out", $out)
    if (Test-Path "$out/last.pt") { $a += "--resume" }
    Write-Host "=== $($r.name) ==="
    $procs += Start-Process python -ArgumentList $a -PassThru -NoNewWindow `
        -RedirectStandardOutput "outputs/logs/repro_$($r.name).log" `
        -RedirectStandardError "outputs/logs/repro_$($r.name).err"
}
foreach ($p in $procs) { $p.WaitForExit() }

python src/plot_repro.py
python src/verify_repro.py
Write-Host "REST DONE"
