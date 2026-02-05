"""
用户代理训练程序：模拟用户不断向K8s集群调度Pod
支持三种不同的调度策略和三种Pod类型
用于训练强化学习调度算法
"""
import time
import random
import requests
import logging
import argparse
from typing import List, Dict
from enum import Enum
import json

logging.basicConfig(
    level=logging.INFO,
    format='[%(asctime)s] %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger(__name__)

class PodType(Enum):
    """Pod类型枚举"""
    VIDEO = "video"
    NET = "net"
    GPU = "gpu"

class SchedulingStrategy(Enum):
    """调度策略枚举"""
    RANDOM = "random"           # 随机调度
    ROUND_ROBIN = "round_robin"  # 轮询调度
    BURST = "burst"              # 突发调度（短时间内大量请求）

class PodScheduler:
    """Pod调度器：模拟用户向K8s集群提交Pod请求"""
    
    def __init__(self, scheduler_url: str = "http://localhost:30001"):
        """
        初始化调度器
        
        Args:
            scheduler_url: DQN调度器的URL
        """
        self.scheduler_url = scheduler_url
        self.pod_counter = 0
        self.pod_history = []
        
    def schedule_pod(self, pod_type: PodType, pod_name: str = None) -> Dict:
        """
        调度一个Pod
        
        Args:
            pod_type: Pod类型
            pod_name: Pod名称（如果为None，自动生成）
            
        Returns:
            Dict: 调度结果
        """
        if pod_name is None:
            pod_name = "{}-pod-{}".format(pod_type.value, self.pod_counter)
            self.pod_counter += 1
        
        try:
            # 调用调度器的/choose接口
            response = requests.post(
                "{}/choose".format(self.scheduler_url),
                json={"podname": pod_name},
                timeout=10
            )
            response.raise_for_status()
            
            result = response.json()
            node = result if isinstance(result, str) else result.get('node', 'unknown')
            
            # 记录调度历史
            record = {
                'pod_name': pod_name,
                'pod_type': pod_type.value,
                'node': node,
                'timestamp': time.time()
            }
            self.pod_history.append(record)
            
            logger.info("[INFO] Scheduled {} to node {}".format(pod_name, node))
            return record
            
        except requests.exceptions.RequestException as e:
            logger.error("[ERROR] Failed to schedule pod {}: {}".format(pod_name, e))
            return {
                'pod_name': pod_name,
                'pod_type': pod_type.value,
                'node': None,
                'error': str(e),
                'timestamp': time.time()
            }
    
    def get_statistics(self) -> Dict:
        """获取调度统计信息"""
        if not self.pod_history:
            return {}
        
        stats = {
            'total_pods': len(self.pod_history),
            'by_type': {},
            'by_node': {},
            'success_rate': 0.0
        }
        
        success_count = 0
        for record in self.pod_history:
            pod_type = record['pod_type']
            node = record.get('node')
            
            # 按类型统计
            stats['by_type'][pod_type] = stats['by_type'].get(pod_type, 0) + 1
            
            # 按节点统计
            if node:
                stats['by_node'][node] = stats['by_node'].get(node, 0) + 1
                success_count += 1
        
        stats['success_rate'] = success_count / len(self.pod_history) if self.pod_history else 0.0
        return stats

class TrainingAgent:
    """训练代理：管理Pod调度训练过程"""
    
    def __init__(self, scheduler_url: str, strategy: SchedulingStrategy):
        """
        初始化训练代理
        
        Args:
            scheduler_url: 调度器URL
            strategy: 调度策略
        """
        self.scheduler = PodScheduler(scheduler_url)
        self.strategy = strategy
        self.pod_type_weights = {
            PodType.VIDEO: 0.4,  # 40% video pods
            PodType.NET: 0.4,     # 40% net pods
            PodType.GPU: 0.2     # 20% gpu pods
        }
        self.round_robin_index = 0
    
    def select_pod_type(self) -> PodType:
        """根据权重选择Pod类型"""
        rand = random.random()
        cumulative = 0.0
        for pod_type, weight in self.pod_type_weights.items():
            cumulative += weight
            if rand <= cumulative:
                return pod_type
        return PodType.VIDEO  # 默认返回
    
    def generate_pod_sequence(self, count: int, interval: float = 1.0) -> List[PodType]:
        """
        根据策略生成Pod序列
        
        Args:
            count: Pod数量
            interval: 调度间隔（秒）
            
        Returns:
            List[PodType]: Pod类型序列
        """
        if self.strategy == SchedulingStrategy.RANDOM:
            # 随机策略：随机选择Pod类型
            return [self.select_pod_type() for _ in range(count)]
        
        elif self.strategy == SchedulingStrategy.ROUND_ROBIN:
            # 轮询策略：按顺序轮询三种Pod类型
            types = [PodType.VIDEO, PodType.NET, PodType.GPU]
            sequence = []
            for i in range(count):
                pod_type = types[i % len(types)]
                sequence.append(pod_type)
            return sequence
        
        elif self.strategy == SchedulingStrategy.BURST:
            # 突发策略：先集中调度一种类型，然后切换到另一种
            sequence = []
            burst_size = count // 3
            types = [PodType.VIDEO, PodType.NET, PodType.GPU]
            
            for i, pod_type in enumerate(types):
                sequence.extend([pod_type] * burst_size)
            
            # 剩余的数量随机分配
            remaining = count - len(sequence)
            sequence.extend([self.select_pod_type() for _ in range(remaining)])
            
            return sequence
        
        else:
            return [self.select_pod_type() for _ in range(count)]
    
    def run_training(self, total_pods: int, interval: float = 1.0, 
                    save_history: bool = True, history_file: str = "training_history.json"):
        """
        运行训练过程
        
        Args:
            total_pods: 总Pod数量
            interval: 调度间隔（秒）
            save_history: 是否保存历史记录
            history_file: 历史记录文件名
        """
        logger.info("[INFO] Starting training with strategy: {}".format(self.strategy.value))
        logger.info("[INFO] Total pods to schedule: {}".format(total_pods))
        logger.info("[INFO] Interval: {} seconds".format(interval))
        
        # 生成Pod序列
        pod_sequence = self.generate_pod_sequence(total_pods, interval)
        
        start_time = time.time()
        
        for i, pod_type in enumerate(pod_sequence):
            # 调度Pod
            self.scheduler.schedule_pod(pod_type)
            
            # 显示进度
            if (i + 1) % 10 == 0:
                elapsed = time.time() - start_time
                rate = (i + 1) / elapsed if elapsed > 0 else 0
                logger.info("[INFO] Progress: {}/{} pods scheduled ({:.2f} pods/sec)".format(
                    i + 1, total_pods, rate))
            
            # 等待间隔
            if i < len(pod_sequence) - 1:  # 最后一个Pod不需要等待
                time.sleep(interval)
        
        elapsed_time = time.time() - start_time
        
        # 获取统计信息
        stats = self.scheduler.get_statistics()
        
        logger.info("[INFO] Training completed!")
        logger.info("[INFO] Total time: {:.2f} seconds".format(elapsed_time))
        logger.info("[INFO] Average rate: {:.2f} pods/sec".format(total_pods / elapsed_time if elapsed_time > 0 else 0))
        logger.info("[INFO] Statistics: {}".format(json.dumps(stats, indent=2)))
        
        # 保存历史记录
        if save_history:
            training_record = {
                'strategy': self.strategy.value,
                'total_pods': total_pods,
                'interval': interval,
                'elapsed_time': elapsed_time,
                'statistics': stats,
                'pod_history': self.scheduler.pod_history
            }
            
            with open(history_file, 'w') as f:
                json.dump(training_record, f, indent=2)
            
            logger.info("[INFO] Training history saved to {}".format(history_file))
        
        return stats

def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='K8s Pod调度训练代理')
    parser.add_argument('--scheduler-url', type=str, default='http://localhost:30001',
                        help='DQN调度器URL (default: http://localhost:30001)')
    parser.add_argument('--strategy', type=str, default='random',
                        choices=['random', 'round_robin', 'burst'],
                        help='调度策略 (default: random)')
    parser.add_argument('--pods', type=int, default=100,
                        help='要调度的Pod总数 (default: 100)')
    parser.add_argument('--interval', type=float, default=1.0,
                        help='调度间隔（秒）(default: 1.0)')
    parser.add_argument('--save-history', action='store_true',
                        help='保存训练历史记录')
    parser.add_argument('--history-file', type=str, default='training_history.json',
                        help='历史记录文件名 (default: training_history.json)')
    
    args = parser.parse_args()
    
    # 创建训练代理
    strategy = SchedulingStrategy(args.strategy)
    agent = TrainingAgent(args.scheduler_url, strategy)
    
    # 运行训练
    try:
        agent.run_training(
            total_pods=args.pods,
            interval=args.interval,
            save_history=args.save_history,
            history_file=args.history_file
        )
    except KeyboardInterrupt:
        logger.info("[INFO] Training interrupted by user")
        stats = agent.scheduler.get_statistics()
        logger.info("[INFO] Partial statistics: {}".format(json.dumps(stats, indent=2)))
    except Exception as e:
        logger.error("[ERROR] Training failed: {}".format(e))
        raise

if __name__ == "__main__":
    main()
