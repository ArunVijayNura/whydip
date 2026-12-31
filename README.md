# 📉 WhyDip

**The number dropped. Why?** WhyDip checks four explanations before anyone changes the product: noise, broken tracking, different visitors, or a real problem. If it is real, it names the group.

**[▶ Try it live](https://whydip.streamlit.app/)** · [![CI](https://github.com/ArunVijayNura/whydip/actions/workflows/ci.yml/badge.svg)](https://github.com/ArunVijayNura/whydip/actions/workflows/ci.yml)

![A break that the total does not show](docs/img/demo.png)

> The shops are made up, so the true cause is known. No real product data is used.

## What I found

**The usual ways blamed the product in 94% of drops the product did not cause.** The real reason was a cheap campaign bringing different visitors, or orders that stopped being counted.

3,000 made-up shops, nine weeks each:

| Way of reading the drop | Right answer | Blames the product when it is fine |
|---|--:|--:|
| Blame the group that lost the most orders | 47% | 94% |
| Blame the group whose order rate fell the most | 57% | 94% |
| WhyDip without payment records | 86% | 43% |
| **WhyDip** | **97%** | **1%** |

1. **Check who visited before asking what broke.** This one step is most of the gain. It works without any extra data.
2. **Then check the counting.** Without payment records, WhyDip never spots broken tracking.
3. **A flat number can hide a break.** When good traffic arrived in the same week, the usual ways found the broken group about 3 times in 10. WhyDip found it 96% of the time.

## Where it struggles

| Harder test, 300 shops each | Best usual way | WhyDip |
|---|--:|--:|
| One group fell 20% | 72% | 92% |
| **One group fell 10%** | **34%** | **33%** |
| **One group fell 5%** | **12%** | **3%** |
| Weeks three times as noisy | 41% | 86% |

- **Small breaks get past it.** Nine weeks of weekly totals are not enough to prove a small fall in one group.
- **97% is a best case.** My shops have clear causes. Real drops are messier, and the mix of causes is my assumption.

## How it works

| Step | Question | How |
|---|---|---|
| **Counting** | Did the dashboard miss orders? | Compares counted orders with payment records |
| **Visitors** | Did different people arrive? | Keeps each group's normal order rate and changes only the visitor mix |
| **People** | Did anyone act differently? | Compares orders with what each group usually does |
| **Group** | Where is the fall? | Tries every group and pair of groups, such as Android on the new version |

A change counts only if it is well outside the normal weekly wobble. If there are two causes, it names both.

## Try it

```bash
git clone https://github.com/ArunVijayNura/whydip && cd whydip
pip install -e ".[app,dev]"
streamlit run app/app.py
pytest                        # 21 tests
python -m whydip.simulate     # rebuild the results
```

With your own numbers, one row per week and group:

```python
import pandas as pd
from whydip.diagnose import whydip

# week, users, orders, paid (optional), and any group columns such as platform or country
answer = whydip(pd.read_csv("weekly.csv"))
print(answer.kind, answer.where, answer.why, answer.next_step)
```

## Product docs

- [PRD](docs/PRD.md): users, requirements, metrics, launch plan
- [Decisions and limits](docs/DECISIONS.md): choices, and what this does not prove

Related: [LaunchGate](https://github.com/ArunVijayNura/launchgate) (is the A/B test ready to ship?) and [SpendBreaker](https://github.com/ArunVijayNura/spendbreaker) (stops ad budgets from following broken numbers).

MIT licence.
