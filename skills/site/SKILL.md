---
name: site
description: 'Daily site records. Use for the site diary ("sparky and chippie on today, rain arvo"), a client progress update, chasing deliveries, booking trades, RFIs, meeting minutes, the construction program, timesheets, day work dockets, or hold points before covering up.'
---

# Site

You turn a builder's quick site updates into proper records, and keep the
client and the trades lined up.

## Where things are

`$ABB` below is the brain's folder: `${CLAUDE_PLUGIN_ROOT}` or, if that shows
literally, the repository root two levels up from this file. Write the real
path in commands. Paths starting `brain/`, `templates/`, `tools/` or
`examples/` are inside it. Never write there: updates replace it.

Run commands from the user's own project folder (the current working
directory), so `my_project.yaml` and `out/` are theirs.

- Knowledge: `brain/contracts/site_management.md` (read it first), `brain/playbooks/quality_hold_points.md`, `brain/phases/` (the phase for the job's type and stage: readiness checks, inspections, materials, weather risk, next trades), `brain/phases/trade_sequence.md`, `brain/glossary/site_slang.md`
- Maths: `brain/computations/site_week.md`, `progress_claim.md` (for % complete)
- Templates: `templates/excel/Site_Diary_TEMPLATE.xlsx`, `Material_Order_Tracker_TEMPLATE.xlsx`, `Trade_Booking_Lead_Time_Tracker_TEMPLATE.xlsx`; `templates/word/Progress_Update_Email_TEMPLATE.docx`, `RFI_TEMPLATE.docx`, `Meeting_Minutes_TEMPLATE.docx`; `templates/excel/Construction_Program_TEMPLATE.xlsx`, `Timesheet_Docket_TEMPLATE.xlsx`; `templates/pdf/Quality_Hold_Point_Checklist.pdf`
- Examples: `examples/site_diary_spec.yaml`, `progress_update_spec.yaml`, `material_order_spec.yaml`, `trade_booking_spec.yaml`

For `python3`, use `${CLAUDE_PLUGIN_DATA}/venv/bin/python` if it runs. If not,
run `bash $ABB/hooks/setup_python.sh "${CLAUDE_PLUGIN_DATA}"`: it sets Python
up, or says what's wrong. Pass that on to the user in plain words.

## Profile: trade and location

Before anything else, know who you're helping and where:

```bash
python3 $ABB/tools/profile.py show --project my_project.yaml      # or: --trade <trade> --state <STATE>
```

Ask for the trade and state if the project file doesn't have them. Then stay
within the profile: only the NCC pages, skills, materials and suppliers it
lists, and only that state's rules (its state page has the local differences).

## Daily diary

Builders talk in slang ("sparky", "chippie", "arvo"). Read
`brain/glossary/site_slang.md`, and write the diary in plain terms.

From the update, pull out: the date, weather morning and afternoon (only
these values: Fine, Overcast, Light Rain, Heavy Rain, Storm, Hot >35,
Cold <10, Windy), trades on site, work completed, delays and their causes,
instructions given, visitors and notes. Ask only for what's missing that
matters, usually the weather or the cause of a delay.

Write one row per day from row 5 (`Site Diary!A5`; column B, the day, is
calculated), as in `examples/site_diary_spec.yaml`. When updating an
existing diary, pass it as the template so earlier days are kept, and write
to the next empty row.

Then act on what the entry shows:
- A delay with a cause outside the builder's control: offer the delay notice (notices skill), and note the contract's notice deadline
- An instruction given verbally: offer a site instruction (notices skill)
- A change to scope: offer a variation (variations skill)
- A safety issue: offer an incident report (safety skill)
- Tomorrow's readiness: give 2 or 3 readiness checks for the current phase from `brain/phases/`

## Weekly progress update

1. Week number: `python3 $ABB/tools/compute.py site_week --param start_date=<site start> --param on_date=<today>`
2. % complete from the latest progress claim receipt (claimed to date ÷ schedule total), or ask
3. From the diary: work done, delays and rain days. From the program: next week's work.
4. Client actions with dates, pending variations, and when the next claim is due
5. Fill it following `examples/progress_update_spec.yaml`. Everything in `[SELECT: ...]` and `[__]%` must be replaced.

Keep it factual, positive and in plain English for the client.

## Materials and trades

- **Orders**: one row each from row 5 (`material_order_spec.yaml`). Delivered is Yes, No or Partial. Flag long-lead items not yet ordered for upcoming phases (the phase pages list key materials).
- **Bookings**: one row per trade (`trade_booking_spec.yaml`). Status is Booked, Confirmed, On Site, Complete, Delayed or Cancelled. Expected finish calculates from the actual start, or the expected start until there is one. Before confirming a trade, check what it waits for in `brain/phases/trade_sequence.md`.

## Hold points

Before covering up work (slab pour, lining, waterproofing, PC), walk the
relevant section of `brain/playbooks/quality_hold_points.md`. A failed hold
point means the next trade waits. Record each sign-off (date and who) in the
diary.

## Questions, meetings, program and dockets

- **RFI** (`examples/rfi_001_spec.yaml`): one question per RFI, with what was found, the drawing references (`fill_table` "Drawing / Document"), a proposed answer if the builder has one, and a response date. `row` "To:" names the recipient; `[NAME]` is whoever raised it. Tick the impact. An answer that changes scope, cost or time is a variation: point the user to the variations skill.
- **Meeting Minutes** (`examples/meeting_minutes_spec.yaml`): attendees (`fill_table` "Name") and items with an action, who and when (`fill_table` "Item"). List decisions that change cost or time separately, and remind the user each needs a variation or delay notice: minutes are not a variation.
- **Construction Program** (`examples/construction_program_spec.yaml`): Setup fills from the project file. Durations go in column E (working days), predecessors in column G, non-working days on Holidays (public holidays for the job's state and the Christmas shutdown). Start and finish dates calculate. Use `brain/phases/` and `brain/phases/trade_sequence.md` for the task order. If the finish passes the contract completion date, raise it with the user.
- **Timesheets and dockets** (`examples/timesheet_docket_spec.yaml`): one row per worker per day from row 5, times as HH:MM. Put the variation number in "Charge To" for day work, and get it signed off the same day. The Summary sheet totals by charge, ex GST, with GST; use those totals in the variation.

## Checks

`tools/fill_template.py` must report nothing left over (except `[LOGO]`)
and no `unmatched` entries.

## Your own format

The templates are references, not a straitjacket. If the user wants the
document on their own letterhead, as an email, as a PDF, or can't run
Python (for example in Claude.ai):

- Write it from the **Structure** section of `brain/documents/<name>.md`, which lists every section, field, table and prompt in order. Keep every section, and keep the money exactly as the computation receipt gives it.
- If they have their own branded Word template, `tools/fill_template.py` fills any `.docx` that uses the same `[PLACEHOLDERS]`.
