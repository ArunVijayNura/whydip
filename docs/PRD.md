# PRD: WhyDip

## Problem

A key number falls and the hunt starts. Someone opens the dashboard, finds the group that lost the most orders and asks that team to explain. Often the product is fine: the visitors changed, or an event stopped firing. The team loses days, and may "fix" something that was working.

## Users

| User | What they need |
|---|---|
| **Product manager** | A first answer before the morning meeting, with the evidence |
| **Data analyst** | The routine checks done, so time goes to the hard cases |
| **Engineer on call** | A named group to look at, and no false alarms |

*These are starting assumptions. The first step for a real version is to replay a team's last ten drops and compare.*

## Requirements

| # | Requirement | Priority |
|---|---|---|
| 1 | Give one main cause, in one sentence, with a next step | Must |
| 2 | Check the counting before anything else | Must |
| 3 | Say "nothing happened" when the change is normal wobble | Must |
| 4 | Name the group, alone or as a pair | Must |
| 5 | Warn about a broken group even if the total looks flat | Must |
| 6 | Name a second cause when there is one | Must |
| 7 | Work with any group columns a team has | Must |
| 8 | List releases, campaigns and price changes from that week beside the answer | Next |
| 9 | Daily data, to catch a break sooner | Later |

**Not in scope:** saying *why* a group broke. It points to where to look.

## Metrics

- **North star:** share of drops where the first explanation was still the accepted one a week later.
- **Input:** time from alert to a named cause.
- **Guardrails:** false alarms each quarter; real breaks found by customers first.

## Launch plan

1. **Replay the past.** Run ten old drops with known causes. Stop here if it gets fewer than seven right.
2. **Quiet mode.** Post answers to the analyst only, for six weeks. Log each miss.
3. **Weekly review.** Put the answer at the top of the metrics review.
4. **Stop rule:** two false alarms in a month send it back to quiet mode.
