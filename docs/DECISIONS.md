# Decisions and limits

## Decisions

**Counting comes first.** If orders are missing from the dashboard, every other number is wrong too.

**The visitor mix is separated from behaviour.** Each group keeps its normal order rate and only its size changes. What is left over is people acting differently.

**It needs strong proof to blame one group.** It tries dozens of groups, and one will always look bad by chance. So the bar is set high, and small breaks are missed. I chose fewer false alarms.

**Changes under 2% are ignored.** They are rarely worth a person's time.

**It names two causes when it finds two.** The first version stopped at one. In a test with broken tracking and a broken group together, it found the group in only 8% of shops. Now it is 99%.

## How it was tested

- 3,000 made-up shops: 25% noise, 25% one broken group, 16% different visitors, 12% broken tracking, 12% everyone orders less, 10% a break hidden by good traffic.
- Each has 48 groups, about 25,000 visitors a day and a 4% order rate. Broken groups fell 20% to 50%.
- I chose the limits before the final 3,000 shops were scored, and did not change them. The two-cause fix came after seeing the harder tests.
- The usual ways get credit for naming part of the group. Android is right if the truth is Android on the new version.
- All results: [results.csv](../data/results.csv) and [harder.csv](../data/harder.csv).

## What this does not prove

- **The usual ways here are simple rules.** A good analyst does better than both of them, and may already check the visitor mix.
- **They also cannot see payment records.** The fair comparison without that data is 86% against 57%.
- **The mix of causes is my assumption.** With fewer visitor changes and tracking bugs, the gap is smaller.
- It handles yes-or-no outcomes, such as an order. Revenue needs different maths.
- It looks at one week. A slow fall over months would become part of "normal".
- Only single groups and pairs are tried. A break in three things at once is named in part.
