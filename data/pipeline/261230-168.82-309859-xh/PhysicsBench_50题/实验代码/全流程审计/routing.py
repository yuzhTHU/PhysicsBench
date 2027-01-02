"""Optional cost controls. No synthetic scores and no inference for skipped papers."""
import math
import re
import random

# At an interior optimum of the original two-parameter fit, the weighted
# score sum for weights (175 - x) equals the weighted fitted sum.
X=(157,164,169,175)
CAP=sum((175-x)*100/(1+math.exp(.15*(170-x))) for x in X[:3])
# Round upward and add slack. Use only with the frozen original fit.
MAX_W=math.ceil(CAP)
WEIGHTS=(15,25,20,25,15)


def points(code):
    if not isinstance(code,str) or not re.fullmatch(r'[012]{10}',code):
        raise ValueError('A real 10-digit grade is required')
    return sum(WEIGHTS[j//2]*int(c) for j,c in enumerate(code))/4


def weighted(scores):
    if len(scores)!=3 or any(not math.isfinite(y) or not 0<=y<=100 for y in scores):
        raise ValueError('Expected Luna, Sol and 6 Astra in that order')
    return sum((175-x)*y for x,y in zip(X,scores))


def joint_route(first3, second3=None):
    """Only for searching the original joint set under the joint-review policy.
    'finish' runs the strong solver and applies the unchanged original first-pass
    trigger. Pre-acquired second grades are sealed unless the trigger fires.
    'reject' produces no EDI and cannot be used in the four-model mean.
    """
    a=[points(c) for c in first3]
    if weighted(a)<=MAX_W:
        return 'finish'
    if second3 is None:
        return 'check_three'
    b=[points(c) for c in second3]
    return 'reject' if (weighted(a)+weighted(b))/2>MAX_W else 'finish'


def balanced_plan(waves,seed):
    """Draw one of two locked problems per wave. Use for monitoring only."""
    if not waves or len(set(waves))!=len(waves):
        raise ValueError('Distinct, paired waves required')
    rng=random.Random(seed)
    n=len(waves)
    positions=['A','B']*(n//2)
    if n%2:
        positions.append(rng.choice(['A','B']))
    rng.shuffle(positions)
    return [f'{w}/{t}' for w,t in zip(waves,positions)]
