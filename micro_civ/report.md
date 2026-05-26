# 微型文明课程设计报告（第一阶段）

## （1）项目背景与目标
本课程设计以“微型文明”回合制策略环境为对象，目标是在有限地图与资源规则下完成自动决策。我在第一阶段的目标是构建一个稳定、可解释、可复现的 baseline AI，用于后续与第二阶段搜索规划算法进行对比。

第一阶段的具体目标如下：
- 完成可运行的回合制环境，包括地图、状态、规则、评分与日志。
- 保证所有动作都经过合法性校验，非法动作可安全处理。
- 实现规则式/贪心 baseline AI，在任意合法状态下都能输出合法动作。
- 为后续实验保留标准对比接口（合法动作获取、一步模拟、得分计算、日志追踪）。

## （2）系统整体设计
项目采用模块化设计，核心文件与职责如下：

- `map.py`：地图生成与查询。负责地形网格、邻域访问、城市控制范围、建城候选位置与 ASCII 渲染。
- `models.py`：核心数据模型。定义 `Action/City/CivilizationState/TechTree/Tile` 等对象，以及资源统一口径（`food/wood/ore/science`）。
- `rules.py`：规则中心。负责动作合法性判断、动作执行、回合结算、一步模拟。
- `game.py`：流程调度。负责 `reset/run/step` 主循环、日志输出、总结统计，不承载具体规则细节。
- `ai.py`：第一阶段 baseline AI。实现规则式/贪心决策与可解释打分。
- `scoring.py`：得分计算。只读状态并返回分数，不修改游戏状态。
- `gui_app.py` 与 `gui/`：PyQt6 图形化入口与界面组件。负责地图可视化、资源面板、日志面板与交互控件。

系统关键接口：
- 合法动作获取：`get_legal_actions_full()` 与 `get_legal_actions_pruned()`（baseline 使用 full）。
- 单回合推进：`Game.step(action)`。
- 一局运行：`Game.run(...)` / `run_episode(...)`。
- 一步模拟：`simulate_one_step(action)`（基于副本，不污染真实状态）。
- 当前得分：`current_score()`。

在完成核心规则系统与 baseline AI 后，进一步实现了 PyQt6 图形化界面，用于展示地图状态、资源变化与决策过程。该界面与命令行模式共用同一套规则与状态更新逻辑，便于教学演示与调试分析。

## （3）核心规则实现
### 3.1 动作与回合时序
支持动作：`build_city`、`build_building`、`research`、`skip`。  
每回合执行顺序固定为：
1. 获取动作  
2. 校验合法性  
3. 执行动作  
4. 资源结算  
5. 日志输出  
6. `turn + 1`

该顺序由 `game.py` 调度，规则细节在 `rules.py` 实现。
如图所示，`skip` 动作可在无高价值可执行动作时安全推进回合，并保持资源结算流程一致。

<p align="center">
  <img src="assets/跳过回合功能展示.gif" width="760">
</p>
<p align="center">图1 跳过回合功能演示</p>

### 3.2 合法性与安全执行
- 建城：检查越界、地形可建、城市间距、资源成本。
- 建筑：检查城市存在、科技前置、资源足够、同城不可重复建造。
- 科技：检查科技存在、未解锁、`science` 足够。
- 非法动作：拒绝执行并 fallback 为 `skip`，不会造成半执行状态。

`rules.py` 中采用“克隆-提交”原子执行机制，保证动作失败时真实状态不被部分修改。
建城动作在“可建地块 + 间距约束 + 资源成本”三重条件下触发，保证扩张行为符合课程规则设定，如图所示。

<p align="center">
  <img src="assets/建城功能展示.gif" width="760">
</p>
<p align="center">图2 建造城市功能演示</p>

### 3.3 资源与得分
- 回合结算来源：城市控制范围内地块基础产出 + 建筑额外产出。
- 资源字段统一：`food/wood/ore/science`。
- `scoring.py` 按城市数、建筑数、科技数和资源累计计算分数，仅做纯计算。
建筑建设会直接影响后续回合的资源增量，因此是资源产出机制中的关键操作环节，如图所示。

<p align="center">
  <img src="assets/建造建筑功能展示.gif" width="760">
</p>
<p align="center">图3 建造建筑功能演示</p>

## （4）baseline AI 设计（重点）
第一阶段 baseline AI 采用规则式/贪心策略，不使用 Beam Search、MCTS、Rolling Horizon 等高级搜索算法。

### 4.1 决策优先级
每回合按以下顺序决策：
1. 资源短板分析（库存 + 当前每回合收入）
2. 在合法建城动作中选高收益候选
3. 在合法科技动作中选最有价值科技
4. 在合法建筑动作中选最能缓解瓶颈的建筑
5. 若无高价值动作则 `skip`

baseline 强制使用 `get_legal_actions_full()`，不把剪枝动作集当作唯一依据。

