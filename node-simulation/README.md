# 节点仿真系统

## 概述

节点仿真系统用于模拟K8s集群节点，替代真实节点进行实验，大幅降低实验成本。系统提供与真实`monitor.py`完全兼容的HTTP接口，无需修改调度器代码即可切换使用。

## 核心组件

### 1. `node.py` - 节点仿真类

`SimulatedNode`类模拟单个K8s节点的资源状态：

- **资源容量定义**：支持设置CPU、内存、网络、磁盘、GPU等8维资源
- **资源分配**：根据Pod请求分配资源
- **资源释放**：Pod删除时自动释放资源
- **动态延迟**：根据资源使用率动态调整网络延迟
- **利用率计算**：实时计算各维资源利用率

### 2. `node_manager.py` - 节点管理器

`NodeManager`类管理集群中的所有模拟节点：

- 节点注册和管理
- Pod调度（支持指定目标节点或自动选择）
- 资源查询接口
- 状态监控

### 3. `simulated_monitor.py` - 模拟监控服务

提供与真实`monitor.py`兼容的HTTP接口：

- `/metrics` - 获取节点指标（兼容真实接口）
- `/health` - 健康检查
- `/nodes` - 列出所有节点
- `/node/<name>/status` - 获取节点详细状态
- `/schedule` - 手动调度Pod（用于测试）

## 使用方法

### 方式1：使用模拟监控服务（推荐）

1. **启动模拟监控服务**：
```bash
cd node-simulation
python simulated_monitor.py
```

2. **配置调度器使用模拟节点**：
在`drls-scheduler/config.py`中，将节点地址改为本地：
```python
NODES = [
    ("localhost", 5000, "node1"),
    ("localhost", 5000, "node2"),  # 同一服务，不同节点通过参数区分
    # ...
]
```

3. **启动调度器**：
```bash
cd drls-scheduler
python main.py
```

### 方式2：在代码中直接使用

```python
from node_simulation import NodeManager, ResourceCapacity, PodResourceRequest

# 创建节点管理器
manager = NodeManager()

# 添加异构节点
manager.add_node("node1", ResourceCapacity(
    cpu=16, memory=32, gpu=1, latency_base=5
))
manager.add_node("node2", ResourceCapacity(
    cpu=8, memory=16, gpu=0, latency_base=10
))

# 调度Pod
pod_request = PodResourceRequest(cpu=2.0, memory=4.0, gpu=0.5)
node_name = manager.schedule_pod("video-pod-1", pod_request, target_node="node1")

# 获取节点指标
metrics = manager.get_node_metrics("node1")
```

## 节点配置

### 默认异构节点配置

系统提供4种预设节点类型：

1. **node1** - 高配计算节点
   - CPU: 16核, MEM: 32GB, GPU: 1块
   - 适合：计算密集型、GPU任务

2. **node2** - 中配通用节点
   - CPU: 8核, MEM: 16GB, GPU: 0
   - 适合：通用工作负载

3. **node3** - 低配边缘节点
   - CPU: 4核, MEM: 8GB, GPU: 0
   - 适合：轻量级任务

4. **node4** - 网络增强型节点
   - CPU: 8核, MEM: 16GB, 网络带宽: 2000Mbps
   - 适合：网络密集型任务

### 自定义节点配置

在`simulated_monitor.py`的`initialize_simulated_cluster()`函数中修改，或通过环境变量配置。

## 与真实系统的差异

1. **资源消耗**：模拟节点不消耗真实资源，适合大规模实验
2. **延迟模拟**：延迟根据资源使用率动态计算，而非真实网络测量
3. **资源分配**：立即生效，无真实Pod启动时间
4. **故障模拟**：可手动设置节点故障状态（未来扩展）

## 论文实验建议

### 消融实验设计

1. **真实节点 vs 模拟节点**：
   - 对比相同调度算法在真实和模拟环境下的表现
   - 验证模拟系统的有效性

2. **异构性验证**：
   - 使用不同配置的模拟节点
   - 验证算法能否正确识别节点差异

3. **大规模实验**：
   - 模拟系统可轻松扩展到100+节点
   - 验证算法在大规模场景下的可扩展性

## 扩展功能

未来可扩展的功能：

- [ ] 节点故障模拟
- [ ] 网络分区模拟
- [ ] 资源波动模拟（模拟真实环境的资源抖动）
- [ ] 性能基准测试（与真实节点性能对比）
