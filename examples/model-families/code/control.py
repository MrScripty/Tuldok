"""Learn to steer a point mass to a goal from on-policy stochastic episodes."""
import torch
from torch import nn

HORIZON = 20
TEST_SEED = 22813


class SignedMomentum(torch.optim.Optimizer):
    """Sign of the look-ahead momentum, with a slower exponential average for the next step."""
    def __init__(self, params, lr, look=0.9, decay=0.98):
        super().__init__(params, dict(lr=lr, look=look, decay=decay))

    @torch.no_grad()
    def step(self, closure=None):
        value = None
        if closure is not None:
            with torch.enable_grad():
                value = closure()
        for group in self.param_groups:
            for p in group['params']:
                g = p.grad
                if g is None:
                    continue
                state = self.state[p]
                if 'moment' not in state:
                    state['moment'] = torch.zeros_like(p)
                m = state['moment']
                direction = group['look']*m + (1-group['look'])*g
                p.add_(direction.sign(), alpha=-group['lr'])
                m.lerp_(g, 1-group['decay'])
        return value


def optimizer(net, cfg):
    return SignedMomentum(net.parameters(), cfg['lr'])


def model(cfg, base):
    return nn.Sequential(nn.Linear(2, 24), nn.Tanh(), nn.Linear(24, 3))


def starts(n, rng):
    x, v = torch.rand(2, n, generator=rng)*2-1
    return x, v*0.18


def transition(x, v, a):
    v = 0.90*v + 0.045*a
    x = x + v
    return x, v, x.square() + 0.4*v.square() + 0.002*a.square()


def loss(net, cfg, rng):
    # Score-function gradients. Only sampled actions advance the environment.
    x, v = starts(cfg['batch'], rng)
    logs, rewards, entropies = [], [], []
    for _ in range(HORIZON):
        logp = net(torch.stack([x, 5*v], 1)).log_softmax(1)
        action = torch.multinomial(logp.exp(), 1, generator=rng)
        x, v, cost = transition(x, v, action[:, 0]-1)
        logs.append(logp.gather(1, action)[:, 0])
        rewards.append(-cost)
        entropies.append(-(logp.exp()*logp).sum(1))
    returns = torch.stack(rewards).flip(0).cumsum(0).flip(0)
    advantage = returns - returns.mean(1, keepdim=True)
    return -(torch.stack(logs)*advantage + 0.001*torch.stack(entropies)).mean()


def rollout(net, initial):
    x, v = initial
    actions, costs = [], []
    for _ in range(HORIZON):
        a = torch.zeros_like(x) if net is None else net(torch.stack([x, 5*v], 1)).argmax(1)-1
        x, v, cost = transition(x, v, a)
        actions.append(a)
        costs.append(cost)
    return torch.stack(actions, 1), torch.stack(costs, 1).sum(1)
