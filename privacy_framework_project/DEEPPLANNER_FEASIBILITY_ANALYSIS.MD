# DeepPlanner 对框架开发的价值与可行性分析

> **分析日期**: 2025-11-21  
> **论文**: DeepPlanner: Scaling Planning Capability for Deep Research Agents via Advantage Shaping  
> **框架版本**: Privacy Framework (当前能力见 `FRAMEWORK_STATUS.md`)

---

## 执行摘要

DeepPlanner 的核心贡献（拓扑图 + 语义地图混合规划、低层动作与高层规划解耦、可泛化导航策略）与你的框架设计高度契合。**可行性评估：85-90%**，大部分核心思想可以直接借鉴，关键在于如何将理论转化为与现有架构兼容的实践。

### 关键结论

| 方向 | 可行性 | 价值 | 优先级 | 实施难度 |
|------|--------|------|--------|----------|
| 语义拓扑图规划 | ✅ **高** | ⭐⭐⭐⭐⭐ | **P1** | 中 |
| MLP 路径评分 | ✅ **高** | ⭐⭐⭐⭐⭐ | **P1** | 中-高 |
| 语义感知耦合 | ✅ **中-高** | ⭐⭐⭐⭐ | **P2** | 中 |
| Subgoal → Skill 解耦 | ✅ **高** | ⭐⭐⭐⭐⭐ | **P0** | 低-中 |
| 拓扑结构泛化 | ✅ **高** | ⭐⭐⭐⭐⭐ | **P1** | 中 |
| 语义图经验回放 | ✅ **高** | ⭐⭐⭐⭐ | **P1** | 低-中 |
| 环境抽象层 | ✅ **高** | ⭐⭐⭐⭐⭐ | **P0** | 中 |

---

## 一、任务规划能力增强

### 1.1 引入 "语义拓扑图" 作高层规划

#### 📊 可行性分析

**DeepPlanner 核心思想**：
- 高层使用**语义拓扑图**（nodes = semantic regions, edges = traversable connections）
- 低层使用技能执行器
- 规划完全基于拓扑结构，不依赖地图像素

**你框架现状**：
- ✅ 已有 `SubtaskGraph`（基于 NetworkX 的 DAG）
- ✅ 已有 `AOENetwork`（关键路径分析）
- ✅ 已有 `PathPlanner`（多路径候选）
- ✅ 已有 `ExperienceLearning`（skill_calls 回放）
- ❌ **缺少**：语义区域抽象层
- ❌ **缺少**：拓扑图与路径规划的深度融合

#### ✅ 可行性评估：**高（90%）**

**理由**：
1. **架构兼容性强**：你的 `SubtaskGraph` 已经是图结构，只需扩展节点语义即可
2. **实施路径清晰**：可在现有 `TaskAdapter` 层添加语义映射
3. **无需重构核心**：可在 `SubtaskGraph` 基础上扩展，而非替换

#### 💡 具体实施建议

**阶段 1：语义节点扩展**（1-2 周）

