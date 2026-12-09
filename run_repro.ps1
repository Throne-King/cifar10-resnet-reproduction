# Reproduce He et al. (2016) CIFAR-10 experiments, Sec. 4.2 protocol.
# 64k iterations, batch 128, SGD lr 0.1 with x0.1 at 32k/48k.
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

$runs = @(
    @{ name = "resnet20"; args = @("--depth", "20") },
    @{ name = "resnet32"; args = @("--depth", "32") },
    @{ name = "resnet56"; args = @("--depth", "56") },
    @{ name = "plain20";  args = @("--depth", "20", "--plain") },
    @{ name = "plain56";  args = @("--depth", "56", "--plain") }
)

New-Item -ItemType Directory -Force -Path "outputs/logs", "outputs/repro" | Out-Null

foreach ($r in $runs) {
    Write-Host "=== training $($r.name) ==="
    python src/train_repro.py $r.args --iters 64000 --eval-every 500 --out "outputs/repro/$($r.name)" 2>&1 |
        Tee-Object -FilePath "outputs/logs/repro_$($r.name).log"
}
Write-Host "ALL DONE"
