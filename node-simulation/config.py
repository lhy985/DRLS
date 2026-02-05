from node import ResourceCapacity
NODE_CAPACITIES = {
    "node1": ResourceCapacity(cpu=16, memory=32, network_in=1000, network_out=1000, 
                            gpu_memory=16, gpu=1, latency_base=5),
    "node2": ResourceCapacity(cpu=8, memory=16, network_in=1000, network_out=1000,
                            gpu_memory=16, gpu=0, latency_base=10),
    "node3": ResourceCapacity(cpu=4, memory=8, network_in=500, network_out=500,
                            gpu_memory=16, gpu=0, latency_base=20),
    "node4": ResourceCapacity(cpu=8, memory=16, network_in=2000, network_out=2000,
                            gpu_memory=16, gpu=0, latency_base=15),
}