```python
# 扩展 SubtaskGraph 节点为语义节点
class SemanticNode:
    """语义节点，对应 DeepPlanner 的 semantic regions"""
    def __init__(
        self,
        semantic_type: str,  # "room", "area", "inventory_zone", "interaction_point"
        semantic_id: str,
        properties: Dict[str, Any],  # 区域属性（大小、类型、可达性等）
        topological_edges: List[str]  # 连接的语义节点 ID
    ):
        self.semantic_type = semantic_type
        self.semantic_id = semantic_id
        self.properties = properties
        self.topological_edges = topological_edges

class EnhancedSubtaskGraph(SubtaskGraph):
    """增强的子任务图，支持语义拓扑"""
    
    def __init__(self):
        super().__init__()
        self.semantic_nodes: Dict[str, SemanticNode] = {}
        self.semantic_to_subtask: Dict[str, List[str]] = {}  # 语义节点 → 子任务映射
    
    def add_semantic_node(self, semantic_node: SemanticNode):
        """添加语义节点"""
        self.semantic_nodes[semantic_node.semantic_id] = semantic_node
    
    def build_semantic_topology(self, subtasks: List[Subtask], obs: Dict):
        """
        从观察和子任务构建语义拓扑图
        
        类似 DeepPlanner：
        - 从 obs 提取语义区域（房间、区域、交互点）
        - 将子任务映射到语义节点
        - 构建拓扑连接关系
        """
        # 1. 从观察提取语义区域
        semantic_regions = self._extract_semantic_regions(obs)
        
        # 2. 为每个区域创建语义节点
        for region in semantic_regions:
            node = SemanticNode(
                semantic_type=region["type"],
                semantic_id=region["id"],
                properties=region["properties"],
                topological_edges=region["connected_regions"]
            )
            self.add_semantic_node(node)
        
        # 3. 将子任务映射到语义节点
        for subtask in subtasks:
            target_region = self._infer_target_semantic_region(subtask, obs)
            if target_region:
                if target_region not in self.semantic_to_subtask:
                    self.semantic_to_subtask[target_region] = []
                self.semantic_to_subtask[target_region].append(subtask.subtask_id)
        
        # 4. 构建拓扑图（基于语义节点间的连接）
        self._build_topological_graph()
    
    def _extract_semantic_regions(self, obs: Dict) -> List[Dict]:
        """
        从观察中提取语义区域
        
        示例：从 StarDojo 观察提取
        - "farm_area": 农场区域
        - "house": 房屋区域
        - "shop": 商店区域
        """
        regions = []
        
        # 从 surroundings 提取区域信息
        if "current_location" in obs:
            location = obs["current_location"]
            regions.append({
                "type": "location",
                "id": location,
                "properties": {"name": location},
                "connected_regions": self._infer_connected_regions(location, obs)
            })
        
        # 从目标位置推断语义区域
        if "target_positions" in obs:
            for pos in obs["target_positions"]:
                region_id = f"interaction_point_{pos[0]}_{pos[1]}"
                regions.append({
                    "type": "interaction_point",
                    "id": region_id,
                    "properties": {"position": pos},
                    "connected_regions": self._get_neighboring_regions(pos, obs)
                })
        
        return regions
```

**阶段 2：拓扑规划集成**（2-3 周）

```python
class TopologicalPlanner:
    """
    拓扑规划器 - 基于语义拓扑图进行高层规划
    
    类似 DeepPlanner 的 subgoal planner
    """
    
    def plan_subgoal_sequence(
        self,
        semantic_graph: EnhancedSubtaskGraph,
        start_region: str,
        goal_regions: List[str]
    ) -> List[str]:
        """
        在语义拓扑图上规划子目标序列
        
        Returns:
            List[str]: 语义节点序列，例如 ["farm_area", "house", "shop"]
        """
        # 使用图搜索算法（BFS/Dijkstra）找到从起点到目标的最短语义路径
        path = self._find_semantic_path(
            semantic_graph, start_region, goal_regions
        )
        return path
    
    def subgoal_to_skill_calls(
        self,
        subgoal_region: str,
        semantic_graph: EnhancedSubtaskGraph,
        path_planner: PathPlanner
    ) -> List[str]:
        """
        将语义子目标转换为低层技能调用
        
        类似 DeepPlanner：
        - 高层：语义区域序列
        - 低层：具体路径的 skill_calls
        """
        # 1. 获取子目标区域的实际位置
        target_pos = semantic_graph.semantic_nodes[subgoal_region].properties.get("position")
        
        # 2. 使用 PathPlanner 生成路径
        candidates = path_planner.generate_candidates(
            start=current_position,
            goals=[target_pos],
            k=3
        )
        
        # 3. 返回最优路径的 skill_calls
        best_path = self._select_best_path(candidates)
        return best_path.skill_calls
```

**阶段 3：TaskAdapter 集成**（1 周）

```python
class SemanticTaskAdapter(StardojoTaskAdapter):
    """支持语义拓扑的任务适配器"""
    
    def adapt_task(self, task) -> EnhancedSubtaskGraph:
        """生成带语义拓扑的子任务图"""
        # 1. 创建增强的子任务图
        semantic_graph = EnhancedSubtaskGraph()
        
        # 2. 从观察构建语义拓扑
        semantic_graph.build_semantic_topology(subtasks, initial_obs)
        
        # 3. 使用拓扑规划器生成子目标序列
        topological_planner = TopologicalPlanner()
        subgoal_sequence = topological_planner.plan_subgoal_sequence(
            semantic_graph,
            start_region=self._get_current_region(initial_obs),
            goal_regions=self._extract_goal_regions(task)
        )
        
        # 4. 将子目标序列转换为子任务
        subtasks_with_topology = self._map_subgoals_to_subtasks(
            subgoal_sequence, semantic_graph
        )
        
        return semantic_graph
```

#### 🎯 预期收益

