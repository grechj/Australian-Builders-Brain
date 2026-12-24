---
disable-model-invocation: true
description: Show how your jobs are going (profit, cash, costs, time)
argument-hint: "[job, or leave blank for all]"
---

Use the accounts skill to build the dashboard and extracts from projects.yaml: $ARGUMENTS

Run `${CLAUDE_PLUGIN_ROOT}/tools/dashboard.py`, open the dashboard on the job asked for (or the busiest active job), and read back the headline in three or four lines: profit and margin against target, cash received and outstanding, costs over budget, and time against the contract and the average.
