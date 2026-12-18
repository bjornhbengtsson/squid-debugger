{ Board setup for routing (design/ROUTING_HITL.md section 15). Run once each, by hand, from File > Run Script.
  RunRulesProbe is READ-ONLY. RunWidthRule CHANGES ONE DESIGN RULE (the catch-all routing width) and nothing else.
  Neither touches copper, parts, text or layers. RunRemoveVias (end of file) DELETES every via (Bjorn, Dec 1).
  Calls already run in this Altium (place_v1.pas NoRooms): board iterator over eRuleObject, O.RuleKind,
  eRule_ConfinementConstraint. NEW here: eRule_MaxMinWidth, O.Name, O.Scope1Expression, O.Enabled,
  MinWidth / MaxWidth / FavoredWidth [layer]. An undeclared identifier stops the script: Run > Stop. }

Const SetupRoot = 'C:\Users\Public\Documents\Altium\Squid-Debugger\Squid-Debugger\';

Function SetupMil(C : Integer) : String;   { internal units -> mil with 2 decimals, no float formatting calls }
Var N : Integer; F : String;
Begin
  N := Round(C / 100);
  F := IntToStr(N Mod 100); If Length(F) < 2 Then F := '0' + F;
  Result := IntToStr(N Div 100) + '.' + F;
End;

Procedure RunRulesProbe;   { READ-ONLY: every width rule with its scope and widths -> route_session\rules_probe.txt }
Var Board : IPCB_Board; It : IPCB_BoardIterator; O : IPCB_Rule; S : TStringList; N, W : Integer;
Begin
  Board := PCBServer.GetCurrentPCBBoard;
  If Board = Nil Then Begin ShowMessage('Open DebugBoard.PcbDoc first'); Exit; End;
  S := TStringList.Create;
  It := Board.BoardIterator_Create;
  It.AddFilter_ObjectSet(MkSet(eRuleObject)); It.AddFilter_LayerSet(AllLayers); It.AddFilter_Method(eProcessAll);
  N := 0; W := 0;
  O := It.FirstPCBObject;
  While O <> Nil Do Begin
    N := N + 1;
    If O.RuleKind = eRule_MaxMinWidth Then Begin
      W := W + 1;
      S.Add('WIDTH rule "' + O.Name + '" scope [' + O.Scope1Expression + '] top min/pref/max = '
        + SetupMil(O.MinWidth[eTopLayer]) + ' / ' + SetupMil(O.FavoredWidth[eTopLayer]) + ' / ' + SetupMil(O.MaxWidth[eTopLayer])
        + ' mil; bottom = ' + SetupMil(O.MinWidth[eBottomLayer]) + ' / ' + SetupMil(O.FavoredWidth[eBottomLayer]) + ' / ' + SetupMil(O.MaxWidth[eBottomLayer]));
    End;
    O := It.NextPCBObject;
  End;
  Board.BoardIterator_Destroy(It);
  S.Add(IntToStr(N) + ' rules, ' + IntToStr(W) + ' width rules');
  S.SaveToFile(SetupRoot + 'route_session\rules_probe.txt');
  S.Free;
  ShowMessage('RunRulesProbe: ' + IntToStr(N) + ' rules, ' + IntToStr(W) + ' width rules');
End;

Procedure SetWidths(O : IPCB_Rule; L : Integer);   { 0.15 / 0.20 / 2.00 mm in internal units (10000 per mil) }
Begin
  O.MaxWidth[L] := 787402;
  O.FavoredWidth[L] := 78740;
  O.MinWidth[L] := 59055;
End;

{ CHANGES ONE RULE: the catch-all width rule (name "Width", scope All) goes from exactly 10 mil to a range:
  min 0.15 mm, preferred 0.20 mm, max 2.00 mm, on the four copper layers. Why: "exactly 10 mil" flagged every
  0.2 mm signal track and would flag every power track (ROUTING_HITL.md 14a). The widths per net class stay in
  design/routing_constraints.yaml and are checked by the copilot. The two older width rules ("1A Routing",
  "2A Routing") name nets that no longer exist on V1 and are left alone. One undo step. }