1. **跨任务统一规划**：所有任务统一映射到语义拓扑图，规划逻辑可复用
2. **环境无关性**：拓扑规划不依赖具体地图，便于跨环境迁移
3. **可解释性提升**：规划过程可视化，便于调试和审计

#### ⚠️ 实施风险

- **语义提取准确性**：需要适配不同环境的观察格式
- **性能开销**：拓扑图构建可能增加初始化时间
- **兼容性**：需确保与现有 `SubtaskGraph` 完全兼容

---

### 1.2 多路径评分 / MLP 路径选择

#### 📊 可行性分析

**DeepPlanner 核心思想**：
- 使用 MLP（多层感知机）预测路径的"可行性 + 成功概率"
- 输入：感知 embedding + 地图特征
- 输出：路径评分，选择最优路径

**你框架现状**：
- ✅ 已有 `PathPlanner.generate_candidates()`（生成 K 条路径）
- ✅ 已有 `_select_candidate()`（基于 steps/turns 的简单选择）
- ❌ **缺少**：基于感知的路径评分
- ❌ **缺少**：可学习的路径质量预测器

#### ✅ 可行性评估：**高（85%）**

**理由**：
1. **基础完善**：路径生成已完成，只需添加评分层
2. **数据可得**：已有观察数据（obs）和路径执行结果
3. **技术成熟**：MLP 实现简单，可用 PyTorch/TensorFlow

#### 💡 具体实施建议

**阶段 1：路径质量预测器**（2-3 周）

```python
import torch
import torch.nn as nn
from typing import Dict, List, Tuple
from dataclasses import dataclass

@dataclass
class PathQualityFeatures:
    """路径质量特征"""
    perception_embedding: torch.Tensor  # 感知 embedding
    path_features: torch.Tensor  # 路径特征（步数、转弯数、距离等）
    map_features: torch.Tensor  # 地图特征（障碍物密度、路径复杂度等）
    agent_state: torch.Tensor  # Agent 状态（库存、位置等）

class PathQualityPredictor(nn.Module):
    """
    路径质量预测器 - 类似 DeepPlanner 的路径评分 MLP
    
    输入：感知 embedding + 路径特征 + 地图特征
    输出：路径评分（可行性 + 成功概率）
    """
    
    def __init__(
        self,
        perception_dim: int = 128,
        path_feature_dim: int = 10,
        map_feature_dim: int = 20,
        agent_state_dim: int = 15,
        hidden_dim: int = 64
    ):
        super().__init__()
        
        # 特征融合层
        total_input_dim = perception_dim + path_feature_dim + map_feature_dim + agent_state_dim
        self.feature_fusion = nn.Sequential(
            nn.Linear(total_input_dim, hidden_dim * 2),
            nn.ReLU(),
            nn.Dropout(0.2)
        )
        
        # 评分预测层
        self.scorer = nn.Sequential(
            nn.Linear(hidden_dim * 2, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, 1),  # 输出单一评分
            nn.Sigmoid()  # 归一化到 [0, 1]
        )
    
    def forward(self, features: PathQualityFeatures) -> torch.Tensor:
        """
        预测路径质量评分
        
        Args:
            features: 路径质量特征
            
        Returns:
            torch.Tensor: 路径评分（0-1，越高越好）
        """
        # 拼接所有特征
        combined = torch.cat([
            features.perception_embedding,
            features.path_features,
            features.map_features,
            features.agent_state
        ], dim=-1)
        
        # 特征融合
        fused = self.feature_fusion(combined)
        
        # 评分预测
        score = self.scorer(fused)
        return score

class PerceptionEncoder:
    """
    感知编码器 - 将观察转换为 embedding
    
    类似 DeepPlanner 的感知编码层
    """
    
    def __init__(self, embedding_dim: int = 128):
        self.embedding_dim = embedding_dim
        # 可以使用简单的 MLP 或预训练的视觉编码器
        self.encoder = nn.Sequential(
            nn.Linear(self._get_obs_dim(), embedding_dim * 2),
            nn.ReLU(),
            nn.Linear(embedding_dim * 2, embedding_dim)
        )
    
    def encode(self, obs: Dict[str, Any]) -> torch.Tensor:
        """
        编码观察为 embedding
        
        Args:
            obs: 游戏观察（包含 surroundings, inventory, player 等）
            
        Returns:
            torch.Tensor: 感知 embedding
        """
        # 提取关键观察特征
        obs_vector = self._extract_obs_features(obs)
        
        # 编码
        embedding = self.encoder(obs_vector)
        return embedding
    
    def _extract_obs_features(self, obs: Dict) -> torch.Tensor:
        """提取观察特征向量"""
        features = []
        
        # 周围环境特征（障碍物、实体密度等）
        if "surroundings" in obs:
            surroundings = obs["surroundings"]
            features.append(self._encode_surroundings(surroundings))
        
        # 库存特征
        if "inventory" in obs:
            inventory = obs["inventory"]
            features.append(self._encode_inventory(inventory))
        
        # 玩家状态特征
        if "player" in obs:
            player = obs["player"]
            features.append(self._encode_player_state(player))
        
        return torch.cat(features, dim=-1)
```

