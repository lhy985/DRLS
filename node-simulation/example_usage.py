"""
节点仿真系统使用示例
演示如何创建节点、调度Pod和查询资源状态
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from node_manager import NodeManager
from node import ResourceCapacity, PodResourceRequest

def main():
    # 1. 创建节点管理器
    manager = NodeManager()
    
    # 2. 添加异构节点（模拟边缘场景）
    print("=" * 60)
    print("初始化模拟集群...")
    print("=" * 60)
    
    # 高配计算节点（GPU节点）
    manager.add_node("node1", ResourceCapacity(
        cpu=16.0, memory=32.0, 
        network_in=1000.0, network_out=1000.0,
        disk_read=500.0, disk_write=500.0,
        gpu=1.0, latency_base=5.0
    ))
    
    # 中配通用节点
    manager.add_node("node2", ResourceCapacity(
        cpu=8.0, memory=16.0,
        network_in=1000.0, network_out=1000.0,
        disk_read=300.0, disk_write=300.0,
        gpu=0.0, latency_base=10.0
    ))
    
    # 低配边缘节点
    manager.add_node("node3", ResourceCapacity(
        cpu=4.0, memory=8.0,
        network_in=500.0, network_out=500.0,
        disk_read=100.0, disk_write=100.0,
        gpu=0.0, latency_base=20.0
    ))
    
    # 网络增强型节点
    manager.add_node("node4", ResourceCapacity(
        cpu=8.0, memory=16.0,
        network_in=2000.0, network_out=2000.0,
        disk_read=200.0, disk_write=200.0,
        gpu=0.0, latency_base=15.0
    ))
    
    print(f"集群节点: {manager.list_nodes()}\n")
    
    # 3. 调度不同类型的Pod
    print("=" * 60)
    print("调度Pod...")
    print("=" * 60)
    
    # GPU密集型任务
    gpu_pod = PodResourceRequest(
        cpu=4.0, memory=8.0,
        network_in=50.0, network_out=50.0,
        disk_read=5.0, disk_write=5.0,
        gpu=0.5, latency_sensitivity=30.0
    )
    node1 = manager.schedule_pod("gpu-task-1", gpu_pod, target_node="node1")
    print(f"GPU任务调度到: {node1}")
    
    # 网络密集型任务
    net_pod = PodResourceRequest(
        cpu=2.0, memory=4.0,
        network_in=400.0, network_out=400.0,
        disk_read=2.0, disk_write=2.0,
        gpu=0.0, latency_sensitivity=80.0
    )
    node4 = manager.schedule_pod("net-task-1", net_pod, target_node="node4")
    print(f"网络任务调度到: {node4}")
    
    # 计算密集型任务
    compute_pod = PodResourceRequest(
        cpu=6.0, memory=12.0,
        network_in=20.0, network_out=20.0,
        disk_read=10.0, disk_write=10.0,
        gpu=0.0, latency_sensitivity=20.0
    )
    node2 = manager.schedule_pod("compute-task-1", compute_pod)
    print(f"计算任务调度到: {node2}\n")
    
    # 4. 查询节点状态
    print("=" * 60)
    print("节点资源状态:")
    print("=" * 60)
    for node_name in manager.list_nodes():
        status = manager.get_node_status(node_name)
        metrics = manager.get_node_metrics(node_name)
        
        print(f"\n{node_name}:")
        print(f"  容量: CPU={status['capacity']['cpu']}核, MEM={status['capacity']['memory']}GB, GPU={status['capacity']['gpu']}")
        print(f"  已用: CPU={status['allocated']['cpu']:.1f}核, MEM={status['allocated']['memory']:.1f}GB, GPU={status['allocated']['gpu']}")
        print(f"  利用率: CPU={metrics['cpu_usage']:.1f}%, MEM={metrics['memory_usage']:.1f}%, GPU={metrics['gpu_usage']:.1f}%")
        print(f"  延迟: {metrics['latency']:.1f}ms")
        print(f"  运行Pod数: {status['pod_count']}")
        if status['running_pods']:
            print(f"  Pod列表: {', '.join(status['running_pods'])}")
    
    # 5. 测试资源不足的情况
    print("\n" + "=" * 60)
    print("测试资源不足场景...")
    print("=" * 60)
    
    large_pod = PodResourceRequest(
        cpu=20.0, memory=40.0,  # 超过任何节点的容量
        network_in=100.0, network_out=100.0,
        disk_read=10.0, disk_write=10.0,
        gpu=0.0, latency_sensitivity=50.0
    )
    result = manager.schedule_pod("large-pod-1", large_pod)
    if result:
        print(f"大Pod调度成功到: {result}")
    else:
        print("大Pod调度失败（资源不足）")
    
    # 6. 释放Pod
    print("\n" + "=" * 60)
    print("释放Pod...")
    print("=" * 60)
    
    manager.remove_pod("gpu-task-1")
    print("已释放 gpu-task-1")
    
    # 再次查看节点状态
    status = manager.get_node_status("node1")
    print(f"\nnode1 当前状态:")
    print(f"  运行Pod数: {status['pod_count']}")
    print(f"  CPU利用率: {manager.get_node_metrics('node1')['cpu_usage']:.1f}%")

if __name__ == "__main__":
    main()
