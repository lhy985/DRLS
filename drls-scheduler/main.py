from flask import Flask, request
import socket
import pickle
import threading
import os

import torch
import torch.nn as nn
import torch.nn.functional as F
import numpy as np
import gymnasium as gym
from myenv.k8s_env import K8sEnv

# 添加线程锁保护共享资源
pod_action = {}
pod_action_lock = threading.Lock()

app = Flask(__name__)

node1 = ("222.20.98.63", 5000)
# node2 = ("192.168.1.116", 5000)
# node3 = ("192.168.1.193", 5000)
# node4 = ("192.168.1.199", 5000)

sock2Node1 = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
sock2Node1.connect(node1)
print("[INFO] Connect to Node1 at {}".format(sock2Node1.getpeername()))

# sock2Node2 = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
# sock2Node2.connect(node2)
# print("[INFO] Connect to Node2 at {}".format(sock2Node2.getpeername()))

# sock2Node3 = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
# sock2Node3.connect(node3)
# print("[INFO] Connect to Node3 at {}".format(sock2Node3.getpeername()))

# sock2Node4 = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
# sock2Node4.connect(node4)
# print("[INFO] Connect to Node4 at {}".format(sock2Node4.getpeername()))

# hyper parameters
BATCH_SIZE = 32                                 # batch size
LR = 0.01                                       # learning rate
EPSILON = 0.9                                   # greedy policy
GAMMA = 0.9                                     # reward discount
TARGET_REPLACE_ITER = 100                       # update frequency
MEMORY_CAPACITY = 100                          # capacity of memory pool
LEARN_START_SIZE = 32                          # 开始训练所需的最小经验数量
MODEL_SAVE_PATH = '../data/dqn_model.pth'      # 模型保存路径
TRAIN_INTERVAL = 5                             # 每N个transition训练一次

env = K8sEnv()
N_ACTIONS = env.action_space.n
N_STATES = env.observation_space.shape[0]
# env.setsocks(sock2Node1, sock2Node2, sock2Node3, sock2Node4)

class Net(nn.Module):
    def __init__(self):
        super(Net, self).__init__()

        self.fc1 = nn.Linear(N_STATES, 50)
        self.fc1.weight.data.normal_(0, 0.1)
        self.out = nn.Linear(50, N_ACTIONS)
        self.out.weight.data.normal_(0, 0.1)

    def forward(self, x):
        x = F.relu(self.fc1(x))
        actions_value = self.out(x)
        return actions_value

