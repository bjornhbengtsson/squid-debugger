# Router copilot: user guide

The router copilot is a window ("HUD") on top of Altium. It proposes routes, shows them as cyan **ghost** lines,
and puts copper on the board **only when you click Accept**. Two halves must both run: the **HUD** in Altium, and
**copilot.py** in a console window (it reads the board, checks the rules and writes the proposals).
The thin strip at the top of the HUD shows which: **green** = running, **amber** = copilot.py stopped, **red** = never started.

![Router copilot HUD in Altium, numbered by section](img/copilot_hud.png)

## Start (every session)
1. Open `hardware/Debugging Board V1.PrjPcb`, make `DebugBoard.PcbDoc` the active tab. Close `copilot_hud.pas` if it is open in the editor.
2. **File » Run Script » RouterCopilot.PrjScr » RunCopilotHud.**
3. Click **Start copilot** (bottom right). A console opens: leave it open. The strip turns green.
4. Before the first route of the day (or after moving parts): **File » Export » Specctra Design** to
   `route_session\DebugBoard.dsn`, then **Route board** (about 50 s; the HUD keeps working).

## The window, top to bottom (the picture above numbers every part)
| Section | What it is for |
|---|---|
| **Mode** | MANUAL (nothing happens unless you ask) · ASSIST (proposes released nets one by one) · AUTO (also accepts the ones with no doubt) · **Pause** · **Collapse** (only this row and the progress bar) |
| **Proposal** | The current route: net, length, vias, class and why it is blocked, if it is. **< >** step through proposals. **Show ghost / Clear ghost**. **Accept** (copper), **Accept + lock** (copper, and the router never touches the net again), **Reject**. **Accept batch (N)**: all safe proposals at once (click twice). **Route board**: run Freerouting again |
| **Selection** | Click a part or a pad on the board: with **Auto: on** it is proposed at once; otherwise press **Propose**. **Lock / Release selection**: decide which nets the router may touch |
| **Parts in play** | Click the header to open or close. Per selected part: **Datasheet** (opens it), **Copy** (datasheet link to the clipboard), **Layout** (layout page), **Notes**, **Schematic: Sheet N**, and the routing guidance |
| **Board and checks** | Who owns the nets (locked / released / pending), the rule checks (**OK** / **!** / **X**), **Dump board** |
| **Footer** | The last message, and the heartbeat line |

## Route one part
1. Click the part (or one pad for one net). 2. **Show ghost**. 3. Read the card:
   `pending` = passed every check · `BLOCKED: reason` = look only · `HAND-ROUTE class` = route it yourself, the ghost is
   a guide · `STALE` = copper changed near it since the last run: **Route board** again.
4. **Accept**, **Accept + lock**, or **Reject**. **One Ctrl+Z undoes an Accept** (or a whole batch).

## Rules it always keeps
- Copper you draw or change by hand **locks** that net: the router never changes it again.
- Nothing becomes copper without your click (or AUTO, which only accepts released nets with no warning).
- **Clear ghost before saving** the board. Ground vias: `python tools/route/gndvias.py`, then **Accept batch**.

## If something looks wrong
| You see | Do |
|---|---|
| Amber strip, "state not updating", buttons refuse | **Start copilot** |
| Ghost shows the previous route | wait a second, click **Show ghost** again |
| "no Freerouting result" | export the DSN, **Route board** |
| "Another script executing now" (File » Run Script, or **Test Queries** in the rules editor) | Altium runs one script at a time and the HUD is one: close the HUD, do the other thing, reopen it |
| HUD frozen, `EFOpenError ... state.hud` | Run » Stop, close `copilot_hud.pas` in the editor, run the HUD again |

Details and test records: `design/ROUTING_HITL.md`. Layout of the window: `tools/altium/hud_dfm.py` writes `copilot_hud.dfm`.
