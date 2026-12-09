# Resume the three fast models from their 500-iter checkpoints.
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
New-Item -ItemType Directory -Force -Path "outputs/logs" | Out-Null

$runs = @(
    @{ name = "resnet20"; args = @("--depth", "20") },
    @{ name = "resnet32"; args = @("--depth", "32") },
    @{ name = "plain20";  args = @("--depth", "20", "--plain") }
)
$procs = @()
foreach ($r in $runs) {
    $a = @("src/train_repro.py") + $r.args + @("--iters", "64000", "--eval-every", "500",
          "--resume", "--out", "outputs/repro/$($r.name)")
    Write-Host "=== resume $($r.name) ==="
    $procs += Start-Process python -ArgumentList $a -PassThru -NoNewWindow `
        -RedirectStandardOutput "outputs/logs/repro_$($r.name).log" `
        -RedirectStandardError "outputs/logs/repro_$($r.name).err"
}
foreach ($p in $procs) { $p.WaitForExit() }
python src/plot_repro.py
python src/verify_repro.py
Write-Host "RESUME DONE"
