---
description: See what the Builder's Brain can do for your trade
---

Show the user what the Australian Builder's Brain can do for them, briefly.

Run the start skill's cards step (`${CLAUDE_PLUGIN_ROOT}/tools/start.py cards`). Show the top six cards for their trade as a short list: the title, one line on what it does, and one example in quotes. Then list the slash commands they can type: /australian-builders-brain:job, :inbox, :quote, :plan, :variation, :claim, :invoice, :dashboard, :home and :today, the archive skill for past jobs, their logo and their rates, and the ncc skill for code questions. If the folder is set up, run `${CLAUDE_PLUGIN_ROOT}/tools/home.py projects.yaml` and give them `cheat_sheet.html`, which prints. If the folder isn't set up yet, offer setup (the start skill) in one line.
