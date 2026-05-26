# 微型文明课程设计（第一阶段）

本项目是“微型文明”课程设计第一阶段提交版本，包含完整可运行实现：
- 核心规则系统（地图、回合制、建城、建筑、科技、资源、评分）
- 基于规则/贪心的 baseline AI
- CLI 命令行版本
- PyQt6 GUI 图形界面版本
- Random vs Baseline 的实验对比脚本
- GIF 功能展示素材

## 环境要求
- Python 3.10 及以上（推荐 3.10 - 3.12）
- pip
- PyQt6（GUI 运行需要）

## 安装方式
在项目目录 `micro_civ/` 下执行：

```bash
pip install -r requirements.txt
```

## 运行方式
在项目目录 `micro_civ/` 下执行。

### CLI
```bash
python main.py
```

### GUI
```bash
python gui_app.py
```

### GUI 快速自检
```bash
python gui_app.py --smoke
```

### 测试
```bash
python -m unittest discover -s tests -p "test_*.py" -v
```

### 实验
```bash
python experiment.py
```

将实验结果同步回 `report.md` 的“实验与结果分析”章节：

```bash
python experiment.py --update-report
```

## 项目结构
- `main.py`：CLI 入口
- `gui_app.py`：GUI 入口（PyQt6）
- `game.py`：回合主流程调度（reset / step / run）
- `rules.py`：动作合法性、动作执行、回合结算、一步模拟
- `ai.py`：第一阶段 baseline AI（规则式/贪心）
- `map.py`：地图生成、城市候选位与地图查询
- `models.py`：核心数据结构（状态、动作、城市、科技等）
- `scoring.py`：得分计算
- `experiment.py`：实验对比脚本（Random vs Baseline）
- `report.md`：课程设计报告
- `assets/`：GIF 展示素材
- `tests/`：基础 smoke tests