Procedure RunWidthRule;
Var Board : IPCB_Board; It : IPCB_BoardIterator; O : IPCB_Rule; N : Integer;
Begin
  Board := PCBServer.GetCurrentPCBBoard;
  If Board = Nil Then Begin ShowMessage('Open DebugBoard.PcbDoc first'); Exit; End;
  It := Board.BoardIterator_Create;
  It.AddFilter_ObjectSet(MkSet(eRuleObject)); It.AddFilter_LayerSet(AllLayers); It.AddFilter_Method(eProcessAll);
  N := 0;
  PCBServer.PreProcess;
  O := It.FirstPCBObject;
  While O <> Nil Do Begin
    If O.RuleKind = eRule_MaxMinWidth Then Begin
      If ((O.Name = 'Width') And (O.Scope1Expression = 'All')) Or (O.Name = '1A Routing') Then Begin   { '1A Routing': V0 rule that pinned +VBUS to exactly 10 mil; widened on Bjorn's decision, Nov 29 }
        O.BeginModify;
        SetWidths(O, eTopLayer); SetWidths(O, eMidLayer1); SetWidths(O, eMidLayer2); SetWidths(O, eBottomLayer);
        O.EndModify;
        N := N + 1;
      End;
    End;
    O := It.NextPCBObject;
  End;
  Board.BoardIterator_Destroy(It);
  PCBServer.PostProcess;
  ShowMessage('RunWidthRule: ' + IntToStr(N) + ' rule(s) set to 0.15 / 0.20 / 2.00 mm. Run RunRulesProbe to read it back.');
End;

{ DELETES EVERY VIA ON THE BOARD (Bjorn, Dec 1): the 16 via-in-pad stubs inside the TPS2121 footprints U3/U5/U7/U8
  (vendor footprint; PlaceV1 Vias() only resizes them, it never adds any) and any free via. Only calls already run in
  this Altium: component group iterator on eViaObject (place_v1.pas Vias), C.RemovePCBObject + Board.RemovePCBObject
  (place_v1.pas SeatModel), O.InComponent. One undo step (Ctrl+Z brings them back). Updating the TPS2121 footprint
  from the library would bring them back too. Does not save the board. }
Procedure RunRemoveVias;
Var Board : IPCB_Board; It : IPCB_BoardIterator; G : IPCB_GroupIterator; C : IPCB_Component; Vi : IPCB_Via;
    CL, VL, FL : TInterfaceList; I : Integer; Owners : String;
Begin
  Board := PCBServer.GetCurrentPCBBoard;
  If Board = Nil Then Begin ShowMessage('Open DebugBoard.PcbDoc first'); Exit; End;
  CL := TInterfaceList.Create; VL := TInterfaceList.Create; FL := TInterfaceList.Create; Owners := '';
  It := Board.BoardIterator_Create;
  It.AddFilter_ObjectSet(MkSet(eComponentObject)); It.AddFilter_LayerSet(AllLayers); It.AddFilter_Method(eProcessAll);
  C := It.FirstPCBObject;
  While C <> Nil Do Begin
    G := C.GroupIterator_Create; G.AddFilter_ObjectSet(MkSet(eViaObject));
    Vi := G.FirstPCBObject;
    If Vi <> Nil Then Owners := Owners + ' ' + C.Name.Text;
    While Vi <> Nil Do Begin CL.Add(C); VL.Add(Vi); Vi := G.NextPCBObject; End;
    C.GroupIterator_Destroy(G);
    C := It.NextPCBObject;
  End;
  Board.BoardIterator_Destroy(It);
  It := Board.BoardIterator_Create;
  It.AddFilter_ObjectSet(MkSet(eViaObject)); It.AddFilter_LayerSet(AllLayers); It.AddFilter_Method(eProcessAll);
  Vi := It.FirstPCBObject;
  While Vi <> Nil Do Begin If Not Vi.InComponent Then FL.Add(Vi); Vi := It.NextPCBObject; End;
  Board.BoardIterator_Destroy(It);
  PCBServer.PreProcess;
  For I := 0 To VL.Count - 1 Do Begin C := CL.Items[I]; C.RemovePCBObject(VL.Items[I]); Board.RemovePCBObject(VL.Items[I]); End;
  For I := 0 To FL.Count - 1 Do Board.RemovePCBObject(FL.Items[I]);
  PCBServer.PostProcess;
  Board.ViewManager_FullUpdate;
  ShowMessage('RunRemoveVias: ' + IntToStr(VL.Count) + ' vias removed from parts (' + Trim(Owners) + '), ' + IntToStr(FL.Count)
    + ' free vias removed. Ctrl+Z undoes it. Board not saved.');
  CL.Free; VL.Free; FL.Free;
End;

{ ---- Stage 0 of design/ROUTING_RUN_PLAN.md (Dec 18): rules for the unattended routing run ----
  RunRulesProbeAll is READ-ONLY: every rule with kind number, name, scopes; values for clearance, via style,
  solder mask expansion and width -> route_session\rules_probe_all.txt.
  NEW calls here (first run Dec 18): eRule_Clearance + O.Gap, eRule_RoutingViaStyle + Min/Max/Prefered (Hole)Width,
  eRule_SolderMaskExpansion + O.Expansion, O.Scope2Expression, O.Enabled, O.Priority. }
Procedure RunRulesProbeAll;
Var Board : IPCB_Board; It : IPCB_BoardIterator; O : IPCB_Rule; S : TStringList; N : Integer; L, E : String;
Begin
  Board := PCBServer.GetCurrentPCBBoard;
  If Board = Nil Then Begin ShowMessage('Open DebugBoard.PcbDoc first'); Exit; End;
  S := TStringList.Create;
  It := Board.BoardIterator_Create;
  It.AddFilter_ObjectSet(MkSet(eRuleObject)); It.AddFilter_LayerSet(AllLayers); It.AddFilter_Method(eProcessAll);
  N := 0;
  O := It.FirstPCBObject;
  While O <> Nil Do Begin
    N := N + 1;
    If O.Enabled Then E := 'on' Else E := 'OFF';
    L := 'kind ' + IntToStr(O.RuleKind) + ' "' + O.Name + '" ' + E + ' prio ' + IntToStr(O.Priority)
      + ' scope1 [' + O.Scope1Expression + '] scope2 [' + O.Scope2Expression + ']';
    If O.RuleKind = eRule_Clearance Then L := 'CLEARANCE ' + L + ' gap = ' + SetupMil(O.Gap) + ' mil';
    If O.RuleKind = eRule_SolderMaskExpansion Then L := 'MASK ' + L + ' expansion = ' + SetupMil(O.Expansion) + ' mil';
    If O.RuleKind = eRule_RoutingViaStyle Then L := 'VIA ' + L + ' hole min/pref/max = ' + SetupMil(O.MinHoleWidth) + ' / '
      + SetupMil(O.PreferedHoleWidth) + ' / ' + SetupMil(O.MaxHoleWidth) + ' mil; dia = ' + SetupMil(O.MinWidth) + ' / '
      + SetupMil(O.PreferedWidth) + ' / ' + SetupMil(O.MaxWidth) + ' mil';
    If O.RuleKind = eRule_MaxMinWidth Then L := 'WIDTH ' + L + ' top min/pref/max = ' + SetupMil(O.MinWidth[eTopLayer]) + ' / '
      + SetupMil(O.FavoredWidth[eTopLayer]) + ' / ' + SetupMil(O.MaxWidth[eTopLayer]) + ' mil';
    S.Add(L);
    O := It.NextPCBObject;
  End;
  Board.BoardIterator_Destroy(It);
  S.Add(IntToStr(N) + ' rules');
  S.SaveToFile(SetupRoot + 'route_session\rules_probe_all.txt');
  S.Free;
  ShowMessage('RunRulesProbeAll: ' + IntToStr(N) + ' rules written');
End;

Procedure SetWidthsTo(O : IPCB_Rule; L, Mn, Pf, Mx : Integer);
Begin
  O.MaxWidth[L] := Mx;
  O.FavoredWidth[L] := Pf;
  O.MinWidth[L] := Mn;
End;

{ CHANGES RULES (stage 0, Bjorn's go-ahead Dec 18). One undo step. Nothing but rules is touched.
  - every Clearance rule with scope All / All: gap 0.15 mm (59055)
  - every Solder Mask Expansion rule EXCEPT TentVias: expansion 0.05 mm (19685), the fab value (was 10 mil)
  - every Routing Via Style rule: hole 0.25 / 0.30 / 0.40 mm, diameter 0.50 / 0.60 / 0.80 mm (min = the TPS2121 in-pad vias 0.25 / 0.52)
  - width rule "2A Routing": scope = the 12 bench power nets of V1, 0.50 / 1.00 / 2.00 mm
  - width rule "1A Routing": scope = the 3 USB power nets of V1, 0.30 / 0.60 / 2.00 mm
  Read back with RunRulesProbeAll. }
Procedure RunStage0Rules;
Var Board : IPCB_Board; It : IPCB_BoardIterator; O : IPCB_Rule; NC, NM, NV, NW : Integer;
Begin
  Board := PCBServer.GetCurrentPCBBoard;
  If Board = Nil Then Begin ShowMessage('Open DebugBoard.PcbDoc first'); Exit; End;
  It := Board.BoardIterator_Create;
  It.AddFilter_ObjectSet(MkSet(eRuleObject)); It.AddFilter_LayerSet(AllLayers); It.AddFilter_Method(eProcessAll);
  NC := 0; NM := 0; NV := 0; NW := 0;
  PCBServer.PreProcess;
  O := It.FirstPCBObject;
  While O <> Nil Do Begin
    If (O.RuleKind = eRule_Clearance) And (O.Scope1Expression = 'All') And (O.Scope2Expression = 'All') Then Begin
      O.BeginModify; O.Gap := 59055; O.EndModify; NC := NC + 1;
    End;
    If (O.RuleKind = eRule_SolderMaskExpansion) And (O.Name <> 'TentVias') Then Begin
      O.BeginModify; O.Expansion := 19685; O.EndModify; NM := NM + 1;
    End;
    If O.RuleKind = eRule_RoutingViaStyle Then Begin
      O.BeginModify;
      O.MaxHoleWidth := 157480; O.PreferedHoleWidth := 118110; O.MinHoleWidth := 98425;
      O.MaxWidth := 314961; O.PreferedWidth := 236220; O.MinWidth := 196850;
      O.EndModify; NV := NV + 1;
    End;
    If O.RuleKind = eRule_MaxMinWidth Then Begin
      If O.Name = '2A Routing' Then Begin
        O.BeginModify;
        O.Scope1Expression := 'InNet(''+3V3_PSU'') Or InNet(''+5V_PSU'') Or InNet(''+5V_RF_PSU'') Or InNet(''+12V_PSU'') Or '
          + 'InNet(''+3V3_LIM'') Or InNet(''+5V_LIM'') Or InNet(''+5V_RF_LIM'') Or InNet(''+12V_LIM'') Or '
          + 'InNet(''+3V3_TGT'') Or InNet(''+5V_TGT'') Or InNet(''+5V_RF_TGT'') Or InNet(''+12V_TGT'')';
        SetWidthsTo(O, eTopLayer, 196850, 393701, 787402); SetWidthsTo(O, eMidLayer1, 196850, 393701, 787402);
        SetWidthsTo(O, eMidLayer2, 196850, 393701, 787402); SetWidthsTo(O, eBottomLayer, 196850, 393701, 787402);
        O.EndModify; NW := NW + 1;
      End;
      If O.Name = '1A Routing' Then Begin
        O.BeginModify;
        O.Scope1Expression := 'InNet(''+VBUS'') Or InNet(''+VBUS_PROT'') Or InNet(''+3V3_USB'')';
        SetWidthsTo(O, eTopLayer, 118110, 236220, 787402); SetWidthsTo(O, eMidLayer1, 118110, 236220, 787402);
        SetWidthsTo(O, eMidLayer2, 118110, 236220, 787402); SetWidthsTo(O, eBottomLayer, 118110, 236220, 787402);
        O.EndModify; NW := NW + 1;
      End;
    End;
    O := It.NextPCBObject;
  End;
  Board.BoardIterator_Destroy(It);
  PCBServer.PostProcess;
  ShowMessage('RunStage0Rules: clearance ' + IntToStr(NC) + ', mask ' + IntToStr(NM) + ', via ' + IntToStr(NV)
    + ', width ' + IntToStr(NW) + ' rule(s) changed. Read back with RunRulesProbeAll.');
End;

{ ---- Remove listed tracks (Dec 18, routing run stage 6): the stage 3 output trunks closed in pins 9..12 of the
  TPS2121s. Reads route_session\remove_tracks.txt, written by tools/route/remove.py: one line per track,
  |layer|x1|y1|x2|y2|  with the numbers exactly as the bridge dump prints them (mils, board frame of copilot_hud.pas).
  Removes every FREE track (not in a footprint) whose own line is in the file; nothing else. One undo step. Does not
  save. Calls already run in this Altium: track iterator + O.x1.. + Layer2String (copilot_hud.pas BTracks),
  Board.RemovePCBObject on free tracks (GhostClear), TStringList.LoadFromFile + .Text (LoadText), Pos. }
Function RemKey(O : IPCB_Track) : String;
Begin
  Result := '|' + Layer2String(O.Layer)
    + '|' + FloatToStr(Round((CoordToMils(O.x1) - 11558.4886) * 100) / 100)
    + '|' + FloatToStr(Round((CoordToMils(O.y1) - 3895.504) * 100) / 100)
    + '|' + FloatToStr(Round((CoordToMils(O.x2) - 11558.4886) * 100) / 100)
    + '|' + FloatToStr(Round((CoordToMils(O.y2) - 3895.504) * 100) / 100) + '|';
End;

Procedure RunRemoveTracks;
Var Board : IPCB_Board; It : IPCB_BoardIterator; O : IPCB_Track; Vi : IPCB_Via; L : TStringList; Lst : TInterfaceList;
    I, NVia : Integer; Txt, F : String;
Begin
  Board := PCBServer.GetCurrentPCBBoard;
  If Board = Nil Then Begin ShowMessage('Open DebugBoard.PcbDoc first'); Exit; End;
  F := SetupRoot + 'route_session\remove_tracks.txt';
  If Not FileExists(F) Then Begin ShowMessage('RunRemoveTracks: no route_session\remove_tracks.txt'); Exit; End;
  L := TStringList.Create;
  L.LoadFromFile(F);
  Txt := L.Text;
  L.Free;
  Lst := TInterfaceList.Create;
  It := Board.BoardIterator_Create;
  It.AddFilter_ObjectSet(MkSet(eTrackObject));
  It.AddFilter_LayerSet(MkSet(eTopLayer, eBottomLayer));
  It.AddFilter_Method(eProcessAll);
  O := It.FirstPCBObject;
  While O <> Nil Do Begin
    If Not O.InComponent Then
      If Pos(RemKey(O), Txt) > 0 Then Lst.Add(O);
    O := It.NextPCBObject;
  End;
  Board.BoardIterator_Destroy(It);
  { free vias: a line  |via|x|y|  (same number form as the dump). Iterator as in RunRemoveVias. }
  NVia := 0;
  It := Board.BoardIterator_Create;
  It.AddFilter_ObjectSet(MkSet(eViaObject)); It.AddFilter_LayerSet(AllLayers); It.AddFilter_Method(eProcessAll);
  Vi := It.FirstPCBObject;
  While Vi <> Nil Do Begin
    If Not Vi.InComponent Then
      If Pos('|via|' + FloatToStr(Round((CoordToMils(Vi.x) - 11558.4886) * 100) / 100)
           + '|' + FloatToStr(Round((CoordToMils(Vi.y) - 3895.504) * 100) / 100) + '|', Txt) > 0 Then Begin
        Lst.Add(Vi); NVia := NVia + 1;
      End;
    Vi := It.NextPCBObject;
  End;
  Board.BoardIterator_Destroy(It);
  If Lst.Count > 0 Then Begin
    PCBServer.PreProcess;
    For I := 0 To Lst.Count - 1 Do Board.RemovePCBObject(Lst.Items[I]);
    PCBServer.PostProcess;
    Board.ViewManager_FullUpdate;
  End;
  ShowMessage('RunRemoveTracks: ' + IntToStr(Lst.Count - NVia) + ' track(s) and ' + IntToStr(NVia)
    + ' via(s) removed. Ctrl+Z undoes it. Board not saved.');
  Lst.Free;
End;

{ Dec 18: turn / move single parts for routing. Target = centre of the part's pads in board mils (as the bridge dump
  prints them) and the absolute rotation. Tracks are NOT moved: take the part's copper off first. One undo step. }
Procedure MovePart(Board : IPCB_Board; Des : String; TX, TY, Rot : Double);
Var C : IPCB_Component; G : IPCB_GroupIterator; Pd : IPCB_Pad; Lx, Hx, Ly, Hy : Double; First : Boolean;
Begin
  C := Board.GetPcbComponentByRefDes(Des);
  If C = Nil Then Begin ShowMessage('MovePart: no part ' + Des); Exit; End;
  C.BeginModify;
  C.Rotation := Rot;
  First := True;
  G := C.GroupIterator_Create; G.AddFilter_ObjectSet(MkSet(ePadObject));
  Pd := G.FirstPCBObject;
  While Pd <> Nil Do Begin
    If First Then Begin Lx := Pd.x; Hx := Pd.x; Ly := Pd.y; Hy := Pd.y; First := False; End;
    If Pd.x < Lx Then Lx := Pd.x;
    If Pd.x > Hx Then Hx := Pd.x;
    If Pd.y < Ly Then Ly := Pd.y;
    If Pd.y > Hy Then Hy := Pd.y;
    Pd := G.NextPCBObject;
  End;
  C.GroupIterator_Destroy(G);
  { Round: a coordinate with a fraction sent the part 2^31 units off the board (L1, Dec 18) }
  C.MoveToXY(Round(C.x + MilsToCoord(11558.4886 + TX) - (Lx + Hx) / 2), Round(C.y + MilsToCoord(3895.504 + TY) - (Ly + Hy) / 2));
  C.EndModify; C.GraphicallyInvalidate;
End;

Procedure RunMovePartsDec18;
Var Board : IPCB_Board; C : IPCB_Component;
Begin
  Board := PCBServer.GetCurrentPCBBoard;
  If Board = Nil Then Begin ShowMessage('Open DebugBoard.PcbDoc first'); Exit; End;
  PCBServer.PreProcess;
  MovePart(Board, 'Y1', 1558.5, 1653.5, 0);       { was 180: pad 1 (CAN_OSC_2) now towards C7, pad 3 (CAN_OSC_1) towards C8 }
  { L1 (WE-PD2SR_7850) has its reference point 50000 mil from its pads: it cannot be turned (the origin would go
    below zero). It goes back by its origin; U13 and C18 are turned instead. }
  C := Board.GetPcbComponentByRefDes('L1');
  If C <> Nil Then Begin
    C.BeginModify; C.Rotation := 0;
    C.MoveToXY(MilsToCoord(11558.4886 + 50572.32), MilsToCoord(3895.504 + 53858.27));
    C.EndModify; C.GraphicallyInvalidate;
  End;
  MovePart(Board, 'U13', 655, 4094.5, 180);       { was 0: SW / BST / GND pins now on the left, VIN / FB on the right }
  MovePart(Board, 'C18', 614.5, 4246.5, 180);     { was 0: VIN pad now above U13 VIN pin 3, GND pad above GND pin 4 }
  MovePart(Board, 'C21', 530, 4086.5, 90);        { was 0 at (429, 4075): left of U13, BST pad level with pin 6 }
  PCBServer.PostProcess;
  Board.ViewManager_FullUpdate;
  ShowMessage('RunMovePartsDec18: Y1, U13, C18, C21 moved, L1 back. Ctrl+Z undoes it. Board not saved.');
End;

{ Dec 18 (changelog 69): designators that landed on pads when U13 / C18 / C21 were moved. Each text is moved so the
  middle of its box is at X, Y (mils, board frame). One undo step. Afterwards: DumpV1 -> python tools/pcb_place.py pin. }
Procedure MoveDes(Board : IPCB_Board; Des : String; TX, TY, Rot : Double);
Var C : IPCB_Component; T : IPCB_Text; Rc : TCoordRect;
Begin
  C := Board.GetPcbComponentByRefDes(Des);
  If C = Nil Then Begin ShowMessage('MoveDes: no part ' + Des); Exit; End;
  T := C.Name;
  T.BeginModify; T.Rotation := Rot; T.EndModify;
  T.BeginModify;
  Rc := T.BoundingRectangleForSelection;
  T.MoveByXY(MilsToCoord(11558.4886 + TX) - (Rc.Left + Rc.Right) Div 2, MilsToCoord(3895.504 + TY) - (Rc.Bottom + Rc.Top) Div 2);
  T.EndModify; T.GraphicallyInvalidate;
End;

Procedure RunMoveTextDec18;
Var Board : IPCB_Board;
Begin
  Board := PCBServer.GetCurrentPCBBoard;
  If Board = Nil Then Begin ShowMessage('Open DebugBoard.PcbDoc first'); Exit; End;
  PCBServer.PreProcess;
  MoveDes(Board, 'U13', 759.5, 4215, 270);   { above its right corner, between C18 and the Pico (between its own pad rows it was 0.0495 mm from the pads: pcb_check wants 0.05) }
  MoveDes(Board, 'C22', 417, 4113.5, 0);     { below the part, was above it }
  MoveDes(Board, 'C18', 417, 4263, 0);       { left of the part, flat, where the C22 text was }
  PCBServer.PostProcess;
  Board.ViewManager_FullUpdate;
  ShowMessage('RunMoveTextDec18: 3 designators moved. Ctrl+Z undoes it. Board not saved.');
End;

{ Dec 18 (changelog 69): tent every via on both sides, as decided Nov 30 (changelog 58). The rule TentVias is not in
  this board file, so the property is set on each via. NEW here: IsTenting_Top / IsTenting_Bottom. One undo step. }
Procedure RunTentVias;
Var Board : IPCB_Board; It : IPCB_BoardIterator; V : IPCB_Via; N : Integer; PC : TPadCache;
Begin
  Board := PCBServer.GetCurrentPCBBoard;
  If Board = Nil Then Begin ShowMessage('Open DebugBoard.PcbDoc first'); Exit; End;
  N := 0;
  PCBServer.PreProcess;
  It := Board.BoardIterator_Create;
  It.AddFilter_ObjectSet(MkSet(eViaObject));
  It.AddFilter_LayerSet(AllLayers);
  It.AddFilter_Method(eProcessAll);
  V := It.FirstPCBObject;
  While V <> Nil Do Begin
    V.BeginModify;
    V.IsTenting_Top := True;
    V.IsTenting_Bottom := True;
    { History of this script, Dec 18: (1) the two flags alone changed nothing in the DRC; (2) a manual expansion
      (eCacheManual, minus the via radius) closed the TOP opening only and made the via ignore the rule;
      (3) now: the rule TentVias (IsVia, tented top + bottom, added in Design > Rules) decides, and the via's
      mask value goes back to 'from rule'. NEW here: eCacheInvalid. }
    PC := V.Cache;
    PC.SolderMaskExpansionValid := eCacheInvalid;
    V.Cache := PC;
    V.EndModify;
    N := N + 1;
    V := It.NextPCBObject;
  End;
  Board.BoardIterator_Destroy(It);
  PCBServer.PostProcess;
  Board.ViewManager_FullUpdate;
  ShowMessage('RunTentVias: ' + IntToStr(N) + ' vias tented top and bottom. Ctrl+Z undoes it. Board not saved.');
End;