### 4.2 资源短板分析
在 `analyze_resource_needs(...)` 中，分别计算：
- 当前库存 `current`
- 当前收入 `income`
- 资源压力 `pressure`（由库存缺口与收入缺口加权）
- 动态权重 `weights`（基础权重 + 压力放大）
- 瓶颈排序 `bottlenecks`

该分析结果作为建城/科技/建筑评分的统一输入，保证决策可解释。

### 4.3 建城评分函数
`score_city_site(...)` 基于候选位置的真实城市控制范围计算：
- `resource_totals`：控制范围内各资源总潜力
- `weighted_score`：按动态资源权重加权
- `raw_potential`：总产出潜力
- `diversity`：资源类型多样性

评分形式（实现逻辑）：
- `score = weighted_score + 0.20 * raw_potential + 0.40 * diversity`

并设置扩张阈值 `city_expand_score_threshold`，避免“有建城就建城”的盲目扩张。

### 4.4 科技选择逻辑
`score_research_action(...)` 按资源瓶颈与后续生产能力评分，映射关系为：
- 粮食瓶颈 -> `agriculture`
- 木材瓶颈 -> `logging`（对应题目中的 lumbering）
- 矿石瓶颈 -> `mining`
- 科技点瓶颈 -> `education`

评分考虑：
- 目标资源压力与权重
- 可落地城市槽位（尚未建对应建筑的城市数）
- 科技内在价值与研究成本惩罚
科技研究为中长期资源效率提升提供前置条件，baseline 会根据瓶颈动态选择最具收益的研究方向，如图所示。

<p align="center">
  <img src="assets/研究科技功能展示.gif" width="760">
</p>
<p align="center">图4 科技研究功能演示</p>

### 4.5 建筑选择逻辑
`score_building_action(...)` 依据建筑产出对瓶颈资源的缓解程度评分：
- `farm` -> 粮食
- `lumber_mill` -> 木材
- `mine` -> 矿石
- `library` -> 科技点

评分考虑：
- 目标资源直接增益
- 多资源加权增益
- 城市本地补短板加成

### 4.6 可解释性与调试
baseline 在 verbose 模式下输出决策理由，例如：
- `Chose build_city at (x, y): score=..., potential=...`
- `Chose research education: science bottleneck ...`
- `Chose build library in city 1: science bottleneck relief ...`

日志通过 `Game` 回合输出统一展示，便于复现实验与调参分析。
在系统演示中，也可启用 AI 托管连续运行以观察策略在多回合中的稳定行为与阶段性决策模式，如图所示。

<p align="center">
  <img src="assets/AI自动运行功能展示.gif" width="760">
</p>
<p align="center">图5 Baseline AI 托管运行示意图</p>

## （5）实验与结果分析

_自动生成时间：2026-04-21 17:03:20_

### 5.1 实验设置
- 对局数：20 局
- 最大回合数：30
- 对比策略：`RandomAgent` vs `BaselineAI`
- 随机种子（前若干项）：`[2026, 2027, 2028, 2029, 2030, 2031, 2032, 2033, ...]`
- 公平性说明：两种策略在相同种子列表上分别运行，每局都从干净初始状态开始。

### 5.2 统计结果
| Strategy | Avg Score | Score Std | Max | Min | Avg Cities | Avg Buildings | Avg Techs |
|---|---:|---:|---:|---:|---:|---:|---:|
| RandomAgent | 886.20 | 56.57 | 971 | 800 | 13.20 | 12.05 | 2.65 |
| BaselineAI | 996.85 | 75.36 | 1136 | 821 | 10.80 | 14.45 | 4.00 |

### 5.3 对比分析
- Baseline 胜/平/负：19/0/1
- Baseline 胜率：95.00%
- 平均分差（Baseline - Random）：110.65
- 最大分差：199
- 最小分差：-13

### 5.4 结论
- 在当前参数与种子集合下，BaselineAI 的平均得分高于 RandomAgent，说明规则式/贪心策略相对随机策略具有更稳定的决策质量。
- Baseline 在科技推进与整体得分上通常更稳健；后续可在此基础上继续引入第二阶段搜索算法做进一步提升。

## （6）总结与展望
第一阶段已完成从环境到策略的闭环：
- 地图、状态、规则、回合执行、评分与日志已联通。
- baseline AI 能在合法状态下稳定输出合法动作。
- 策略为可解释的规则式/贪心框架，适合作为后续搜索算法对照基线。

当前局限：
- baseline 不进行多步前瞻，长周期规划能力有限。
- 扩张与建设阈值仍依赖经验参数，需要更多实验校准。

下一阶段（展望）：
- 在保持当前接口不变的前提下，引入搜索规划（如 Beam Search）进行多步决策。
- 复用 `simulate_one_step`、完整合法动作接口与日志体系，做可重复、可解释的对比实验。
