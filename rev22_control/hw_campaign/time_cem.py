import sys, time, math, numpy as np
sys.path.insert(0, '.')
import controllers as C
c = C.CEMPolicy('policies/cem_' + sys.argv[1] + '.npz')
o = [math.cos(3.0), math.sin(3.0), 0, 0, 0]
for _ in range(5): c(o)
ts = []
for i in range(1000):
    o = [math.cos(3.0 - i * 0.01), math.sin(3.0 - i * 0.01), 0.0, 0.1, 0.5]
    t = time.perf_counter(); c(o); ts.append(time.perf_counter() - t)
print(sys.argv[1], 'median %.2f p99 %.2f max %.2f ms' % (np.median(ts) * 1e3, np.percentile(ts, 99) * 1e3, max(ts) * 1e3), flush=True)
