# 节点仿真系统快速开始指南

## 概述

节点仿真系统完全替代真实K8s节点，大幅降低实验成本。系统提供与真实`monitor.py`完全兼容的HTTP接口，**无需修改调度器代码**即可切换使用。

## 三步快速开始

### 步骤1: 启动模拟监控服务

```bash
cd node-simulation
pip install -r requirements.txt
python simulated_monitor.py
```

服务将在 `http://localhost:5000` 启动。

### 步骤2: 配置调度器使用模拟节点

编辑 `drls-scheduler/config.py`：

```python
NODES = [
    ("localhost", 5000, "node1"),  # 改为本地模拟服务
    ("localhost", 5000, "node2"),
    ("localhost", 5000, "node3"),
    ("localhost", 5000, "node4"),
]
```

### 步骤3: 启动调度器

```bash
cd ../drls-scheduler
python main.py
```

## 核心特性

### ✅ 完全兼容
- HTTP接口与真实`monitor.py`完全一致
- 返回8维指标：CPU, MEM, NET_IN, NET_OUT, DISK_READ, DISK_WRITE, GPU, LATENCY
- 支持通过URL参数`?node=node1`区分不同节点

### ✅ 异构节点支持
- 预定义4种节点类型（高配、中配、低配、网络型）
- 支持自定义节点配置
- 模拟真实的资源容量差异

### ✅ 资源管理
- 自动跟踪资源分配和释放
- 支持Pod调度和资源消耗
- 动态计算资源利用率

### ✅ 成本优势
- **零硬件成本**：无需真实K8s集群
- **快速实验**：资源变化即时生效
- **可扩展**：轻松扩展到100+节点

## 测试验证

运行示例代码验证系统：

```bash
cd node-simulation
python example_usage.py
```

## 论文实验优势

1. **大规模实验**：可轻松扩展到50+节点，验证算法可扩展性
2. **异构场景**：精确控制节点性能差异，验证异构匹配算法
3. **成本控制**：无需租用云服务器，大幅降低实验成本
4. **快速迭代**：修改配置后立即生效，加快实验进度

## 注意事项

1. **模拟精度**：模拟系统简化了真实环境的复杂性，论文中应说明模拟假设
2. **验证实验**：建议先用真实节点验证算法有效性，再用模拟系统进行大规模实验
3. **延迟模拟**：延迟根据资源使用率动态计算，非真实网络测量

## 下一步

- 查看 `README.md` 了解详细功能
- 查看 `USAGE_GUIDE.md` 了解高级用法
- 运行 `example_usage.py` 查看使用示例
