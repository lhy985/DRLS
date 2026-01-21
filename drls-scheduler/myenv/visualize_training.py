"""
训练过程可视化脚本
"""
import json
import csv
import os
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from datetime import datetime
import config

# 设置中文字体（如果需要）
plt.rcParams['font.sans-serif'] = ['SimHei', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False

def load_training_history():
    """加载训练历史"""
    if os.path.exists(config.TRAINING_HISTORY_PATH):
        with open(config.TRAINING_HISTORY_PATH, 'r') as f:
            return json.load(f)
    return None

def load_metrics_csv():
    """从CSV加载指标"""
    if not os.path.exists(config.METRICS_CSV_PATH):
        return None
    
    metrics = {
        'train_count': [],
        'loss': [],
        'epsilon': [],
        'q_mean': [],
        'q_max': [],
        'timestamp': []
    }
    
    with open(config.METRICS_CSV_PATH, 'r') as f:
        reader = csv.DictReader(f)
        for row in reader:
            metrics['train_count'].append(int(row['train_count']))
            metrics['loss'].append(float(row['loss']))
            metrics['epsilon'].append(float(row['epsilon']))
            if 'q_mean' in row and row['q_mean']:
                metrics['q_mean'].append(float(row['q_mean']))
                metrics['q_max'].append(float(row['q_max']))
            metrics['timestamp'].append(row['timestamp'])
    
    return metrics

def load_reward_log():
    """加载奖励日志"""
    rewards = []
    steps = []
    
    if os.path.exists(config.REWARD_LOG_PATH):
        with open(config.REWARD_LOG_PATH, 'r') as f:
            for line in f:
                if 'Reward:' in line:
                    try:
                        parts = line.split('Reward:')
                        if len(parts) > 1:
                            reward = float(parts[1].split(',')[0].strip())
                            step_part = line.split('Step:')[1].split(',')[0].strip()
                            step = int(step_part)
                            rewards.append(reward)
                            steps.append(step)
                    except:
                        continue
    
    return steps, rewards

def plot_training_curves():
    """绘制训练曲线"""
    # 加载数据
    history = load_training_history()
    metrics = load_metrics_csv()
    reward_steps, rewards = load_reward_log()
    
    if not history and not metrics:
        print("没有找到训练数据！")
        return
    
    # 创建图表
    fig, axes = plt.subplots(2, 3, figsize=(18, 10))
    fig.suptitle('DQN训练过程监控', fontsize=16, fontweight='bold')
    
    # 1. Loss曲线
    ax1 = axes[0, 0]
    if history and history['loss']:
        train_counts = history['train_count']
        losses = history['loss']
        
        # 计算移动平均
        window = min(20, len(losses) // 10)
        if window > 1:
            losses_smooth = np.convolve(losses, np.ones(window)/window, mode='valid')
            counts_smooth = train_counts[window-1:]
            ax1.plot(counts_smooth, losses_smooth, 'b-', alpha=0.7, label='移动平均')
        
        ax1.plot(train_counts, losses, 'b-', alpha=0.3, label='原始值')
        ax1.set_xlabel('训练步数')
        ax1.set_ylabel('Loss')
        ax1.set_title('训练损失 (Loss)')
        ax1.legend()
        ax1.grid(True, alpha=0.3)
    
    # 2. Epsilon衰减曲线
    ax2 = axes[0, 1]
    if history and history['epsilon']:
        ax2.plot(history['train_count'], history['epsilon'], 'g-', linewidth=2)
        ax2.set_xlabel('训练步数')
        ax2.set_ylabel('Epsilon')
        ax2.set_title('探索率衰减')
        ax2.grid(True, alpha=0.3)
    
    # 3. 奖励曲线
    ax3 = axes[0, 2]
    if reward_steps and rewards:
        # 计算移动平均
        window = min(10, len(rewards) // 10)
        if window > 1:
            rewards_smooth = np.convolve(rewards, np.ones(window)/window, mode='valid')
            steps_smooth = reward_steps[window-1:]
            ax3.plot(steps_smooth, rewards_smooth, 'r-', linewidth=2, label='移动平均')
        
        ax3.plot(reward_steps, rewards, 'r-', alpha=0.3, label='原始值')
        ax3.set_xlabel('环境步数')
        ax3.set_ylabel('奖励 (Reward)')
        ax3.set_title('奖励变化')
        ax3.legend()
        ax3.grid(True, alpha=0.3)
    
    # 4. Q值统计
    ax4 = axes[1, 0]
    if history and history.get('q_mean'):
        ax4.plot(history['train_count'], history['q_mean'], 'c-', label='平均Q值', alpha=0.7)
        if history.get('q_max'):
            ax4.plot(history['train_count'], history['q_max'], 'm-', label='最大Q值', alpha=0.7)
        ax4.set_xlabel('训练步数')
        ax4.set_ylabel('Q值')
        ax4.set_title('Q值统计')
        ax4.legend()
        ax4.grid(True, alpha=0.3)
    
    # 5. Loss分布直方图
    ax5 = axes[1, 1]
    if history and history['loss']:
        recent_losses = history['loss'][-500:] if len(history['loss']) > 500 else history['loss']
        ax5.hist(recent_losses, bins=30, alpha=0.7, color='orange')
        ax5.axvline(np.mean(recent_losses), color='r', linestyle='--', 
                   label=f'均值: {np.mean(recent_losses):.4f}')
        ax5.set_xlabel('Loss值')
        ax5.set_ylabel('频数')
        ax5.set_title('Loss分布（最近500步）')
        ax5.legend()
        ax5.grid(True, alpha=0.3)
    
    # 6. 收敛分析
    ax6 = axes[1, 2]
    if history and len(history['loss']) >= 100:
        recent_losses = history['loss'][-100:]
        window = 20
        moving_avg = []
        moving_std = []
        
        for i in range(len(recent_losses) - window + 1):
            window_data = recent_losses[i:i+window]
            moving_avg.append(np.mean(window_data))
            moving_std.append(np.std(window_data))
        
        x = range(window-1, len(recent_losses))
        ax6.plot(x, moving_avg, 'b-', label='移动平均', linewidth=2)
        ax6.fill_between(x, 
                         [m - s for m, s in zip(moving_avg, moving_std)],
                         [m + s for m, s in zip(moving_avg, moving_std)],
                         alpha=0.3, label='±1标准差')
        ax6.set_xlabel('训练步数（最近100步）')
        ax6.set_ylabel('Loss')
        ax6.set_title('收敛分析')
        ax6.legend()
        ax6.grid(True, alpha=0.3)
    
    plt.tight_layout()
    
    # 保存图片
    output_path = os.path.join(config.DATA_DIR, 'training_curves.png')
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    print(f"图表已保存到: {output_path}")
    
    plt.show()

def print_training_summary():
    """打印训练摘要"""
    history = load_training_history()
    
    if not history or not history['loss']:
        print("没有训练数据！")
        return
    
    print("\n" + "="*60)
    print("训练摘要")
    print("="*60)
    
    total_steps = len(history['train_count'])
    print(f"总训练步数: {total_steps}")
    
    if history['loss']:
        print(f"\n损失统计:")
        print(f"  当前损失: {history['loss'][-1]:.4f}")
        print(f"  平均损失: {np.mean(history['loss']):.4f}")
        print(f"  最小损失: {np.min(history['loss']):.4f}")
        print(f"  最大损失: {np.max(history['loss']):.4f}")
        
        if len(history['loss']) >= 100:
            recent_avg = np.mean(history['loss'][-100:])
            print(f"  最近100步平均: {recent_avg:.4f}")
    
    if history['epsilon']:
        print(f"\n探索率:")
        print(f"  当前Epsilon: {history['epsilon'][-1]:.4f}")
        print(f"  初始Epsilon: {history['epsilon'][0]:.4f}")
    
    if history.get('reward'):
        rewards = history['reward']
        print(f"\n奖励统计:")
        print(f"  平均奖励: {np.mean(rewards):.4f}")
        print(f"  最大奖励: {np.max(rewards):.4f}")
        print(f"  最小奖励: {np.min(rewards):.4f}")
        
        if len(rewards) >= 100:
            recent_avg = np.mean(rewards[-100:])
            print(f"  最近100步平均: {recent_avg:.4f}")
    
    # 收敛判断
    if len(history['loss']) >= 100:
        recent_losses = history['loss'][-100:]
        first_half = np.mean(recent_losses[:50])
        second_half = np.mean(recent_losses[50:])
        change_rate = abs(first_half - second_half) / (first_half + 1e-8)
        
        print(f"\n收敛分析:")
        print(f"  损失变化率: {change_rate:.4f}")
        if change_rate < 0.01:
            print(f"  状态: 已收敛 ✓")
        else:
            print(f"  状态: 未收敛，仍在学习中...")
    
    print("="*60 + "\n")

if __name__ == '__main__':
    print_training_summary()
    plot_training_curves()