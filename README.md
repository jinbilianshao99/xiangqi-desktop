# 中国象棋 · 桌面版

Manjaro XFCE 上直接运行的原生 GTK3 桌面程序，无需浏览器。

## 运行

    cd /home/lsx/work/xiangqi-desktop
    chmod +x 运行象棋.sh
    ./运行象棋.sh

或者：

    python3 app.py

也可在文件管理器里右键 `运行象棋.sh` → 允许运行/执行。

## 功能

- 双人对战：两人轮流走红黑双方。
- 人机对战：玩家执红（下方），AI 执黑，三档难度（简单/中等/困难），AI 在后台线程计算，界面不卡。
- 完整走子规则、将军提示、将死/困毙判定、中文记谱、悔棋（人机模式撤销双方各一步）、新开一局。
- 棋盘用 Cairo 绘制，棋子为圆形中文棋子，不依赖任何图片或网络。

## 依赖

Manjaro 自带的 python3 + python-gobject（GTK3）+ PangoCairo + 中文字体即可，无需 pip 安装。

## 文件

- engine.py — 规则引擎（纯逻辑）。
- ai.py — 极大极小搜索 + alpha-beta 剪枝。
- app.py — GTK3 界面与对局逻辑。
- test_engine.py — 14 项单元测试：`python3 test_engine.py`。