class DQN(object):
    def __init__(self):
        self.eval_net, self.target_net = Net(), Net()
        self.learn_step_counter = 0
        self.memory_counter = 0
        self.memory = np.zeros((MEMORY_CAPACITY, N_STATES * 2 + 2))
        # 使用Adam优化器更新评估网络参数，学习率为0.01
        self.optimizer = torch.optim.Adam(self.eval_net.parameters(), lr=LR)
        # 使用均方误差作为损失函数
        self.loss_func = nn.MSELoss()
        self.train_count = 0  # 训练次数计数器
        
        # 尝试加载已保存的模型
        self.load_model()

    def choose_action(self, x):
        x = torch.unsqueeze(torch.FloatTensor(x), 0)
        if np.random.uniform() < EPSILON:
            actions_value = self.eval_net.forward(x)
            # 90%概率选择最优动作（利用）
            action = torch.max(actions_value, 1)[1].data.numpy()
            action = action[0]
        else:
            action = np.random.randint(0, N_ACTIONS)
            # 10%概率随机选择动作（探索）
        return action

    def store_transition(self, s, a, r, s_):
        # 将状态、动作、奖励、下一状态水平拼接成一条经验
        transition = np.hstack((s, [a, r], s_))
        index = self.memory_counter % MEMORY_CAPACITY
        self.memory[index, :] = transition
        self.memory_counter += 1

    def learn(self):
        """训练DQN模型"""
        # 更新target network
        if self.learn_step_counter % TARGET_REPLACE_ITER == 0:
            self.target_net.load_state_dict(self.eval_net.state_dict())
            print('[INFO] Target network updated at step {}'.format(self.learn_step_counter))
        
        self.learn_step_counter += 1

        # 获取当前有效的经验数量
        valid_memory_size = min(self.memory_counter, MEMORY_CAPACITY)
        
        # 如果经验不足，不进行训练
        if valid_memory_size < BATCH_SIZE:
            print('[WARNING] Not enough experience for training. Current: {}, Required: {}'.format(
                valid_memory_size, BATCH_SIZE))
            return

        # 从有效经验中随机采样
        sample_index = np.random.choice(valid_memory_size, BATCH_SIZE)
        b_memory = self.memory[sample_index, :]
        b_s = torch.FloatTensor(b_memory[:, :N_STATES])
        b_a = torch.LongTensor(b_memory[:, N_STATES:N_STATES+1].astype(int))
        b_r = torch.FloatTensor(b_memory[:, N_STATES+1:N_STATES+2])
        b_s_ = torch.FloatTensor(b_memory[:, -N_STATES:])

        # 计算Q值
        q_eval = self.eval_net(b_s).gather(1, b_a)
        q_next = self.target_net(b_s_).detach()
        q_target = b_r + GAMMA * q_next.max(1)[0].view(BATCH_SIZE, 1)
        
        # 计算损失并反向传播
        loss = self.loss_func(q_eval, q_target)
        self.optimizer.zero_grad()
        loss.backward()
        self.optimizer.step()
        
        self.train_count += 1
        
        # 每训练一定次数打印日志
        if self.train_count % 10 == 0:
            print('[INFO] Training step: {}, Loss: {:.4f}, Memory size: {}'.format(
                self.train_count, loss.item(), valid_memory_size))
        
        # 定期保存模型
        if self.train_count % 50 == 0:
            self.save_model()

    def save_model(self):
        """保存模型"""
        try:
            torch.save({
                'eval_net': self.eval_net.state_dict(),
                'target_net': self.target_net.state_dict(),
                'learn_step_counter': self.learn_step_counter,
                'memory_counter': self.memory_counter,
                'memory': self.memory,
                'train_count': self.train_count
            }, MODEL_SAVE_PATH)
            print('[INFO] Model saved to {}'.format(MODEL_SAVE_PATH))
        except Exception as e:
            print('[ERROR] Failed to save model: {}'.format(e))

    def load_model(self):
        """加载模型"""
        if os.path.exists(MODEL_SAVE_PATH):
            try:
                checkpoint = torch.load(MODEL_SAVE_PATH)
                self.eval_net.load_state_dict(checkpoint['eval_net'])
                self.target_net.load_state_dict(checkpoint['target_net'])
                self.learn_step_counter = checkpoint.get('learn_step_counter', 0)
                self.memory_counter = checkpoint.get('memory_counter', 0)
                self.memory = checkpoint.get('memory', self.memory)
                self.train_count = checkpoint.get('train_count', 0)
                print('[INFO] Model loaded from {}'.format(MODEL_SAVE_PATH))
            except Exception as e:
                print('[ERROR] Failed to load model: {}'.format(e))
        else:
            print('[INFO] No saved model found, starting from scratch')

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
    s_, r, done, info = env.step(action)

    # 存储经验
    dqn.store_transition(state, action, r, s_)

    # 如果经验池有足够数据，进行训练
    if dqn.memory_counter >= LEARN_START_SIZE:
        # 每TRAIN_INTERVAL个transition训练一次
        if dqn.memory_counter % TRAIN_INTERVAL == 0:
            dqn.learn()
    else:
        print('[INFO] Collecting experience: {}/{}'.format(dqn.memory_counter, LEARN_START_SIZE))

    if env.count == 100:
        with pod_action_lock:
            pod_action.clear()
        env.reset()

    # 定期保存经验数据（可选）
    if dqn.memory_counter > 0 and dqn.memory_counter % 100 == 0:
        try:
            with open('transition.pkl', 'wb') as t_file:
                pickle.dump(dqn.memory, t_file)
        except Exception as e:
            print('[ERROR] Failed to save transition: {}'.format(e))


@app.route('/choose', methods = ['POST'])
def choose():
    podname = request.form.get("podname")
    print('[INFO] Get pod: {}'.format(podname))

    # 使用锁保护共享资源
    with pod_action_lock:
        if podname in pod_action:
            print('[INFO] This pod has been scheduled, action: {}'.format(pod_action[podname]))
            return pod_action[podname]

    s = env.state

    if podname.find('video') != -1:
        s_pod = [100.0, 23.0, 11.25, 2.49, 0.0, 1.54]
    elif podname.find('net') != -1:
        s_pod = [54.0, 46.2, 80.04, 71.4, 0.0, 1.58]
    elif podname.find('disk') != -1:
        s_pod = [100.0, 22.96, 12.6, 2.73, 0.0, 86.26]
    else:
        s_pod = [0.0, 0.0, 0.0, 0.0, 0.0, 0.0]

    if len(s) == 24:
        s = s + s_pod
    else:
        s[-6:] = s_pod

    action = ""
    a = dqn.choose_action(s)
    if a == 0:
        action = "node1"
    elif a == 1:
        action = "node2"
    elif a == 2:
        action = "node3"
    else:
        action = "node4"

    with pod_action_lock:
        pod_action[podname] = action

    thread = StepThread(makeStep, dqn, env, s, a)
    thread.start()

    print('[INFO] Action for Pod {} is: {}'.format(podname, action))
    return action

if __name__ == "__main__":

    dqn = DQN()

    s = env.reset()

    print("[INFO] Environment initialize...")
    print("[INFO] DQN will start training after collecting {} experiences".format(LEARN_START_SIZE))

    app.run(debug = False, host = "0.0.0.0", port=12345)