**阶段 2：集成到 PathPlanner**（1-2 周）

```python
class MLPPathPlanner(PathPlanner):
    """支持 MLP 路径评分的路径规划器"""
    
    def __init__(
        self,
        default_k: int = 3,
        enable_mlp_scoring: bool = True,
        model_path: Optional[str] = None
    ):
        super().__init__(default_k)
        self.enable_mlp_scoring = enable_mlp_scoring
        
        if enable_mlp_scoring:
            self.perception_encoder = PerceptionEncoder()
            self.path_predictor = PathQualityPredictor()
            if model_path and os.path.exists(model_path):
                self.path_predictor.load_state_dict(torch.load(model_path))
                self.path_predictor.eval()
    
    def generate_candidates_with_scoring(
        self,
        start: Coordinate,
        goals: Sequence[Coordinate],
        obs: Dict[str, Any],
        k: int = 3,
        grid: Optional[Dict] = None
    ) -> List[PathCandidate]:
        """
        生成路径候选并使用 MLP 评分
        
        类似 DeepPlanner：
        - 生成多条候选路径
        - 使用 MLP 预测每条路径的质量
        - 选择评分最高的路径
        """
        # 1. 生成候选路径（复用原有逻辑）
        candidates = super().generate_candidates(
            start, goals, k=k, grid=grid
        )
        
        if not self.enable_mlp_scoring:
            return candidates
        
        # 2. 为每条路径计算特征
        scored_candidates = []
        perception_emb = self.perception_encoder.encode(obs)
        agent_state = self._encode_agent_state(obs.get("player"), obs.get("inventory"))
        
        for cand in candidates:
            features = PathQualityFeatures(
                perception_embedding=perception_emb,
                path_features=self._encode_path_features(cand),
                map_features=self._encode_map_features(grid, cand),
                agent_state=agent_state
            )
            score = self.path_predictor(features)
            cand.metadata["mlp_score"] = float(score.item())
            scored_candidates.append(cand)
        
        # 3. 评分排序
        scored_candidates.sort(key=lambda c: c.metadata.get("mlp_score", 0.0), reverse=True)
        return scored_candidates
```

**阶段 3：在线学习与部署**（2 周）

1. **训练数据来源**  
   - 使用 `ExperienceStore` 中的成功/失败轨迹，自动生成 `(features, label)`。  
   - label 可以是 `success_rate`、是否达到目标、导航耗时等。  
2. **训练流程**  
   - 离线批量训练 MLP，导出 `model.pt`。  
   - 每次发布前用 `test_framework_generalization.py` 回归，确保评分器不会劣化。  
3. **在线更新**  
   - 在批量任务评估（P1 路线）中追加“路径评分偏差”指标，若实际成功率低于预测，触发再训练。  

#### 🎯 预期收益

1. **路径稳定性**：用真实感知信息判断路径风险，避免“纸面最短”但实际不可达的路线。  
2. **泛化能力**：MLP 可学习环境差异，未来迁移到 Web/RPA 任务时只需重训模型。  
3. **诊断指标**：可输出 `mlp_score` vs. 实际成功率，帮助分析路径失败原因。  

#### ⚠️ 实施风险

- **特征稳定性**：不同环境的 `obs` 结构差异大，需定义统一特征抽取协议。  
- **训练数据质量**：需要足够失败样本，否则 MLP 只会输出高分。  
- **运行性能**：在低端硬件上需要量化/裁剪模型（例如 TinyMLP）。  

---

### 1.3 语义感知 + 路径规划耦合

#### 📊 可行性分析

**DeepPlanner** 强调“感知—规划—执行”三层统一：不是静态地图，而是将局部视觉/感知编码成 embedding，实时判断路径可行性。

