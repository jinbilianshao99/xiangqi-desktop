# 中国象棋 · Qt 桌面版

基于 Qt（PySide6）的桌面程序，复用同一套规则引擎和 AI。

## 运行

    cd /home/lsx/work/xiangqi-desktop
    chmod +x 运行象棋Qt.sh
    ./运行象棋Qt.sh

或者：

    python3 app_qt.py

## 依赖

Manjaro 自带 python3 + PySide6 + 中文字体（Noto Sans CJK SC），无需 pip 安装、无需联网。

## 功能

双人对战 / 人机对战（你执红，三档难度，AI 后台线程计算）、完整走子规则、将军提示、
将死判定、中文记谱、悔棋（人机模式撤销一轮）、新开一局。棋盘和棋子用 QPainter 绘制。

## 文件

- app_qt.py — Qt 界面（本版本入口）。
- engine.py / ai.py — 规则引擎与 AI（与 GTK 版共用）。
- app.py — 仅提供记谱等少量公共函数（其 GTK 界面部分不会被本版本实例化）。
- test_engine.py — 14 项单元测试：`python3 test_engine.py`。
