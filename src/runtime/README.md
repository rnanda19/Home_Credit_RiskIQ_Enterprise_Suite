# src/runtime - notebook runtime limits and temperature monitor

Copied unchanged from the Corporate Credit Risk IQ repository (`src/runtime/`, the owner's own files, originally
from BankHealth_IQ_K1). Kept byte-identical, so the folder is excluded from black, isort and flake8.

| File | What it does |
|---|---|
| `nb_runtime.py` | WARP limits for a notebook run: thread caps for BLAS/OpenMP libraries, CPU and RAM held at or below 92%, and a 20-second hold after every 10 minutes of continuous running, taken only when a sensor reads 50 C or more |
| `temp_monitor.py` | small always-on-top window with the sensor readings (orange at 50 C or more, red blinking at 60 C or more) |
| `temp_sources.py` | reads whatever temperature sources the laptop exposes and never invents a value; `python temp_sources.py` lists them |

Use at the top of a notebook (optional - the suite's notebooks already apply their own limits through
`src/utils/performance_setup.py`; they were not re-executed to add this, so their saved outputs are unchanged):

```python
import sys; sys.path.insert(0, str(PROJECT_ROOT / "src" / "runtime"))
try:
    import nb_runtime
    rt = nb_runtime.start(monitor=True)   # thread cap, 92% RAM/CPU caps, launches the temperature monitor
except ImportError:
    rt = None
...
if rt: rt.tick("after stage X")         # 20 s hold only after 10 min AND a sensor >= 50 C
if rt: rt.check_ram()                   # waits while RAM >= 92%
```