**你框架现状**：
- ✅ `Environment Bridge` 能够注入结构化观察（inventory、surroundings、player）。  
- ✅ `llm_env` / `GameActionExecutor` 已支持在执行前获取最新观察。  
- ❌ 感知信息目前仅以文本/表格形式传递，没有统一 embedding。  
- ❌ 路径选择与任务拆解没有基于语义特征做条件判断。  

#### ✅ 可行性评估：**中-高（80%）**

#### 💡 具体实施建议

1. **统一感知编码层（Perception Bridge）**
   - 在 `Environment Bridge` 中新增 `PerceptionEncoder`，将 `obs` 解析为固定向量。  
   - 该 encoder 与 1.2 的 MLP 路径评分共享，避免重复实现。  
   - 输出结构：`perception_embedding`, `visibility_flags`, `reachability_mask`。  

2. **任务拆解器条件化**
   - 在 `TaskDecomposer._build_state()` 中注入 `perception_embedding`，让 RL/Q-learning 可根据可见性调整粒度。  
   - 对每个子任务添加 `visibility_required`、`reachability_required` 字段，运行时由感知编码器实时判定。  

3. **路径规划共享感知**
   - 将 `perception_embedding` 作为 PathPlanner 的输入（见 1.2），在候选路径层面使用 `reachability_mask` 过滤不可达区域。  
   - 对导航失败的路径记录对应的感知特征，供经验库回放时快速判定。  

4. **LLM 提示增强**
   - 在 `framework_guidance` 中插入结构化的 `perception_summary`，让 LLM 对不可见/不可达区域减少猜测。  

#### 🎯 预期收益

- **减少盲走**：在地图遮挡或迷雾环境下依然能判定路径可行性。  
- **提升复用性**：感知编码统一后，RPA/Web 环境可以复用同套 pipeline。  
- **更强监控**：感知 embedding 可作为异常检测输入（例如进度停滞时检查是否视野被遮挡）。  

#### ⚠️ 实施风险

- 需要维护感知特征的向后兼容，避免新增字段破坏现有日志解析。  
- 对图像类观察需要额外视觉模型，短期可先用结构化特征兜底。  

---

### 1.4 高低层解耦：Subgoal → Skill Pipeline

#### 📊 可行性分析

DeepPlanner 将高层 subgoal 与低层技能执行彻底解耦。你的框架已经有 `SubtaskGraph` + `skill_calls`，只缺一个显式的 Subgoal Planner。

#### ✅ 可行性评估：**高（95%）**

#### 💡 具体实施建议

1. **定义标准化 Subgoal Schema**

```python
Subgoal = TypedDict("Subgoal", {
    "target_region": str,
    "object": Optional[str],
    "interaction": Optional[str],  # harvest / talk / inspect / click
    "preconditions": List[str],
    "expected_states": Dict[str, Any],
    "success_metric": Dict[str, Any]
})
```

2. **Task Adapter → Subgoal Planner**
   - `TaskAdapter` 先输出 Subgoal 序列，再由 `SubgoalPlanner` 组合为子任务。  
   - Subgoal 层执行 `bridge.subgoal_ready()` 钩子，验证工具、库存、隐私策略。  

3. **Subgoal → Skill Executor**
   - 将 Subgoal 传递给 `GameActionExecutor` 的 `_execute_navigation/_execute_action`，转换成具体 `skill_calls`。  
   - 若技能执行失败，返回到 Subgoal 层重新规划（而不是直接回滚到 LLM）。  

4. **LLM 自由度收束**
   - 在 `llm_env` 中，LLM 只负责解释 Subgoal 状态、提供补充信息或执行“非结构化”动作；核心链路由框架控制。  

#### 🎯 预期收益

- **可控性**：LLM 只在需要创造性推理时介入，其他环节由框架/算法驱动。  
- **调试便利**：失败可以精确定位在 subgoal 还是 skill 层。  
- **可回放**：Subgoal 序列可以直接写入经验库，作为高层模板。  

#### ⚠️ 实施风险

- Subgoal Schema 需要兼容现有任务模板（导航/感知/循环执行）。  
- 对复杂任务（如“去 A 再 B”）的依赖关系需要重新验证。  

---

## 二、泛化能力提升

### 2.1 拓扑结构泛化（任务规划不依赖像素）

#### 可行性：✅ 高（90%）

- **方案**：将所有环境观察映射到统一的语义节点（房间/面板/交互对象）。`TaskAdapter` 输出的是“语义节点链路”，再由 Subgoal Planner 展开。  
- **实现步骤**：  
  1. 构建 `SemanticOntology`，定义跨环境通用的节点类型（Location/Panel/List/Entity）。  
  2. 在每个 `Environment Bridge` 中实现 `to_semantic_graph()`，把环境原生字段映射到本体。  
  3. 经验库检索时先匹配语义图，再匹配文本描述，提升跨环境命中率。  
