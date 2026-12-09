import torch
import torch.nn as nn


class DigitCNN(nn.Module):
    def __init__(self, num_classes=10):
        super().__init__()

        self.features = nn.Sequential(
            nn.Conv2d(1, 32, kernel_size=3, padding=1, bias=False),
            nn.BatchNorm2d(32),
            nn.ReLU(inplace=True),
            nn.MaxPool2d(2),                 # 28 -> 14

            nn.Conv2d(32, 64, kernel_size=3, padding=1, bias=False),
            nn.BatchNorm2d(64),
            nn.ReLU(inplace=True),
            nn.MaxPool2d(2),                 # 14 -> 7
        )

        self.classifier = nn.Sequential(
            nn.Flatten(),                    # (B,64,7,7) -> (B,3136)
            nn.Linear(64 * 7 * 7, 128),
            nn.ReLU(inplace=True),
            nn.Dropout(0.5),
            nn.Linear(128, num_classes),     # 输出 10 个 logits
        )

    def forward(self, x):
        x = self.features(x)
        x = self.classifier(x)
        return x


if __name__ == "__main__":
    model = DigitCNN()
    x = torch.randn(64, 1, 28, 28)
    y = model(x)

    print("输入:", x.shape)
    print("输出:", y.shape)
    print("参数量:", sum(p.numel() for p in model.parameters()))