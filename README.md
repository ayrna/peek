# quviz

`quviz` is a quick data isualization. It creates a compact HTML summary with grouped variable types and PNGs.

## Installation

```bash
pip install quviz
```

Optional features:

```bash
pip install "quviz[png]"        # PNG export support
playwright install chromium
```

## Usage

```python
import pandas as pd
from quviz import quviz

df = pd.read_csv("Iris.csv")
quviz(
    df,
    name="name",
    target_vars=["target"],
    theme="default",
    show=True,
    save_html=f"df.html",
    save_png=f"df.png",
)