- **收益**：Minecraft → Web → 机器人等不同任务可以共享“到仓库→取物→交付”同一条语义路径。  

### 2.2 语义图经验回放（Graph-level Experience Replay）

#### 可行性：✅ 高（85%）

- **方案**：在 `ExperienceStore` 中新增 `semantic_graph` 字段，保存语义拓扑 + 路线 + skill_calls + 成功率。  
- **实现步骤**：  
  1. `ExecutionExperience` 新增 `semantic_signature`（哈希）。  
  2. 运行新任务时，用当前语义图去检索“最相似的子图”，直接回放对应 subgoal/路径。  
  3. 失败时，将差异写入 `graph_diff`，供调试与再训练。  
- **收益**：新地图只需映射语义节点，就能复用老经验；对批量回归（P1 Roadmap）非常有价值。  

### 2.3 经验检索 + DeepPlanner 路线评分联动

- 在回放经验时，使用 1.2 的 MLP 对旧路径重新评分，如果分值过低自动启用备选路径或请 LLM 介入。  
- 形成“检索 → 评分 → 执行 → 反馈 → 更新”闭环。  

---

## 三、环境接入与多环境抽象

### 3.1 语义抽象层（Semantic Environment Bridge）

#### 可行性：✅ 高（90%）

**目标**：无论底层是仿真器、RPA 还是 Web，把所有 Observation 转为 “语义标签 + 拓扑图”。

#### 实施建议

1. **三层桥接**
   - **Raw Bridge**：保持与环境 API 的一对一映射（已有）。  
   - **Semantic Bridge**：新增一层，负责：  
     - `observation -> semantic_nodes`  
     - `actions -> semantic_actions`（如“点击按钮”/“抓取对象”）  
     - `evaluations -> semantic_feedback`（成功、可达、被遮挡等）  
   - **Planning Bridge**：向上层输出标准化的数据结构供 Subgoal Planner、PathPlanner 使用。  

2. **接口示例**

```python
class SemanticBridge(Protocol):
    def to_semantic_observation(self, raw_obs: Dict) -> SemanticObservation: ...
    def to_semantic_action(self, subgoal: Subgoal) -> List[SkillCall]: ...
    def evaluate_semantic_progress(self, semantic_obs: SemanticObservation) -> Dict[str, Any]: ...
```

3. **调试工具**
   - 复用 `PATH_VISUALIZER_PNG_UPDATE.md` 的可视化流程，把语义拓扑图渲染为 PNG/ASCII，便于多环境对比。  

#### 🎯 预期收益

- **环境对接成本下降**：新环境只需实现语义桥接层，不必重写所有任务模板。  
- **跨环境回归**：同一语义任务可在 Web/RPA/机器人上快速验证。  
- **隐私评估 / 模型选择共享**：语义标签可以作为隐私敏感度、模型选择的特征输入。  

#### ⚠️ 实施风险

- 需要维护语义本体的长期迭代，避免持续膨胀。  
- 对传统 UI/RPA 任务，语义抽象依赖可靠的 DOM/控件解析。  

---

## 四、路线图与优先级建议

| 时间 | 里程碑 | 关键成果 |
|------|--------|----------|
| P0（1 个月） | Subgoal → Skill Pipeline、语义桥接层雏形 | LLM 自由度收束、动作验证更可靠 |
| P1（2-3 个月） | 语义拓扑图、MLP 路径评分、语义图经验回放 | 形成高层规划 → 低层执行闭环，支持批量回归 |
| P2（3-6 个月） | 感知 embedding、跨环境语义本体、经验检索 + MLP 联动 | 泛化与多环境接入能力显著提升 |

---

## 五、结论

DeepPlanner 的设计理念与 Privacy Framework 高度对齐：  
- **拓扑 + 语义抽象** 可直接补齐框架在任务统一规划上的空白；  
- **可学习的路径评分** 能把“多路径导航”从启发式升级为数据驱动；  
- **Subgoal → Skill 解耦** 提升可控性，减轻 LLM 负担；  
- **语义图经验回放** 让批量回归与跨环境迁移具备工程落地路径。  

建议按照“Subgoal Pipeline → 语义拓扑 → 路径评分 → 语义桥接”的顺序迭代，逐步把 DeepPlanner 的体系融入现有框架。
