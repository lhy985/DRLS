# 节点仿真系统使用指南

## 快速开始

### 1. 安装依赖

```bash
cd node-simulation
pip install -r requirements.txt
```

### 2. 启动模拟监控服务

```bash
python simulated_monitor.py
```

服务将在 `http://localhost:5000` 启动，提供与真实 `monitor.py` 完全兼容的接口。

### 3. 配置调度器使用模拟节点

修改 `drls-scheduler/config.py`：

```python
NODES = [
    ("localhost", 5000, "node1"),  # 使用模拟服务
    ("localhost", 5000, "node2"),  # 同一服务，通过node参数区分
    ("localhost", 5000, "node3"),
    ("localhost", 5000, "node4"),
]
```

### 4. 启动调度器

```bash
cd ../drls-scheduler
python main.py
```

## 节点配置

### 默认异构节点配置

系统预定义了4种节点类型，模拟边缘异构场景：

| 节点 | CPU | 内存 | GPU | 网络 | 延迟 | 适用场景 |
|------|-----|------|-----|------|------|----------|
| node1 | 16核 | 32GB | 1块 | 1000Mbps | 5ms | 计算密集型、GPU任务 |
| node2 | 8核 | 16GB | 0 | 1000Mbps | 10ms | 通用工作负载 |
| node3 | 4核 | 8GB | 0 | 500Mbps | 20ms | 轻量级边缘节点 |
| node4 | 8核 | 16GB | 0 | 2000Mbps | 15ms | 网络密集型任务 |

### 自定义节点配置

在 `simulated_monitor.py` 的 `initialize_simulated_cluster()` 函数中修改：

```python
manager.add_node("custom-node", ResourceCapacity(
    cpu=12.0,      # CPU核心数
    memory=24.0,   # 内存(GB)
    network_in=1500.0,   # 网络接收带宽(Mbps)
    network_out=1500.0,  # 网络发送带宽(Mbps)
    disk_read=400.0,     # 磁盘读速度(MB/s)
    disk_write=400.0,    # 磁盘写速度(MB/s)
    gpu=0.5,       # GPU数量
    latency_base=8.0     # 基础延迟(ms)
))
```

## API接口

### 1. 获取节点指标

```bash
# 获取node1的指标
curl "http://localhost:5000/metrics?node=node1"

# 响应格式（与真实monitor.py一致）
{
  "cpu_usage": 25.5,
  "memory_usage": 45.2,
  "network_in": 120.5,
  "network_out": 80.3,
  "disk_read": 1024.0,
  "disk_write": 512.0,
  "gpu_usage": 0.0,
  "latency": 5.2
}
```

### 2. 健康检查

```bash
curl http://localhost:5000/health
```

### 3. 列出所有节点

```bash
curl http://localhost:5000/nodes
```

### 4. 获取节点详细状态

```bash
curl http://localhost:5000/node/node1/status
```

### 5. 手动调度Pod（测试用）

```bash
curl -X POST http://localhost:5000/schedule \
  -H "Content-Type: application/json" \
  -d '{
    "pod_name": "test-pod",
    "target_node": "node1",
    "resources": {
      "cpu": 2.0,
      "memory": 4.0,
      "gpu": 0.0
    }
  }'
```

## 编程接口

### 直接使用NodeManager

```python
from node_simulation import NodeManager, ResourceCapacity, PodResourceRequest

# 创建管理器
manager = NodeManager()

# 添加节点
manager.add_node("node1", ResourceCapacity(cpu=16, memory=32, gpu=1))

# 调度Pod
pod_req = PodResourceRequest(cpu=4.0, memory=8.0, gpu=0.5)
node_name = manager.schedule_pod("my-pod", pod_req, target_node="node1")

# 查询状态
metrics = manager.get_node_metrics("node1")
status = manager.get_node_status("node1")

# 释放Pod
manager.remove_pod("my-pod")
```

## 与真实系统的对比

| 特性 | 真实节点 | 模拟节点 |
|------|----------|----------|
| 资源消耗 | 高（需要真实硬件） | 低（纯软件模拟） |
| 扩展性 | 受硬件限制 | 可轻松扩展到100+节点 |
| 成本 | 高（云服务器费用） | 低（仅本地运行） |
| 实验速度 | 慢（真实Pod启动时间） | 快（即时生效） |
| 可控性 | 低（受真实环境影响） | 高（完全可控） |
| 真实性 | 100%真实 | 模拟（需验证） |

## 论文实验建议

### 1. 验证模拟系统有效性

- 对比相同算法在真实和模拟环境下的表现
- 验证关键指标（资源利用率、调度成功率）的一致性

### 2. 大规模实验

- 使用模拟系统扩展到50+节点
- 验证算法在大规模场景下的可扩展性

### 3. 异构性验证

- 配置不同性能的节点（高配、中配、低配）
- 验证算法能否正确识别节点差异并做出最优调度

### 4. 故障模拟

- 模拟节点故障、网络分区等场景
- 验证算法的鲁棒性

## 故障排查

### 问题1: 无法连接到模拟服务

**解决方案**：
1. 确认 `simulated_monitor.py` 正在运行
2. 检查端口5000是否被占用：`lsof -i :5000`
3. 检查防火墙设置

### 问题2: 节点指标始终为0

**解决方案**：
1. 确认节点已正确初始化：`curl http://localhost:5000/nodes`
2. 检查节点名称是否正确（区分大小写）
3. 尝试手动调度Pod测试资源变化

### 问题3: 调度器无法获取节点状态

**解决方案**：
1. 确认 `config.py` 中的节点地址配置正确
2. 检查 `getNodeState` 函数是否正确传递节点名称参数
3. 查看调度器日志中的错误信息

## 扩展功能

### 未来可添加的功能

- [ ] 节点故障模拟
- [ ] 网络延迟波动模拟
- [ ] 资源使用率波动模拟（模拟真实环境的抖动）
- [ ] Pod生命周期模拟（启动时间、运行时间）
- [ ] 性能基准测试工具

## 联系与支持

如有问题或建议，请提交Issue或Pull Request。
