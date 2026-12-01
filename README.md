# peek

`peek` is a peek data isualization. It creates a compact HTML summary with grouped variable types and PNGs.

## Installation

```bash
pip install peek
```

Optional features:

```bash
pip install "peek[png]"        # PNG export support
playwright install chromium
```

## Usage

```python
import pandas as pd
from peek import peek

df = pd.read_csv("Iris.csv")
peek(
    df,
    name="name",
    target_vars=["target"],
    theme="default",
    show=True,
    save_html=f"df.html",
    save_png=f"df.png",
)
