# 用户代理训练程序

## 概述

用户代理训练程序用于模拟用户不断向K8s集群调度Pod，支持三种不同的调度策略和三种Pod类型，用于训练强化学习调度算法。

## 功能特性

### Pod类型
- **video**: 视频处理Pod（高计算、高GPU、低延迟敏感）
- **net**: 网络密集型Pod（高带宽、高延迟敏感）
- **gpu**: GPU计算Pod（纯GPU任务）

### 调度策略

1. **random** (随机策略)
   - 随机选择Pod类型
   - 模拟真实场景中的随机工作负载

2. **round_robin** (轮询策略)
   - 按顺序轮询三种Pod类型
   - 确保每种Pod类型均匀分布

3. **burst** (突发策略)
   - 先集中调度一种类型，然后切换到另一种
   - 模拟突发工作负载场景

## 使用方法

### 基本用法

```bash
# 使用默认参数（随机策略，100个Pod）
python train_agent.py

# 指定调度策略和Pod数量
python train_agent.py --strategy round_robin --pods 200

# 指定调度间隔
python train_agent.py --strategy burst --pods 150 --interval 0.5

# 保存训练历史
python train_agent.py --save-history --history-file my_training.json
```

### 完整参数列表

```bash
python train_agent.py \
    --scheduler-url http://localhost:30001 \
    --strategy random \
    --pods 100 \
    --interval 1.0 \
    --save-history \
    --history-file training_history.json
```

### 参数说明

- `--scheduler-url`: DQN调度器的URL（默认: http://localhost:30001）
- `--strategy`: 调度策略，可选值: random, round_robin, burst（默认: random）
- `--pods`: 要调度的Pod总数（默认: 100）
- `--interval`: 调度间隔（秒）（默认: 1.0）
- `--save-history`: 是否保存训练历史记录
- `--history-file`: 历史记录文件名（默认: training_history.json）

## 训练流程

1. **启动DQN调度器**
   ```bash
   cd drls-scheduler
   python main.py
   ```

2. **启动模拟监控服务**（如果使用模拟节点）
   ```bash
   cd node-simulation
   python simulated_monitor.py
   ```

3. **运行训练代理**
   ```bash
   cd user-agent
   python train_agent.py --strategy random --pods 500
   ```

## 输出信息

训练过程中会显示：
- 调度进度（每10个Pod显示一次）
- 调度速率（pods/sec）
- 最终统计信息：
  - 总Pod数量
  - 按类型统计
  - 按节点统计
  - 成功率

## 训练历史记录

如果使用 `--save-history` 参数，会保存完整的训练历史，包括：
- 调度策略
- Pod调度记录（Pod名称、类型、节点、时间戳）
- 统计信息

## 示例场景

### 场景1：快速训练（随机策略）
```bash
python train_agent.py --strategy random --pods 1000 --interval 0.1
```

### 场景2：均衡训练（轮询策略）
```bash
python train_agent.py --strategy round_robin --pods 300 --interval 2.0
```

### 场景3：突发场景测试（突发策略）
```bash
python train_agent.py --strategy burst --pods 200 --interval 0.5
```

## 注意事项

1. 确保DQN调度器已启动并运行在指定端口
2. 确保模拟监控服务已启动（如果使用模拟节点）
3. 训练过程中可以随时按 Ctrl+C 中断，会显示部分统计信息
4. 建议根据实际需求调整Pod数量和调度间隔
