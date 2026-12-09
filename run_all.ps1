# Reproduce the full experiment (PowerShell, from the project root).
$ErrorActionPreference = "Stop"

python src/prepare_data.py

python src/train.py --run-name resnet18_strong --model resnet18 --aug strong --epochs 160 --warmup 5 --label-smoothing 0.1
python src/train.py --run-name resnet18_basic --model resnet18 --aug basic --epochs 160 --warmup 5 --label-smoothing 0.1
python src/train.py --run-name simplecnn_strong --model simplecnn --aug strong --epochs 160 --warmup 5 --label-smoothing 0.1
python src/train.py --run-name resnet18_strong_nols --model resnet18 --aug strong --epochs 160 --warmup 5 --label-smoothing 0.0

python src/evaluate.py --run resnet18_strong
python src/evaluate.py --run resnet18_basic
python src/evaluate.py --run simplecnn_strong
python src/evaluate.py --run resnet18_strong_nols

python src/eda.py
python src/draw_architecture.py
python src/make_code_screenshots.py
python src/make_formulas.py
python src/visualize_results.py --run resnet18_strong
python src/build_report.py
