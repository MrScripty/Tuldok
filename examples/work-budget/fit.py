"""Small CPU-only causal attention pilot on synthetic sequences."""
import argparse
from pathlib import Path

from tuldok_log import MemoryMeter, OverheadTimer, TrainingCost, WorkMeter

overhead = OverheadTimer()
with overhead.measure('imports'):
    import torch
    from torch import nn
    from torch.nn import functional as F

WARMUP = 5


def training_cost(batch, context):
    # One forward and two backward matrix products for each projection
    # and attention product. Charge the full square despite causal masking.
    per_token = 6 * 64 * (3 * 64 + 256 + 2 * context)
    return TrainingCost('dense-matmul-v1', f'toy-v1-seed1729-b{batch}-t{context}',
                        batch * context * per_token, warmup_steps=WARMUP)


class Decoder(nn.Module):
    def __init__(self):
        super().__init__()
        self.embed = nn.Embedding(256, 64)
        self.qkv = nn.Linear(64, 3 * 64)
        self.head = nn.Sequential(nn.LayerNorm(64), nn.Linear(64, 256))

    def forward(self, tokens, memory=None):
        x = self.embed(tokens)
        q, k, v = self.qkv(x).unsqueeze(1).chunk(3, dim=-1)
        attended = F.scaled_dot_product_attention(q, k, v, is_causal=True)
        if memory is not None:
            memory.sample('attention', inputs=tokens, activations=(x, q, k, v, attended))
        return self.head(x + attended.squeeze(1))


def update(model, optimizer, tokens, precision, memory=None):
    optimizer.zero_grad(set_to_none=True)
    with torch.autocast('cpu', dtype=torch.bfloat16, enabled=precision == 'amp-bf16'):
        logits = model(tokens[:, :-1], memory)
        targets = tokens[:, 1:].reshape(-1)
        loss = F.cross_entropy(logits.flatten(0, 1), targets)
    if memory is not None:
        memory.sample('loss', inputs=tokens, activations=(logits, loss), temporary=targets)
    del targets
    loss.backward()
    if memory is not None:
        memory.sample('backward', inputs=tokens, activations=(logits, loss))
    optimizer.step()
    if memory is not None:
        memory.sample('update', inputs=tokens, activations=(logits, loss))
    return loss.detach().item()


@torch.inference_mode()
def probe(model, batch_size, offsets):
    """Fixed synthetic validation workload, independent of the training RNG."""
    model.eval()
    losses = []
    for start in range(16):
        tokens = (start + torch.arange(batch_size)[:, None] + offsets) % 256
        logits = model(tokens[:, :-1])
        losses.append(F.cross_entropy(logits.flatten(0, 1), tokens[:, 1:].reshape(-1)))
    model.train()
    return torch.stack(losses).mean().item()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('output', type=Path)
    parser.add_argument('--steps', type=int, default=160)
    parser.add_argument('--batch', type=int, default=8)
    parser.add_argument('--context', type=int, default=96)
    parser.add_argument('--precision', choices=('fp32', 'amp-bf16'), default='fp32')
    parser.add_argument('--memory', action='store_true', help='inspect the last warmup update')
    parser.add_argument('--scheduled', action='store_true', help='validate every 40 updates and save every 100')
    parser.add_argument('--count-flops', action='store_true', help='estimate dense training matrix products')
    args = parser.parse_args()
    if min(args.steps, args.batch, args.context) < 1:
        parser.error('Steps, batch size and context length must be positive.')
    with overhead.measure('setup'):
        torch.set_num_threads(1)
        torch.manual_seed(1729)
        model = Decoder()
        optimizer = torch.optim.AdamW(model.parameters(), lr=0.003)
        offsets = torch.arange(args.context + 1)

    def batch():
        starts = torch.randint(0, 256, (args.batch, 1))
        return (starts + offsets) % 256

    with overhead.measure('warmup'):
        for _ in range(WARMUP - 1):
            update(model, optimizer, batch(), args.precision)
        if args.memory:
            with MemoryMeter(model, optimizer) as memory:
                update(model, optimizer, batch(), args.precision, memory)
        else:
            update(model, optimizer, batch(), args.precision)
    args.output.mkdir(exist_ok=True)
    schedule = {'validation': 40, 'snapshot': 100} if args.scheduled else None
    meter = WorkMeter('toy-decoder', 'tokens', batch_size=args.batch, schedule=schedule,
                      training=training_cost(args.batch, args.context) if args.count_flops else None,
                      context_length=args.context, precision=args.precision)
    for index in range(1, args.steps + 1):
        with meter.step() as step:
            tokens = batch()
            step.compute(args.batch * args.context)
            loss = update(model, optimizer, tokens, args.precision)
        if schedule and meter.due('validation'):
            with meter.phase('validation') as phase:
                print('Validation probe', index, probe(model, args.batch, offsets))
                phase.retain(0)
        if schedule and meter.due('snapshot'):
            with meter.phase('snapshot') as phase:
                path = args.output / f'snapshot-{index:08d}.pt'
                with path.open('wb') as stream:
                    torch.save(model.state_dict(), stream)
                phase.retain(path.stat().st_size)
    with overhead.measure('save'):
        torch.save(model.state_dict(), args.output / 'weights.pt')
    print('Final loss', loss)
    print(meter.publish(overhead=overhead))


if __name__ == '__main__':
    main()
