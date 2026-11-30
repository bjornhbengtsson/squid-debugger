# Router copilot: quick start

The router copilot is a small window ("HUD") inside Altium that proposes routes, shows them as cyan "ghost" lines,
and puts them on the board as copper only when you click Accept. It has two halves that must both run:

| Half | Where | What it does |
|---|---|---|
| **HUD** | Altium (DelphiScript) | buttons, the proposal card, ghost drawing, Accept |
| **copilot.py** | a console window | reads the board, checks the rules, writes the proposals |

If copilot.py is not running, the HUD's bottom line says **"state not updating"** and the proposal buttons refuse
to work. The card and the ghost are then old.

## 1. Start (every session)

1. Altium: open `hardware/Debugging Board V1.PrjPcb` and make `DebugBoard.PcbDoc` the active tab.
2. **File » Run Script » `RouterCopilot.PrjScr` » `copilot_hud.pas` » `RunCopilotHud`**.
   **Close the `copilot_hud.pas` editor tab first** if it is open: with the source open, Altium's script debugger
   can stop the HUD behind a hidden dialog.
   (If File » Run Script says "Another script executing now", close the HUD first, or Run » Stop.)
3. In the HUD, click **Start copilot** (bottom right). A console window opens; **leave it open**.
   Or start it yourself: in the repository folder run `python tools/route/copilot.py --watch`,
   or double-click `tools/route/start_copilot.bat`.
4. Check the HUD's bottom line: `tick N - heartbeat N - time`. The heartbeat must count up.

## 2. Route the board once (after any change to parts or copper)

1. Altium: **File » Export » Specctra Design**, save as `route_session\DebugBoard.dsn` in the repository.
2. HUD: **Route board**. Freerouting runs for about 50 s; the HUD keeps working. The message line says when it
   is done.
3. Optional, for nets you route by hand (bench power, switcher, crystal, CAN pair, sense): run
   `python tools/route/ses.py suggest` once in a console (about 3 min). Those routes are only suggestions.

## 3. Part by part

1. **Click a part** on the board. The HUD shows its nets, their widths, and the routing rules from the research,
   plus **Schematic: Sheet N** and the datasheet buttons.
2. **Propose for selection**, then wait about a second: the card changes to `P-001 NET ...`.
3. **Show ghost**: the route appears in cyan on the `ROUTE_PROPOSAL` layer. It is not copper.
4. Read the card:
   - `pending`: passed the checks (width, spacing to other nets, keep-out zones, class rules).
   - `BLOCKED: ...`: the reason follows. A blocked proposal can be looked at but not accepted.
   - `HAND-ROUTE class: suggestion only`: route this net yourself; use the ghost as a guide.
   - `STALE`: routed before copper changed on the board. Route board again.
5. **Accept** (copper on the board, net stays free), **Accept and lock** (copper, and the net becomes yours: the
   router will never touch it), or **Reject**. **One Ctrl+Z undoes an Accept.**

**Accept batch (N)** accepts every pending auto-routed and ground-via proposal in one step. Click it twice within
5 s to confirm. One Ctrl+Z undoes the whole batch.

Ground vias: `python tools/route/gndvias.py` makes proposals for one via beside every surface-mount GND pad.

## 3b. Let it work through many nets: release + Assist / Auto

1. Tell it which nets it may route: select parts or pads and press **Release sel**, or release whole classes in a
   console: `python tools/route/flow.py release DEBUG SIGNAL MONITOR POWER_LOGIC`.
2. Pick a mode with the pills at the top:
   - **MANUAL** (default): nothing happens unless you ask.
   - **ASSIST**: it proposes the released nets one after another; you press Accept or Reject each time.
   - **AUTO**: it also accepts them itself, but only when nothing is in doubt; it stops at anything blocked, STALE,
     with a warning, or hand-routed, and waits for you.
3. **Pause** stops it at any time. **Lock sel** makes nets yours: it will never touch them.

## 3c. Ask Claude, add a rule

Setup once: `pip install anthropic`, then save your API key (from console.anthropic.com) as one line in
`%USERPROFILE%\.squid\anthropic_key.txt`. That file is outside the repo, so it is never committed. **Start copilot**
inherits Altium's environment, so an `ANTHROPIC_API_KEY` set in a PowerShell window does not reach it; the file does.
(`ANTHROPIC_API_KEY`, if set where copilot.py runs, wins over the file; `ant auth login` also works.)
- **Ask:** type a question in the bottom box ("why is this on the bottom layer?", "what blocks CAN_INT?") and press
  **Ask**. Select the part first if the question is about it. The answer appears under Notes; **Answer** opens it in full.
- **Add rule:** type a requirement ("keep ADC traces away from L1") and press **Add rule**. Read the draft under Notes,
  then **Approve rule** (saved as REQ-RT-nnn in `design/routing_requirements.yaml` and applied at once) or
  **Discard rule**. Claude can only draft; nothing changes until you approve.

## 4. Rules the copilot keeps

- Copper you draw or change by hand **locks** that net: the router never changes it.
- Nothing becomes copper without your click.
- Accepted copper is in the open board only until you save. Clear the ghost (**Clear ghost**) before saving.

## When something looks wrong

| You see | Cause | Do |
|---|---|---|
| "state not updating" / buttons say copilot.py is not running | the console window was closed | **Start copilot** |
| Show ghost draws the previous route | clicked before the new proposal arrived | wait a second, click again |
| "no Freerouting result - run ses.py run" | the board was not routed yet, or that net is not in the result | step 2 |
| "Another script executing now" | the HUD is open | close the HUD first |
| HUD frozen, Altium shows `EFOpenError ... state.hud` | `copilot_hud.pas` was open in the editor | Run » Stop, close that tab, RunCopilotHud again |
| Card says `none` | no proposals | select a part, **Propose for selection** |

More detail: `design/ROUTING_HITL.md` (design, sections 10 to 22 record what works in Altium 26.11.1).
