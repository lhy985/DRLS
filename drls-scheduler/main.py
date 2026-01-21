from flask import Flask, request, jsonify
import socket
import pickle
import threading
import os
import logging
import json
import csv
from datetime import datetime

import torch
import torch.nn as nn
import torch.nn.functional as F
import numpy as np
import gymnasium as gym
from myenv.k8s_env import K8sEnv
import config

# 配置日志
logging.basicConfig(
    level=getattr(logging, config.LOG_LEVEL),
    format='[%(asctime)s] %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger(__name__)

# 添加线程锁保护共享资源
pod_action = {}
pod_action_lock = threading.Lock()

app = Flask(__name__)

# 从配置文件加载节点信息
active_nodes = []
node_addresses = []

for node_config in config.NODES:
    try:
        host, port, node_name = node_config
        # 测试HTTP连接是否可用
        import requests
        url = "http://{}:{}/health".format(host, port)
        response = requests.get(url, timeout=5)
        if response.status_code == 200:
            node_addresses.append((host, port))
            active_nodes.append(node_name)
            logger.info("[INFO] 节点 {}:{} ({}) HTTP连接正常".format(host, port, node_name))
        else:
            logger.warning("[WARNING] 节点 {}:{} ({}) HTTP健康检查失败，状态码: {}".format(
                host, port, node_name, response.status_code))
    except requests.exceptions.RequestException as e:
        logger.error("[ERROR] 无法连接到节点 {}:{} - HTTP请求失败: {}".format(
            node_config[0], node_config[1], e))
    except Exception as e:
        logger.error("[ERROR] 节点配置错误 {}:{} - {}".format(node_config[0], node_config[1], e))

if not node_addresses:
    logger.warning("[WARNING] 没有可用的节点连接！")

env = K8sEnv(max_count=config.ENV_MAX_COUNT)
N_ACTIONS = env.action_space.n
N_STATES = env.observation_space.shape[0]

# 设置节点地址（支持动态节点数）
if hasattr(env, 'set_node_addresses') and node_addresses:
    env.set_node_addresses(*node_addresses)
elif hasattr(env, 'setsocks') and node_addresses:
    # 兼容旧接口：创建临时socket用于获取地址信息
    # 注意：实际通信仍使用HTTP
    temp_socks = []
    for addr in node_addresses:
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(1)
            sock.connect(addr)
            temp_socks.append(sock)
        except:
            pass
    if temp_socks:
        env.setsocks(*temp_socks)
        # 关闭临时socket
        for sock in temp_socks:
            try:
                sock.close()
            except:
                pass

class Net(nn.Module):
    """改进的DQN网络结构：增加隐藏层深度"""
    def __init__(self, n_states, n_actions, hidden_size_1, hidden_size_2):
        super(Net, self).__init__()
        
        # 使用两层隐藏层，提高网络表达能力
        self.fc1 = nn.Linear(n_states, hidden_size_1)
        self.fc2 = nn.Linear(hidden_size_1, hidden_size_2)
        self.out = nn.Linear(hidden_size_2, n_actions)
        
        # 使用Xavier初始化替代正态分布初始化
        nn.init.xavier_uniform_(self.fc1.weight)
        nn.init.xavier_uniform_(self.fc2.weight)
        nn.init.xavier_uniform_(self.out.weight)
        
        # 初始化偏置为0
        nn.init.constant_(self.fc1.bias, 0)
        nn.init.constant_(self.fc2.bias, 0)
        nn.init.constant_(self.out.bias, 0)

    def forward(self, x):
        x = F.relu(self.fc1(x))
        x = F.relu(self.fc2(x))
        actions_value = self.out(x)
        return actions_value

class DQN(object):
    def __init__(self):
        self.eval_net = Net(N_STATES, N_ACTIONS, config.HIDDEN_SIZE_1, config.HIDDEN_SIZE_2)
        self.target_net = Net(N_STATES, N_ACTIONS, config.HIDDEN_SIZE_1, config.HIDDEN_SIZE_2)
        self.learn_step_counter = 0
        self.memory_counter = 0
        self.memory = np.zeros((config.MEMORY_CAPACITY, N_STATES * 2 + 2))
        # 使用Adam优化器，学习率从配置文件读取
        self.optimizer = torch.optim.Adam(self.eval_net.parameters(), lr=config.LR)
        # 使用Smooth L1 Loss替代MSE，对异常值更鲁棒
        self.loss_func = nn.SmoothL1Loss()
        self.train_count = 0
        self.epsilon = config.EPSILON_START  # 当前epsilon值
        
        # 尝试加载已保存的模型
        self.load_model()

        # 训练历史记录
        self.training_history = {
            'loss': [],
            'reward': [],
            'epsilon': [],
            'q_mean': [],
            'q_max': [],
            'train_count': [],
            'timestamp': []
        }
        
        # 加载历史记录
        self.load_training_history()
        
        # 收敛判断相关
        self.convergence_window = 100  # 用于判断收敛的窗口大小
        self.convergence_threshold = 0.01  # 损失变化阈值

    def record_training_metrics(self, loss, q_eval=None):
        """记录训练指标"""
        metrics = {
            'train_count': self.train_count,
            'loss': float(loss.item()),
            'epsilon': float(self.epsilon),
            'memory_size': min(self.memory_counter, config.MEMORY_CAPACITY),
            'timestamp': datetime.now().isoformat()
        }
        
        if q_eval is not None:
            metrics['q_mean'] = float(q_eval.mean().item())
            metrics['q_max'] = float(q_eval.max().item())
        
        # 添加到历史记录
        self.training_history['loss'].append(metrics['loss'])
        self.training_history['epsilon'].append(metrics['epsilon'])
        self.training_history['train_count'].append(metrics['train_count'])
        self.training_history['timestamp'].append(metrics['timestamp'])
        
        if 'q_mean' in metrics:
            self.training_history['q_mean'].append(metrics['q_mean'])
            self.training_history['q_max'].append(metrics['q_max'])
        
        # 保存到CSV（追加模式）
        self.save_metrics_to_csv(metrics)
        
        # 每10次训练保存一次完整历史（JSON）
        if self.train_count % 10 == 0:
            self.save_training_history()

    def record_reward(self, reward):
        """记录奖励"""
        self.training_history['reward'].append(float(reward))
    
    def save_metrics_to_csv(self, metrics):
        """保存指标到CSV文件"""
        csv_file = config.METRICS_CSV_PATH
        file_exists = os.path.exists(csv_file)
        
        try:
            with open(csv_file, 'a', newline='') as f:
                writer = csv.DictWriter(f, fieldnames=metrics.keys())
                if not file_exists:
                    writer.writeheader()
                writer.writerow(metrics)
        except Exception as e:
            logger.error('[ERROR] Failed to save metrics to CSV: {}'.format(e))
    
    def save_training_history(self):
        """保存训练历史到JSON"""
        try:
            with open(config.TRAINING_HISTORY_PATH, 'w') as f:
                json.dump(self.training_history, f, indent=2)
        except Exception as e:
            logger.error('[ERROR] Failed to save training history: {}'.format(e))
    
    def load_training_history(self):
        """加载训练历史"""
        if os.path.exists(config.TRAINING_HISTORY_PATH):
            try:
                with open(config.TRAINING_HISTORY_PATH, 'r') as f:
                    self.training_history = json.load(f)
                logger.info('[INFO] Loaded training history with {} records'.format(
                    len(self.training_history['train_count'])))
            except Exception as e:
                logger.warning('[WARNING] Failed to load training history: {}'.format(e))
    
    def check_convergence(self):
        """检查模型是否收敛"""
        if len(self.training_history['loss']) < self.convergence_window:
            return False, "Not enough data"
        
        # 获取最近N个loss值
        recent_losses = self.training_history['loss'][-self.convergence_window:]
        
        # 计算loss的均值和标准差
        mean_loss = np.mean(recent_losses)
        std_loss = np.std(recent_losses)
        
        # 计算loss的变化率（最近一半 vs 前一半）
        first_half = recent_losses[:self.convergence_window//2]
        second_half = recent_losses[self.convergence_window//2:]
        
        mean_first = np.mean(first_half)
        mean_second = np.mean(second_half)
        
        # 如果loss变化很小，认为收敛
        loss_change = abs(mean_first - mean_second) / (mean_first + 1e-8)
        
        is_converged = loss_change < self.convergence_threshold and std_loss < mean_loss * 0.1
        
        info = {
            'is_converged': is_converged,
            'mean_loss': float(mean_loss),
            'std_loss': float(std_loss),
            'loss_change': float(loss_change),
            'recent_window': self.convergence_window
        }
        
        return is_converged, info

    def get_training_stats(self):
        """获取训练统计信息"""
        if not self.training_history['loss']:
            return {}
        
        recent_rewards = self.training_history['reward'][-100:] if self.training_history['reward'] else []
        
        stats = {
            'total_train_steps': self.train_count,
            'total_experiences': self.memory_counter,
            'current_epsilon': float(self.epsilon),
            'avg_loss_recent': float(np.mean(self.training_history['loss'][-100:])) if self.training_history['loss'] else 0,
            'avg_reward_recent': float(np.mean(recent_rewards)) if recent_rewards else 0,
            'best_reward': float(max(recent_rewards)) if recent_rewards else 0,
        }
        
        # 收敛状态
        is_converged, conv_info = self.check_convergence()
        stats['convergence'] = conv_info
        
        return stats

    def choose_action(self, x, training=True):
        """选择动作，支持epsilon衰减"""
        x = torch.unsqueeze(torch.FloatTensor(x), 0)
        
        # 在训练模式下使用epsilon-greedy策略，推理模式下直接选择最优动作
        if training and np.random.uniform() < self.epsilon:
            actions_value = self.eval_net.forward(x)
            action = torch.max(actions_value, 1)[1].data.numpy()[0]
        else:
            if training:
                action = np.random.randint(0, N_ACTIONS)
            else:
                # 推理模式：选择最优动作
                actions_value = self.eval_net.forward(x)
                action = torch.max(actions_value, 1)[1].data.numpy()[0]
        
        return action
    
    def update_epsilon(self):
        """更新epsilon值（衰减策略）"""
        self.epsilon = max(config.EPSILON_END, self.epsilon * config.EPSILON_DECAY)

    def store_transition(self, s, a, r, s_):
        """存储经验到回放池"""
        transition = np.hstack((s, [a, r], s_))
        index = self.memory_counter % config.MEMORY_CAPACITY
        self.memory[index, :] = transition
        self.memory_counter += 1

    def learn(self):
        """训练DQN模型"""
        # 更新target network
        if self.learn_step_counter % config.TARGET_REPLACE_ITER == 0:
            self.target_net.load_state_dict(self.eval_net.state_dict())
            logger.info('[INFO] Target network updated at step {}'.format(self.learn_step_counter))
        
        self.learn_step_counter += 1

        # 获取当前有效的经验数量
        valid_memory_size = min(self.memory_counter, config.MEMORY_CAPACITY)
        
        # 如果经验不足，不进行训练
        if valid_memory_size < config.BATCH_SIZE:
            logger.warning('[WARNING] Not enough experience for training. Current: {}, Required: {}'.format(
                valid_memory_size, config.BATCH_SIZE))
            return

        # 从有效经验中随机采样
        sample_index = np.random.choice(valid_memory_size, config.BATCH_SIZE, replace=False)
        b_memory = self.memory[sample_index, :]
        b_s = torch.FloatTensor(b_memory[:, :N_STATES])
        b_a = torch.LongTensor(b_memory[:, N_STATES:N_STATES+1].astype(int))
        b_r = torch.FloatTensor(b_memory[:, N_STATES+1:N_STATES+2])
        b_s_ = torch.FloatTensor(b_memory[:, -N_STATES:])

        # 计算Q值（Double DQN改进：使用eval_net选择动作，target_net评估价值）
        q_eval = self.eval_net(b_s).gather(1, b_a)
        
        # Double DQN: 使用eval_net选择最优动作，target_net评估Q值
        eval_act_next = self.eval_net(b_s_).detach().max(1)[1].view(config.BATCH_SIZE, 1)
        q_next = self.target_net(b_s_).detach().gather(1, eval_act_next)
        q_target = b_r + config.GAMMA * q_next
        
        # 计算损失并反向传播
        loss = self.loss_func(q_eval, q_target)
        self.optimizer.zero_grad()
        
        # 梯度裁剪，防止梯度爆炸
        loss.backward()
        torch.nn.utils.clip_grad_norm_(self.eval_net.parameters(), max_norm=1.0)
        
        self.optimizer.step()
        
        # 更新epsilon
        self.update_epsilon()
        
        self.train_count += 1
        
        # 记录训练指标
        self.record_training_metrics(loss, q_eval)

        # 每训练一定次数打印日志
        if self.train_count % 10 == 0:
            stats = self.get_training_stats()
            logger.info('[INFO] Training step: {}, Loss: {:.4f}, Epsilon: {:.4f}, Avg Loss (recent): {:.4f}, Convergence: {}'.format(
                self.train_count, loss.item(), self.epsilon, 
                stats.get('avg_loss_recent', 0),
                stats.get('convergence', {}).get('is_converged', False)))
        
        # 定期保存模型
        if self.train_count % 50 == 0:
            self.save_model()
            self.save_training_history()  # 保存完整历史

    def save_model(self):
        """保存模型"""
        try:
            torch.save({
                'eval_net': self.eval_net.state_dict(),
                'target_net': self.target_net.state_dict(),
                'learn_step_counter': self.learn_step_counter,
                'memory_counter': self.memory_counter,
                'memory': self.memory,
                'train_count': self.train_count,
                'epsilon': self.epsilon
            }, config.MODEL_SAVE_PATH)
            logger.info('[INFO] Model saved to {}'.format(config.MODEL_SAVE_PATH))
        except Exception as e:
            logger.error('[ERROR] Failed to save model: {}'.format(e))

    def load_model(self):
        """加载模型"""
        if os.path.exists(config.MODEL_SAVE_PATH):
            try:
                checkpoint = torch.load(config.MODEL_SAVE_PATH, map_location='cpu')
                self.eval_net.load_state_dict(checkpoint['eval_net'])
                self.target_net.load_state_dict(checkpoint['target_net'])
                self.learn_step_counter = checkpoint.get('learn_step_counter', 0)
                self.memory_counter = checkpoint.get('memory_counter', 0)
                self.memory = checkpoint.get('memory', self.memory)
                self.train_count = checkpoint.get('train_count', 0)
                self.epsilon = checkpoint.get('epsilon', config.EPSILON_START)
                logger.info('[INFO] Model loaded from {}'.format(config.MODEL_SAVE_PATH))
            except Exception as e:
                logger.error('[ERROR] Failed to load model: {}'.format(e))
        else:
            logger.info('[INFO] No saved model found, starting from scratch')

class StepThread(threading.Thread):
    def __init__(self, func, dqn, env, state, action):
        threading.Thread.__init__(self)
        self.func = func
        self.dqn = dqn
        self.env = env
        self.state = state
        self.action = action

    def run(self):
        print('[INFO] Start the Step thread...')
        self.func(self.dqn, self.env, self.state, self.action)
        print('[INFO] Exit the Step thread!')

def makeStep(dqn, env, state, action):
    """执行一步并训练模型"""
    try:
        s_, r, done, info = env.step(action)

        # 存储经验
        dqn.store_transition(state, action, r, s_)

        # 记录奖励到训练历史
        dqn.record_reward(r)

        # 如果经验池有足够数据，进行训练
        if dqn.memory_counter >= config.LEARN_START_SIZE:
            # 每TRAIN_INTERVAL个transition训练一次
            if dqn.memory_counter % config.TRAIN_INTERVAL == 0:
                dqn.learn()
        else:
            logger.info('[INFO] Collecting experience: {}/{}'.format(dqn.memory_counter, config.LEARN_START_SIZE))

        if env.count >= config.ENV_MAX_COUNT:
            with pod_action_lock:
                pod_action.clear()
            env.reset()

        # 定期保存经验数据（可选）
        if dqn.memory_counter > 0 and dqn.memory_counter % 1000 == 0:
            try:
                with open(config.TRANSITION_SAVE_PATH, 'wb') as t_file:
                    pickle.dump(dqn.memory, t_file)
                logger.info('[INFO] Transition data saved')
            except Exception as e:
                logger.error('[ERROR] Failed to save transition: {}'.format(e))
    except Exception as e:
        logger.error('[ERROR] Error in makeStep: {}'.format(e))


@app.route('/choose', methods=['POST'])
def choose():
    """选择节点进行Pod调度"""
    try:
        podname = request.form.get("podname")
        if not podname:
            return jsonify({'error': 'podname is required'}), 400
        
        logger.info('[INFO] Get pod: {}'.format(podname))

        # 使用锁保护共享资源
        with pod_action_lock:
            if podname in pod_action:
                logger.info('[INFO] This pod has been scheduled, action: {}'.format(pod_action[podname]))
                return pod_action[podname]

        s = env.state.copy() if hasattr(env.state, 'copy') else list(env.state)

        # 从配置文件获取Pod资源需求
        s_pod = config.POD_RESOURCE_PROFILES['default']
        for pod_type, profile in config.POD_RESOURCE_PROFILES.items():
            if pod_type != 'default' and pod_type in podname.lower():
                s_pod = profile
                break

        # 构建完整状态向量（节点状态 + Pod资源需求）
        if len(s) == 24:
            s = s + s_pod
        else:
            s = list(s)
            s[-6:] = s_pod

        # 选择动作
        a = dqn.choose_action(s, training=True)
        
        # 将动作映射到节点名
        if a < len(active_nodes):
            action = active_nodes[a]
        else:
            # 如果动作索引超出范围，默认选择第一个可用节点
            action = active_nodes[0] if active_nodes else "node1"
            logger.warning('[WARNING] Action {} out of range, using default: {}'.format(a, action))

        with pod_action_lock:
            pod_action[podname] = action

        # 异步执行step和训练
        thread = StepThread(makeStep, dqn, env, s, a)
        thread.daemon = True
        thread.start()

        logger.info('[INFO] Action for Pod {} is: {}'.format(podname, action))
        return action
    except Exception as e:
        logger.error('[ERROR] Error in choose endpoint: {}'.format(e))
        return jsonify({'error': str(e)}), 500

@app.route('/health', methods=['GET'])
def health():
    """健康检查接口"""
    return jsonify({
        'status': 'healthy',
        'memory_counter': dqn.memory_counter,
        'train_count': dqn.train_count,
        'epsilon': dqn.epsilon,
        'active_nodes': len(active_nodes)
    })

@app.route('/status', methods=['GET'])
def status():
    """获取DQN状态信息"""
    return jsonify({
        'memory_size': min(dqn.memory_counter, config.MEMORY_CAPACITY),
        'memory_capacity': config.MEMORY_CAPACITY,
        'train_count': dqn.train_count,
        'epsilon': dqn.epsilon,
        'learn_step_counter': dqn.learn_step_counter,
        'active_nodes': active_nodes
    })

@app.route('/training_stats', methods=['GET'])
def training_stats():
    """获取训练统计信息"""
    try:
        stats = dqn.get_training_stats()
        return jsonify(stats)
    except Exception as e:
        logger.error('[ERROR] Error getting training stats: {}'.format(e))
        return jsonify({'error': str(e)}), 500

@app.route('/convergence', methods=['GET'])
def convergence():
    """检查模型收敛状态"""
    try:
        is_converged, info = dqn.check_convergence()
        return jsonify({
            'converged': is_converged,
            'info': info
        })
    except Exception as e:
        logger.error('[ERROR] Error checking convergence: {}'.format(e))
        return jsonify({'error': str(e)}), 500
if __name__ == "__main__":
    try:
        dqn = DQN()

        s = env.reset()

        logger.info("[INFO] Environment initialize...")
        logger.info("[INFO] DQN will start training after collecting {} experiences".format(config.LEARN_START_SIZE))
        logger.info("[INFO] Active nodes: {}".format(active_nodes))
        logger.info("[INFO] Starting Flask server on {}:{}".format(config.FLASK_HOST, config.FLASK_PORT))

        app.run(debug=config.FLASK_DEBUG, host=config.FLASK_HOST, port=config.FLASK_PORT)
    except KeyboardInterrupt:
        logger.info("[INFO] Shutting down...")
    except Exception as e:
        logger.error("[ERROR] Fatal error: {}".format(e))
    finally:
        # HTTP连接由requests库自动管理，无需手动关闭
        logger.info("[INFO] Cleanup completed")