"""No model download: test NCCL collectives and a tiny DDP optimizer step."""
import os
from datetime import timedelta
import torch
import torch.distributed as dist
from torch.nn.parallel import DistributedDataParallel as DDP

local_rank = int(os.environ["LOCAL_RANK"])
torch.cuda.set_device(local_rank)
dist.init_process_group("nccl", timeout=timedelta(seconds=120))
try:
    rank, world = dist.get_rank(), dist.get_world_size()
    value = torch.tensor([rank + 1.0], device="cuda")
    dist.all_reduce(value)
    assert value.item() == world * (world + 1) / 2
    model = DDP(torch.nn.Linear(8, 2).cuda(), device_ids=[local_rank])
    opt = torch.optim.AdamW(model.parameters(), lr=1e-3)
    for step in range(3):
        opt.zero_grad()
        loss = model(torch.randn(4, 8, device="cuda")).square().mean()
        loss.backward()
        opt.step()
    flat = torch.cat([p.detach().flatten() for p in model.parameters()])
    reference = flat.clone()
    dist.broadcast(reference, src=0)
    assert torch.allclose(flat, reference), "DDP parameter mismatch"
    print(f"PASS rank={rank}/{world}: NCCL all_reduce and DDP optimizer", flush=True)
finally:
    dist.destroy_process_group()
