"""
配置文件：集中管理所有配置参数
"""
import os

# DQN 超参数
BATCH_SIZE = 64                    # batch size (从32增加到64)
LR = 0.001                         # learning rate (从0.01降低到0.001，更稳定)
EPSILON_START = 0.95               # 初始探索率
EPSILON_END = 0.05                 # 最终探索率
EPSILON_DECAY = 0.995              # epsilon衰减率（每步衰减）
GAMMA = 0.95                       # reward discount (从0.9提高到0.95)
TARGET_REPLACE_ITER = 200          # target network更新频率 (从100增加到200)
MEMORY_CAPACITY = 10000            # 经验回放池容量 (从100增加到10000)
LEARN_START_SIZE = 256             # 开始训练所需的最小经验数量 (从32增加到256)
TRAIN_INTERVAL = 4                 # 每N个transition训练一次

# 网络结构参数
HIDDEN_SIZE_1 = 128                # 第一层隐藏层大小
HIDDEN_SIZE_2 = 64                 # 第二层隐藏层大小（新增）

# 文件路径
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, 'data')
MODEL_SAVE_PATH = os.path.join(DATA_DIR, 'dqn_model.pth')
TRANSITION_SAVE_PATH = os.path.join(DATA_DIR, 'transition.pkl')
REWARD_LOG_PATH = os.path.join(DATA_DIR, 'reward.log')
TRAINING_HISTORY_PATH = os.path.join(DATA_DIR, 'training_history.json')
METRICS_CSV_PATH = os.path.join(DATA_DIR, 'training_metrics.csv')

# 确保数据目录存在
os.makedirs(DATA_DIR, exist_ok=True)

# 节点配置
NODES = [
    ("222.20.98.63", 5000, "node1"),
    # ("192.168.1.116", 5000, "node2"),
    # ("192.168.1.193", 5000, "node3"),
    # ("192.168.1.199", 5000, "node4"),
]

# Pod类型资源需求配置
POD_RESOURCE_PROFILES = {
    'video': [100.0, 23.0, 11.25, 2.49, 0.0, 1.54],   # [CPU, MEM, NET_IN, NET_OUT, DISK_READ, DISK_WRITE]
    'net': [54.0, 46.2, 80.04, 71.4, 0.0, 1.58],
    'disk': [100.0, 22.96, 12.6, 2.73, 0.0, 86.26],
    'default': [0.0, 0.0, 0.0, 0.0, 0.0, 0.0]
}

# Flask配置
FLASK_HOST = "0.0.0.0"
FLASK_PORT = 30001
FLASK_DEBUG = False

# 环境配置
ENV_MAX_COUNT = 100                # 每个episode的最大步数

# 日志配置
LOG_LEVEL = "INFO"
