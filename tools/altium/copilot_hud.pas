{ Router copilot HUD (design/ROUTING_HITL.md, build steps 1, 2, 3 and 7).
  It writes to the board in exactly two places, each only on a button press:
  1. Accept / Accept and lock (build step 4) turns the current PENDING proposal into real tracks and vias with nets.
     It never moves or deletes existing copper, parts or text, and one Ctrl+Z takes the accepted copper off again.
  2. Show ghost / Clear ghost: the ONLY other board objects it creates or deletes are its own "ghost" tracks
  on the mechanical layer named ROUTE_PROPOSAL (no net), and only when Show ghost / Clear ghost is pressed: see the ghost preview section.
  Everything else is read-only. It reads the selection, reads route_session\state.hud and
  parts.hud (written by tools/route/copilot.py) and appends commands to route_session\commands.jsonl.
  Start the orchestrator first:  python tools/route/copilot.py --watch
  Run: File > Run Script > RouterCopilot.PrjScr > RunCopilotHud.

  RULE (found in the Step 0 spike, Altium 26.11.1): a global identifier this Altium does not know ("Undeclared
  identifier") is NOT caught by Try/Except. It leaves the script paused and blocks every script until Run > Stop.
  This file uses only global calls that have already run here: Pos Copy Length Trim IntToStr FileExists
  ExtractFilePath DateTimeToStr TimeToStr Now RunApplication TStringList PCBServer. No StrToInt, Format,
  StringReplace sets, arrays, CreateOleObject or ShellExecute. Test any new call in copilot_spike.pas first.
  Own code; github.com/pegacha/AltiumProgressHUD was read for ideas only (it has no license). }

Const HudFallbackRoot = 'C:\Users\Public\Documents\Altium\Squid-Debugger\Squid-Debugger\';
      { Colours as plain numbers (blue*65536 + green*256 + red); layout from tools/altium/hud_dfm.py (Dec 1 restyle). }
      BtnColor = 4473924;      { flat button, RGB 68,68,68 }
      PrimaryColor = 12480000; { Altium blue, RGB 0,110,190: Accept, Start copilot, active mode }
      PressColor = 3158064;    { button while pressed: darker, RGB 48,48,48 (Bjorn, Dec 1) }
      TextColor = 14474460;
      DimColor = 9868950;
      OkColor = 5288016;       { RGB 80,175,80 }
      WarnColor = 2665195;     { RGB 235,170,40 }
      FailColor = 4605148;     { RGB 220,70,70 }
      BarWidth = 444;
      PartsClosed = 24;        { secParts heights: header only / header + rows + notes }
      PartsOpen = 290;
      BrX0 = 11558.4886;    { board origin in mils: the same frame as DumpV1 / pcb_dump.txt and the zone rectangles }
      BrY0 = 3895.504;
      GhostLayerName = 'ROUTE_PROPOSAL';   { name of the mechanical layer the ghost is drawn on (compared in upper case) }
      DumpEvery = 10;       { auto dump period in timer ticks (seconds) }
      FullEvery = 30;       { every 30th dump re-reads components and pads even on the timer (placement may have changed) }

Var GRoot, GLastSel, GLastBeat, GBuf, GDumpInfo, GSch, GPartsTxt : String;   { GSch: schematic sheet picture of the first selected part }   { GDumpInfo: last dump, shown in the status line }
    GTicks, GStale, GSelMode, GColorOk, GMsgHold, GCollapsed, GBeatSeen, GPartsOpen, GNCk : Integer;
    GProposeWait, GAutoPropose, GAutoOk : Integer;
    GMode, GCurKey, GLastAutoKey : String;   { step 5: mode from state.hud, current proposal, last one auto-accepted }
    GLastSelKey : String;   { selection seen last tick: parts + '|' + pad nets }   { ticks left until a Propose can have reached the card (orchestrator runs every 1 s) }
    GBatchN, GBatchArm : Integer;   { proposals in the batch (state.hud batch_count); ticks left to confirm (0 = not armed) }
    GGhostLayer : Integer;   { layer number of the ROUTE_PROPOSAL mechanical layer, found at run time; 0 = not found }
    GGhostName : String;     { that layer's name on this board (it may have been renamed), or why it cannot be used }
    GDumpSeq, GAutoDump, GFirst, GNT, GNA, GNV, GNR, GNC : Integer;   { bridge dump: sequence, auto on/off, JSON comma state, counters }   { GMsgHold: ticks a HUD-local message stays before the state message returns }
    GDs1, GDs2, GDs3, GDs4 : String;          { datasheet URL per row }
    GLay1, GLay2, GLay3, GLay4 : String;      { layout URL per row }
    GNote1, GNote2, GNote3, GNote4 : String;  { notes per row }
    GUse1 : String;   { use text of the first row, shown in the Parts tab header }

{ ---------------------------------------------------------------- text helpers }
Function HudParentDir(P : String) : String;   { 'a\b\c\' or 'a\b\c' -> 'a\b\' }
Var I : Integer;
Begin
  I := Length(P);
  If Copy(P, I, 1) = '\' Then I := I - 1;
  While (I > 0) And (Copy(P, I, 1) <> '\') Do I := I - 1;
  Result := Copy(P, 1, I);
End;

Function HudRepoRoot(Board : IPCB_Board) : String;
Begin
  Result := '';
  If Board <> Nil Then Result := HudParentDir(ExtractFilePath(Board.FileName));
  If Not FileExists(Result + 'CLAUDE.md') Then Result := HudFallbackRoot;
End;

Function LoadText(F : String) : String;   { whole file, '' when missing or busy }
Var L : TStringList;
Begin
  Result := '';
  If Not FileExists(F) Then Exit;
  If FileExists(F + '.hudlock') Then Exit;   { copilot.py is replacing it right now: skip this read (crash found Nov 30) }
  L := TStringList.Create;
  Try
    L.LoadFromFile(F);
    Result := L.Text;
  Except
    Result := '';
  End;
  L.Free;
End;

Function PopLine : String;   { takes the first line off GBuf }
Var I : Integer;
Begin
  I := Pos(#10, GBuf);
  If I = 0 Then Begin
    Result := Trim(GBuf); GBuf := '';
  End Else Begin
    Result := Trim(Copy(GBuf, 1, I - 1));
    GBuf := Copy(GBuf, I + 1, Length(GBuf));
  End;
End;

Function Field(S : String; N : Integer) : String;   { N-th field of 'a|b|c', from 1 }
Var I, K : Integer;
Begin
  Result := '';
  For K := 2 To N Do Begin
    I := Pos('|', S);
    If I = 0 Then Exit;
    S := Copy(S, I + 1, Length(S));
  End;
  I := Pos('|', S);
  If I = 0 Then Result := S Else Result := Copy(S, 1, I - 1);
End;

Function ReplaceAll(S, Old, Repl : String) : String;
Var I : Integer;
Begin
  Result := '';
  I := Pos(Old, S);
  While I > 0 Do Begin
    Result := Result + Copy(S, 1, I - 1) + Repl;
    S := Copy(S, I + Length(Old), Length(S));
    I := Pos(Old, S);
  End;
  Result := Result + S;
End;

Function JsonEsc(S : String) : String;
Var I : Integer; Ch : String;
Begin
  Result := '';
  For I := 1 To Length(S) Do Begin
    Ch := Copy(S, I, 1);
    If Ch = '\' Then Result := Result + '\\'
    Else If Ch = '"' Then Result := Result + '\"'
    Else If Ch < ' ' Then Result := Result + ' '
    Else Result := Result + Ch;
  End;
End;

{ ---------------------------------------------------------------- commands: HUD -> orchestrator }
Procedure LocalMsg(S : String);   { shown for 4 ticks, then the orchestrator's message line comes back }
Begin
  lblMsg.Caption := S;
  GMsgHold := 4;
End;

Procedure AppendCommand(Body : String);   { Body = '"cmd":"pause"' etc.; adds id and timestamp }
Var L : TStringList; F : String;
Begin
  F := GRoot + 'route_session\commands.jsonl';
  L := TStringList.Create;
  Try
    If FileExists(F) Then L.LoadFromFile(F);
    L.Add('{"id":"H-' + IntToStr(L.Count + 1) + '","ts":"' + DateTimeToStr(Now) + '",' + Body + '}');
    L.SaveToFile(F);
    LocalMsg('sent: ' + Body);
  Except
    LocalMsg('could not write commands.jsonl (start tools/route/copilot.py once to create route_session)');
  End;
  L.Free;
End;

Function ParseInt(S : String) : Integer;   { '-123' -> -123; anything that is not a whole number -> 0 }
Var I, D, Sign : Integer;
Begin
  Result := 0; Sign := 1; S := Trim(S);
  For I := 1 To Length(S) Do Begin
    If (I = 1) And (Copy(S, 1, 1) = '-') Then Sign := -1
    Else Begin
      D := Pos(Copy(S, I, 1), '0123456789') - 1;
      If D < 0 Then Begin Result := 0; Exit; End;
      Result := Result * 10 + D;
    End;
  End;
  Result := Result * Sign;
End;

{ ---------------------------------------------------------------- state display }
Procedure SetPills(Mode : String);
Begin
  If GColorOk = 0 Then Begin   { no colours: the [ ] markers show the mode }
    If Mode = 'manual' Then pnlManual.Caption := '[ MANUAL ]' Else pnlManual.Caption := 'MANUAL';
    If Mode = 'assist' Then pnlAssist.Caption := '[ ASSIST ]' Else pnlAssist.Caption := 'ASSIST';
    If Mode = 'auto'   Then pnlAuto.Caption   := '[ AUTO ]'   Else pnlAuto.Caption   := 'AUTO';
    Exit;
  End;
  Try
    { Tag = 1 makes FlatUp restore the blue after a click on the active pill }
    If Mode = 'manual' Then Begin pnlManual.Color := PrimaryColor; pnlManual.Tag := 1; End Else Begin pnlManual.Color := BtnColor; pnlManual.Tag := 0; End;
    If Mode = 'assist' Then Begin pnlAssist.Color := PrimaryColor; pnlAssist.Tag := 1; End Else Begin pnlAssist.Color := BtnColor; pnlAssist.Tag := 0; End;
    If Mode = 'auto'   Then Begin pnlAuto.Color   := PrimaryColor; pnlAuto.Tag   := 1; End Else Begin pnlAuto.Color   := BtnColor; pnlAuto.Tag   := 0; End;
  Except
    GColorOk := 0;
  End;
End;

{ Progress bar: progress_bar is text like [###.....]; the fill panel gets the share of # in it. }
Procedure SetBar(V : String);
Var I, N, H : Integer;
Begin
  N := 0; H := 0;
  For I := 1 To Length(V) Do Begin
    If Copy(V, I, 1) = '#' Then Begin H := H + 1; N := N + 1; End
    Else If Copy(V, I, 1) = '.' Then N := N + 1;
  End;
  If N > 0 Then pnlBarFill.Width := (BarWidth * H) Div N Else pnlBarFill.Width := 0;
End;

{ One check row: coloured marker + text. N = 1..8; extra checks are counted on the last row. }
Procedure SetCheck(N : Integer; St, Tx : String);
Var M : String; C : Integer;
Begin
  If St = 'OK' Then Begin M := 'OK'; C := OkColor; End
  Else If St = 'WARN' Then Begin M := '!'; C := WarnColor; End
  Else If St = 'FAIL' Then Begin M := 'X'; C := FailColor; End
  Else If St = '' Then Begin M := ''; C := DimColor; End
  Else Begin M := '--'; C := DimColor; End;
  If N = 1 Then Begin lblCkM1.Caption := M; lblCkM1.Font.Color := C; lblCk1.Caption := Tx; End
  Else If N = 2 Then Begin lblCkM2.Caption := M; lblCkM2.Font.Color := C; lblCk2.Caption := Tx; End
  Else If N = 3 Then Begin lblCkM3.Caption := M; lblCkM3.Font.Color := C; lblCk3.Caption := Tx; End
  Else If N = 4 Then Begin lblCkM4.Caption := M; lblCkM4.Font.Color := C; lblCk4.Caption := Tx; End
  Else If N = 5 Then Begin lblCkM5.Caption := M; lblCkM5.Font.Color := C; lblCk5.Caption := Tx; End
  Else If N = 6 Then Begin lblCkM6.Caption := M; lblCkM6.Font.Color := C; lblCk6.Caption := Tx; End
  Else If N = 7 Then Begin lblCkM7.Caption := M; lblCkM7.Font.Color := C; lblCk7.Caption := Tx; End
  Else If N = 8 Then Begin lblCkM8.Caption := M; lblCkM8.Font.Color := C; lblCk8.Caption := Tx; End;
End;

{ Status strip at the very top: green = copilot.py running, amber = heartbeat stopped, red = no state at all. }
Procedure SetBeat(C : Integer);
Begin
  Try
    pnlBeat.Color := C;
  Except
  End;
End;

{ Form height = the sections' heights; Collapse keeps only the top section. Then, if the form now runs off the bottom
  of its monitor (Parts opened with the HUD low on the screen, Dec 1), it moves up just enough; never above the
  monitor's top. TForm.Monitor: checked in copilot_spike.pas SpikeMonitor first. }
Procedure FitHeight;
Var B, T : Integer;
Begin
  Try
    If GCollapsed = 1 Then CopilotHudForm.ClientHeight := secTop.Height
    Else CopilotHudForm.ClientHeight := secTop.Height + secProp.Height + secSel.Height + secParts.Height + secBoard.Height + secFoot.Height;
  Except
  End;
  Try
    B := CopilotHudForm.Monitor.Top + CopilotHudForm.Monitor.Height - 48;   { 48: room for the taskbar }
    T := CopilotHudForm.Top;
    If T + CopilotHudForm.Height > B Then T := B - CopilotHudForm.Height;
    If T < CopilotHudForm.Monitor.Top Then T := CopilotHudForm.Monitor.Top;
    If T <> CopilotHudForm.Top Then CopilotHudForm.Top := T;
  Except
  End;
End;

Procedure UpdateState;
Var T, Ln, K, V, Checks, Beat, St, Msg : String; I, HasMsg : Integer;
Begin
  T := LoadText(GRoot + 'route_session\state.hud');
  If T = '' Then Begin
    lblProgress.Caption := 'no state yet - press Start copilot';
    SetBeat(FailColor);
    Exit;
  End;
  Checks := ''; Beat := ''; Msg := ''; HasMsg := 0; GNCk := 0;
  GBuf := T;
  While GBuf <> '' Do Begin
    Ln := PopLine;
    I := Pos('=', Ln);
    If (I > 1) And (Copy(Ln, 1, 1) <> '#') Then Begin
      K := Copy(Ln, 1, I - 1);
      V := Copy(Ln, I + 1, Length(Ln));
      If K = 'mode' Then Begin SetPills(V); GMode := V; End
      Else If K = 'auto_ok' Then Begin If V = 'yes' Then GAutoOk := 1 Else GAutoOk := 0; End
      Else If K = 'current_key' Then GCurKey := V
      Else If K = 'paused' Then Begin If V = 'yes' Then lblPaused.Caption := 'PAUSED' Else lblPaused.Caption := ''; End
      Else If K = 'heartbeat' Then Beat := V
      Else If K = 'progress_text' Then lblProgress.Caption := V
      Else If K = 'progress_bar' Then SetBar(V)
      Else If K = 'owners_text' Then lblOwners.Caption := 'Owners:  ' + V
      Else If K = 'proposal_text' Then lblProp.Caption := V
      Else If K = 'batch_text' Then lblBatch.Caption := V
      Else If K = 'batch_count' Then GBatchN := ParseInt(V)
      Else If K = 'message' Then Begin Msg := V; HasMsg := 1; End
      Else If K = 'check' Then Begin
        GNCk := GNCk + 1;
        If GNCk <= 8 Then SetCheck(GNCk, Field(V, 1), Field(V, 2))
        Else SetCheck(8, 'WARN', IntToStr(GNCk - 7) + ' more checks (see state.json)');
      End;
    End;
  End;
  For I := GNCk + 1 To 8 Do SetCheck(I, '', '');
  { Found in Altium on Nov 29: state.hud carries several message= lines, and the hold was counted down once per LINE, so a
    HUD-local message (ghost cleared, NOT accepted...) vanished within a second. Now once per tick; the last line is shown. }
  { Found Dec 1: a fresh HUD showed last night's message from the old state.hud. State messages are shown only once the
    heartbeat has moved since this HUD started, i.e. copilot.py is really running now. }
  If (GLastBeat <> '-') And (Beat <> GLastBeat) Then GBeatSeen := 1;
  If GMsgHold > 0 Then GMsgHold := GMsgHold - 1
  Else If (HasMsg = 1) And (GBeatSeen = 1) Then lblMsg.Caption := Msg;
  If Beat = GLastBeat Then GStale := GStale + 1 Else GStale := 0;
  If (GProposeWait > 0) And (Beat <> GLastBeat) Then GProposeWait := GProposeWait - 1;   { counts orchestrator beats, not ticks }
  GLastBeat := Beat;
  If GStale >= 5 Then SetBeat(WarnColor) Else SetBeat(OkColor);
  If GStale >= 5 Then lblStatus.Caption := 'tick ' + IntToStr(GTicks) + ' - state not updating for ' + IntToStr(GStale) + ' s (is copilot.py --watch running?)'
  Else lblStatus.Caption := 'tick ' + IntToStr(GTicks) + ' - heartbeat ' + Beat + ' - ' + TimeToStr(Now) + GDumpInfo;
End;

{ ---------------------------------------------------------------- parts in play }
Procedure StoreRow(N : Integer; Ds, Lay, Notes : String);
Begin
  If N = 1 Then Begin GDs1 := Ds; GLay1 := Lay; GNote1 := Notes; End;
  If N = 2 Then Begin GDs2 := Ds; GLay2 := Lay; GNote2 := Notes; End;
  If N = 3 Then Begin GDs3 := Ds; GLay3 := Lay; GNote3 := Notes; End;
  If N = 4 Then Begin GDs4 := Ds; GLay4 := Lay; GNote4 := Notes; End;
End;

{ Parts tab header: '>' closed, 'v' open, plus the selection count from UpdateParts. }
Procedure PartsCaption;
Begin
  If GPartsOpen = 1 Then lblPartsHdr.Caption := 'v  ' + GPartsTxt Else lblPartsHdr.Caption := '>  ' + GPartsTxt;
End;

Procedure FillRow(N : Integer; Lbl, BDs, BCopy, BLay, BNotes : TObject; Des, Parts : String);
Var I : Integer; Ln, Part, UseTxt, Ds, Notes : String;
Begin
  Ln := '';
  If Des <> '' Then Begin
    I := Pos(#10 + Des + '|', Parts);   { every data line follows the header line, so it starts after a line feed }
    If I > 0 Then Begin
      Ln := Copy(Parts, I + 1, 6000);   { the notes field carries the routing guidance: long lines }
      I := Pos(#10, Ln);
      If I > 0 Then Ln := Copy(Ln, 1, I - 1);
      Ln := Trim(Ln);
    End;
  End;
  Part := Field(Ln, 2); UseTxt := Field(Ln, 3); Ds := Field(Ln, 4); Notes := Field(Ln, 7);
  StoreRow(N, Ds, Field(Ln, 5), Des + ' - ' + Part + ' - ' + UseTxt + #13#10 + '- ' + ReplaceAll(Notes, ' ; ', #13#10 + '- '));   { full use text: the row label is cut off by the buttons when it is long }
  If Des = '' Then Lbl.Caption := ''
  Else If Ln = '' Then Lbl.Caption := Des + '  -  not in parts.hud (rerun copilot.py)'
  Else If Ds = '' Then Lbl.Caption := Des + '  -  ' + Part + '  -  No datasheet'
  Else Lbl.Caption := Des + '  -  ' + Part;   { the use text was cut off by the buttons (Dec 1): it is in the tab header and Notes }
  If N = 1 Then GUse1 := UseTxt;
  BDs.Visible := Ds <> '';
  BCopy.Visible := Ds <> '';
  BLay.Visible := Ds <> '';
  BNotes.Visible := Notes <> '';
  If Ds <> '' Then BLay.Caption := Field(Ln, 6);
  If N = 1 Then Begin   { parts.hud fields 8 / 9: picture of the schematic sheet, and its label }
    GSch := Field(Ln, 8);
    btnSch.Visible := GSch <> '';
    If GSch <> '' Then btnSch.Caption := 'Schematic: ' + Field(Ln, 9);
  End;
End;

Procedure UpdateParts(Sel : String);   { Sel = 'U6 D7 ' }
Var Parts, D1, D2, D3, D4, Skip : String; I, K : Integer;
Begin
  Parts := LoadText(GRoot + 'route_session\parts.hud');
  GBuf := ReplaceAll(Trim(Sel), ' ', #10);
  D1 := PopLine; D2 := PopLine; D3 := PopLine; D4 := PopLine;
  FillRow(1, lblPart1, btnDs1, btnCopy1, btnLay1, btnNotes1, D1, Parts);
  FillRow(2, lblPart2, btnDs2, btnCopy2, btnLay2, btnNotes2, D2, Parts);
  FillRow(3, lblPart3, btnDs3, btnCopy3, btnLay3, btnNotes3, D3, Parts);
  FillRow(4, lblPart4, btnDs4, btnCopy4, btnLay4, btnNotes4, D4, Parts);
  I := 0;
  While GBuf <> '' Do Begin Skip := PopLine; I := I + 1; End;
  If I > 0 Then lblMore.Caption := '+ ' + IntToStr(I) + ' more (first 4 shown)' Else lblMore.Caption := '';
  { the tab header counts the selection, so it is useful while the tab is closed }
  K := I;
  If D1 <> '' Then K := K + 1;
  If D2 <> '' Then K := K + 1;
  If D3 <> '' Then K := K + 1;
  If D4 <> '' Then K := K + 1;
  If K = 0 Then GPartsTxt := 'PARTS IN PLAY  (select a part)'
  Else If (K = 1) And (GUse1 <> '') Then GPartsTxt := 'PARTS IN PLAY  (' + D1 + ' - ' + GUse1 + ')'
  Else If K = 1 Then GPartsTxt := 'PARTS IN PLAY  (' + D1 + ')'
  Else GPartsTxt := 'PARTS IN PLAY  (' + IntToStr(K) + ' selected)';
  PartsCaption;
  If (D1 <> '') And (D2 = '') Then lblNotes.Caption := GNote1   { one part selected: show its routing guidance at once }
  Else lblNotes.Caption := '';
  If (D1 <> '') And (Parts = '') Then lblMore.Caption := 'parts.hud not found - run: python tools/route/copilot.py';
End;

Function HudSelFast(Board : IPCB_Board) : String;
Var I : Integer; O : IPCB_Primitive; N : String;
Begin
  Result := '';
  For I := 0 To Board.SelectecObjectCount - 1 Do Begin
    O := Board.SelectecObject[I];
    N := '';
    If O.ObjectId = eComponentObject Then N := O.Name.Text
    Else If (O.ObjectId = eComponentBodyObject) And O.InComponent Then N := O.Component.Name.Text   { 3D view: a click selects the body }
    Else If (O.ObjectId = ePadObject) And O.InComponent Then N := O.Component.Name.Text;             { a pad: show its part }
    If (N <> '') And (Pos(' ' + N + ' ', ' ' + Result) = 0) Then Result := Result + N + ' ';
  End;
End;

Function HudSelIter(Board : IPCB_Board) : String;   { fallback; sees nothing for 3D-view clicks }
Var It : IPCB_BoardIterator; C : IPCB_Component;
Begin
  Result := '';
  It := Board.BoardIterator_Create;
  It.AddFilter_ObjectSet(MkSet(eComponentObject));
  It.AddFilter_LayerSet(AllLayers);
  It.AddFilter_Method(eProcessAll);
  C := It.FirstPCBObject;
  While C <> Nil Do Begin
    If C.Selected Then Result := Result + C.Name.Text + ' ';
    C := It.NextPCBObject;
  End;
  Board.BoardIterator_Destroy(It);
End;

Function HudSelection(Board : IPCB_Board) : String;
Begin
  Result := '';
  If GSelMode = 0 Then Begin
    Try
      Result := HudSelFast(Board);
    Except
      GSelMode := 1;
    End;
  End;
  If GSelMode = 1 Then Result := HudSelIter(Board);
End;

{ ---------------------------------------------------------------- bridge dump (READ-ONLY; ROUTING_HITL.md build step 2)
  Writes route_session\board_dump.json: components, pads, copper (tracks, arcs, vias, fills/regions/polygons by box)
  and Altium's ratsnest lines (= unrouted connections). tools/route/bridge.py documents the format and reads it.
  It creates, moves and deletes nothing on the board.
  Already run in this Altium by place_v1.pas: eTrackObject eArcObject eViaObject eFillObject eRegionObject ePolyObject
  eTopLayer eBottomLayer eMidLayer1 eMidLayer2, InComponent, Width, x1, Size, HoleSize, BoundingRectangle,
  CoordToMils, Layer2String, Round, FloatToStr, ShowMessage.
  NEW here (test once before trusting): eConnectionObject, the arc properties, the track end x2/y1/y2.
  The connections part runs LAST and bridge_log.txt gets a line before and after it, so a freeze there is visible. }
Function BM(V : Integer; Ref : Double) : String;   { coordinate -> mils, 2 decimals, relative to Ref }
Begin
  Result := FloatToStr(Round((CoordToMils(V) - Ref) * 100) / 100);
End;

Function BNet(O : IPCB_Primitive) : String;
Begin
  Result := '';
  If O.Net <> Nil Then Result := JsonEsc(O.Net.Name);
End;

Function BInC(O : IPCB_Primitive) : String;   { 1 = belongs to a footprint }
Begin
  If O.InComponent Then Result := '1' Else Result := '0';
End;

Function BLead : String;   { comma before every array item except the first }
Begin
  If GFirst = 1 Then Begin Result := ''; GFirst := 0; End Else Result := ',';
End;

Function BBox(Rc : TCoordRect) : String;
Begin
  Result := '"x1":' + BM(Rc.Left, BrX0) + ',"y1":' + BM(Rc.Bottom, BrY0) + ',"x2":' + BM(Rc.Right, BrX0) + ',"y2":' + BM(Rc.Top, BrY0);
End;

{ Found in Altium on Nov 29: once a through-hole pad connects to an internal plane, Pd.BoundingRectangle grows by the
  plane relief (about 10 mil per side). P3-5 and P3-6 then overlapped, counted as already joined, and the total went
  from 369 to 368; the clearance check also saw fatter pads. The box is now built from the pad's own copper size:
  x, y, TopXSize, TopYSize, Rotation (all already run here by place_v1.pas ProbePads). At 90 / 270 degrees X and Y
  swap; at any other angle the larger size is used both ways (slightly strict, never too small). }
Function PadBox(Pd : IPCB_Pad) : String;
Var HX, HY, R : Integer;
Begin
  HX := Pd.TopXSize Div 2; HY := Pd.TopYSize Div 2;
  R := Round(Pd.Rotation) Mod 180; If R < 0 Then R := R + 180;
  If R = 90 Then Begin R := HX; HX := HY; HY := R; End
  Else If R <> 0 Then Begin
    If HY > HX Then HX := HY Else HY := HX;
  End;
  Result := '"x1":' + BM(Pd.x - HX, BrX0) + ',"y1":' + BM(Pd.y - HY, BrY0) + ',"x2":' + BM(Pd.x + HX, BrX0) + ',"y2":' + BM(Pd.y + HY, BrY0);
End;

Function PadShape(Pd : IPCB_Pad) : String;   { Pd.TopShape as a number (1 = Round); '0' when this Altium has no such property }
Begin
  Result := '0';
  Try
    Result := IntToStr(Pd.TopShape);
  Except
    Result := '0';
  End;
End;

Function BIter(Board : IPCB_Board; Kind : Integer; Copper : Boolean) : IPCB_BoardIterator;
Var It : IPCB_BoardIterator;
Begin
  It := Board.BoardIterator_Create;
  It.AddFilter_ObjectSet(MkSet(Kind));
  If Copper Then It.AddFilter_LayerSet(MkSet(eTopLayer, eBottomLayer, eMidLayer1, eMidLayer2))
  Else It.AddFilter_LayerSet(AllLayers);
  It.AddFilter_Method(eProcessAll);
  Result := It;
End;

Procedure BLog(Msg : String);
Var L : TStringList; F : String;
Begin
  F := GRoot + 'route_session\bridge_log.txt';
  L := TStringList.Create;
  Try
    If FileExists(F) Then L.LoadFromFile(F);
    L.Add(DateTimeToStr(Now) + '  ' + Msg);
    L.SaveToFile(F);
  Except
  End;
  L.Free;
End;

Procedure BComponents(Board : IPCB_Board; S, P : TStringList);   { S gets the components, P the pads }
Var It : IPCB_BoardIterator; C : IPCB_Component; G : IPCB_GroupIterator; Pd : IPCB_Pad; N, D, Lead : String; FirstPad : Integer;
Begin
  FirstPad := 1;
  It := BIter(Board, eComponentObject, False);
  C := It.FirstPCBObject;
  While C <> Nil Do Begin
    D := JsonEsc(C.Name.Text);
    S.Add(BLead + '{"d":"' + D + '","l":"' + Layer2String(C.Layer) + '","fp":"' + JsonEsc(C.Pattern) + '","cm":"' + JsonEsc(C.Comment.Text) + '"}');
    G := C.GroupIterator_Create;
    G.AddFilter_ObjectSet(MkSet(ePadObject));
    Pd := G.FirstPCBObject;
    While Pd <> Nil Do Begin
      N := ''; If Pd.Net <> Nil Then N := JsonEsc(Pd.Net.Name);
      If FirstPad = 1 Then Begin Lead := ''; FirstPad := 0; End Else Lead := ',';
      P.Add(Lead + '{"d":"' + D + '","p":"' + JsonEsc(Pd.Name) + '","l":"' + Layer2String(Pd.Layer) + '",' + PadBox(Pd) + ',"sh":' + PadShape(Pd) + ',"n":"' + N + '"}');
      Pd := G.NextPCBObject;
    End;
    C.GroupIterator_Destroy(G);
    C := It.NextPCBObject;
  End;
  Board.BoardIterator_Destroy(It);
End;

Procedure BTracks(Board : IPCB_Board; S : TStringList);
Var It : IPCB_BoardIterator; O : IPCB_Track;
Begin
  It := BIter(Board, eTrackObject, True);
  O := It.FirstPCBObject;
  While O <> Nil Do Begin
    S.Add(BLead + '{"n":"' + BNet(O) + '","l":"' + Layer2String(O.Layer) + '","x1":' + BM(O.x1, BrX0) + ',"y1":' + BM(O.y1, BrY0)
      + ',"x2":' + BM(O.x2, BrX0) + ',"y2":' + BM(O.y2, BrY0) + ',"w":' + BM(O.Width, 0) + ',"c":' + BInC(O) + '}');
    If Not O.InComponent Then GNT := GNT + 1;
    O := It.NextPCBObject;
  End;
  Board.BoardIterator_Destroy(It);
End;

Procedure BArcs(Board : IPCB_Board; S : TStringList);
Var It : IPCB_BoardIterator; O : IPCB_Arc;
Begin
  It := BIter(Board, eArcObject, True);
  O := It.FirstPCBObject;
  While O <> Nil Do Begin
    S.Add(BLead + '{"n":"' + BNet(O) + '","l":"' + Layer2String(O.Layer) + '","xc":' + BM(O.XCenter, BrX0) + ',"yc":' + BM(O.YCenter, BrY0)
      + ',"r":' + BM(O.Radius, 0) + ',"a1":' + FloatToStr(Round(O.StartAngle * 100) / 100) + ',"a2":' + FloatToStr(Round(O.EndAngle * 100) / 100)
      + ',"w":' + BM(O.LineWidth, 0) + ',"c":' + BInC(O) + '}');
    If Not O.InComponent Then GNA := GNA + 1;
    O := It.NextPCBObject;
  End;
  Board.BoardIterator_Destroy(It);
End;

Procedure BVias(Board : IPCB_Board; S : TStringList);
Var It : IPCB_BoardIterator; O : IPCB_Via;
Begin
  It := BIter(Board, eViaObject, False);
  O := It.FirstPCBObject;
  While O <> Nil Do Begin
    S.Add(BLead + '{"n":"' + BNet(O) + '","x":' + BM(O.x, BrX0) + ',"y":' + BM(O.y, BrY0) + ',"d":' + BM(O.Size, 0) + ',"h":' + BM(O.HoleSize, 0) + ',"c":' + BInC(O) + '}');
    If Not O.InComponent Then GNV := GNV + 1;
    O := It.NextPCBObject;
  End;
  Board.BoardIterator_Destroy(It);
End;

Procedure BAreas(Board : IPCB_Board; S : TStringList; Kind : Integer; KindName : String);   { copper fills, regions, polygon pours: box only }
Var It : IPCB_BoardIterator; O : IPCB_Primitive;
Begin
  It := BIter(Board, Kind, True);
  O := It.FirstPCBObject;
  While O <> Nil Do Begin
    S.Add(BLead + '{"k":"' + KindName + '","n":"' + BNet(O) + '","l":"' + Layer2String(O.Layer) + '",' + BBox(O.BoundingRectangle) + ',"c":' + BInC(O) + '}');
    If Not O.InComponent Then GNR := GNR + 1;
    O := It.NextPCBObject;
  End;
  Board.BoardIterator_Destroy(It);
End;

Procedure BConnections(Board : IPCB_Board; S : TStringList);   { ratsnest lines: one per connection still unrouted }
Var It : IPCB_BoardIterator; O : IPCB_Primitive;
Begin
  It := BIter(Board, eConnectionObject, False);
  O := It.FirstPCBObject;
  While O <> Nil Do Begin
    S.Add(BLead + '{"n":"' + BNet(O) + '"}');
    GNC := GNC + 1;
    O := It.NextPCBObject;
  End;
  Board.BoardIterator_Destroy(It);
End;

{ WithPads = False leaves components and pads out (two empty lists): they change only when placement changes, and
  tools/route/copilot.py then uses the pads of the last full dump (route_session\pads_cache.json). }
Function BridgeDump(Board : IPCB_Board; WithPads : Boolean) : String;   { returns a one-line summary; '' when the file could not be written }
Var S, P : TStringList; Err, Kind : String; T0 : Double; Ms, MsPads : Integer;
Begin
  Result := '';
  T0 := Now;
  GDumpSeq := GDumpSeq + 1;
  GNT := 0; GNA := 0; GNV := 0; GNR := 0; GNC := 0; Err := '';
  S := TStringList.Create;
  P := TStringList.Create;
  S.Add('{"schema":1,"seq":' + IntToStr(GDumpSeq) + ',"time":"' + DateTimeToStr(Now) + '","board":"' + JsonEsc(Board.FileName) + '",');
  S.Add('"components":['); GFirst := 1;
  If WithPads Then Begin
    Try BComponents(Board, S, P); Except Err := Err + 'components '; End;
  End;
  S.Add('],');
  S.Add('"pads":[');
  S.Add(P.Text);
  S.Add('],');
  P.Free;
  MsPads := Round((Now - T0) * 86400000);
  S.Add('"tracks":['); GFirst := 1;
  Try BTracks(Board, S); Except Err := Err + 'tracks '; End;
  S.Add('],');
  S.Add('"arcs":['); GFirst := 1;
  Try BArcs(Board, S); Except Err := Err + 'arcs '; End;
  S.Add('],');
  S.Add('"vias":['); GFirst := 1;
  Try BVias(Board, S); Except Err := Err + 'vias '; End;
  S.Add('],');
  S.Add('"areas":['); GFirst := 1;
  Try BAreas(Board, S, eFillObject, 'fill'); Except Err := Err + 'fills '; End;
  Try BAreas(Board, S, eRegionObject, 'region'); Except Err := Err + 'regions '; End;
  Try BAreas(Board, S, ePolyObject, 'poly'); Except Err := Err + 'polygons '; End;
  S.Add('],');
  If GDumpSeq = 1 Then BLog('dump 1: copper read (' + IntToStr(GNT) + ' tracks, ' + IntToStr(GNV) + ' vias), reading connections (eConnectionObject) next');
  S.Add('"connections":['); GFirst := 1;
  Try BConnections(Board, S); Except Err := Err + 'connections '; End;
  S.Add('],');
  If GDumpSeq = 1 Then BLog('dump 1: connections read (' + IntToStr(GNC) + '), errors: [' + Err + ']');
  Ms := Round((Now - T0) * 86400000);
  If WithPads Then Kind := 'full' Else Kind := 'copper';
  S.Add('"errors":"' + Err + '","kind":"' + Kind + '","ms_pads":' + IntToStr(MsPads) + ',"ms":' + IntToStr(Ms) + '}');
  Try
    S.SaveToFile(GRoot + 'route_session\board_dump.json');
    GDumpInfo := ' - dump ' + IntToStr(GDumpSeq) + ' ' + TimeToStr(Now) + ' (' + IntToStr(Ms) + ' ms)';
    Result := Kind + ' dump ' + IntToStr(GDumpSeq) + ': ' + IntToStr(GNT) + ' tracks, ' + IntToStr(GNA) + ' arcs, ' + IntToStr(GNV) + ' vias, '
      + IntToStr(GNR) + ' areas, ' + IntToStr(GNC) + ' unrouted, ' + IntToStr(Ms) + ' ms';
    If Err <> '' Then Result := Result + ' - SKIPPED: ' + Err;
  Except
    Result := '';
  End;
  S.Free;
End;

Procedure DoDump(Loud : Boolean);   { Loud = the button: always report; quiet = the timer: report only problems }
Var Board : IPCB_Board; R : String;
Begin
  Board := PCBServer.GetCurrentPCBBoard;
  If Board = Nil Then Begin If Loud Then LocalMsg('no PCB document active: nothing dumped'); Exit; End;
  R := BridgeDump(Board, Loud Or (GDumpSeq = 0) Or ((GDumpSeq + 1) Mod FullEvery = 0));   { button, first dump and every FullEvery-th: with pads }
  If R = '' Then LocalMsg('could not write board_dump.json (start tools/route/copilot.py once to create route_session)')
  Else If Loud Or (Pos('SKIPPED', R) > 0) Then LocalMsg(R);
End;

{ ---------------------------------------------------------------- ghost preview (ROUTING_HITL.md build step 3)
  THE ONLY PART OF THIS FILE THAT WRITES TO THE BOARD. Show ghost draws the current proposal (route_session\preview.hud,
  written by tools/route/copilot.py) as plain tracks on the ROUTE_PROPOSAL mechanical layer: no net, no copper, no electrical effect.
  The layer is the copilot's own, so Clear ghost removes every free track on it (preview_drawn.txt is only a record)
  and nothing else, so anything else on that layer is safe. Each draw / clear is one undo step (Ctrl+Z).
  The board tab shows as modified afterwards: clear the ghost before saving the board.
  Already run in this Altium by place_v1.pas: PCBObjectFactory(eTrackObject, eNoDimension, eCreate_Default), AddPCBObject,
  RemovePCBObject via TInterfaceList, PreProcess / PostProcess, ViewManager_FullUpdate, MkSet of a layer variable.
  No eMechanical.. constant (never run here): the layer is looked up by name, see FindGhostLayer.
  No StrToInt (never run here): ParseInt below reads digits with Pos. }
{ The ghost goes on a mechanical layer of its own, found by NAME: ROUTE_PROPOSAL (Bjorn's choice, Nov 29, after the
  first test showed that Mechanical 15 is this board's "Top Courtyard"). The user adds and names that layer in
  View Configuration; the HUD never creates, renames or enables a layer, and it draws on no other layer.
  Found in Altium on Nov 29: Layer2String(1..120) does not return the mechanical layers of this board, so they are
  read with the calls place_v1.pas already runs here: LayerUtils.MechanicalLayer, Board.LayerStack_V7.LayerObject_V7[],
  .MechanicalLayerEnabled, .Name. UpperCase is used by place_v1.pas too. }
Function FindGhostLayer : Integer;   { layer number of the enabled mechanical layer named ROUTE_PROPOSAL; 0 = none }
Var Board : IPCB_Board; K, L : Integer; MO : IPCB_LayerObject_V7; Nm : String;
Begin
  Result := 0; GGhostName := 'no mechanical layer is named ' + GhostLayerName;
  Board := PCBServer.GetCurrentPCBBoard;
  If Board = Nil Then Exit;
  For K := 1 To 32 Do Begin
    Nm := '';
    Try
      L := LayerUtils.MechanicalLayer(K);
      MO := Board.LayerStack_V7.LayerObject_V7[L];
      If MO <> Nil Then Nm := UpperCase(Trim(MO.Name));
    Except
      Nm := '';
    End;
    If Nm = GhostLayerName Then Begin
      If MO.MechanicalLayerEnabled Then Begin
        Result := L; GGhostName := GhostLayerName + ', mechanical ' + IntToStr(K);
      End Else GGhostName := GhostLayerName + ' is mechanical ' + IntToStr(K) + ' but not enabled';
      Exit;
    End;
  End;
End;

Function GhostKey(O : IPCB_Track) : String;   { exact internal coordinates: how Clear ghost recognises its own tracks }
Begin
  Result := '<' + IntToStr(O.x1) + ',' + IntToStr(O.y1) + ',' + IntToStr(O.x2) + ',' + IntToStr(O.y2) + '>';
End;

Procedure SaveGhostList(L : TStringList);
Begin
  Try
    L.SaveToFile(GRoot + 'route_session\preview_drawn.txt');
  Except
  End;
End;

Function GhostClear(Board : IPCB_Board) : Integer;   { removes every free track on the ROUTE_PROPOSAL layer; returns how many }
Var It : IPCB_BoardIterator; O : IPCB_Track; Lst : TInterfaceList; I : Integer; Empty : TStringList;
Begin
  Result := 0;
  If GGhostLayer = 0 Then Exit;
  { ROUTE_PROPOSAL is the copilot's own layer (found by name), so everything free on it is a ghost. Until Nov 29 only
    the tracks listed in preview_drawn.txt were removed; that left ghosts behind which an undo (Ctrl+Z) had brought
    back, because Clear then removed 0 of them. Footprint tracks (InComponent) are never touched.
    Found in Altium on Nov 29: mechanical layers above 16 have large layer numbers (mechanical 21 = 67108885) that do not
    fit a classic layer set; with AddFilter_LayerSet the iterator returns no track on such a layer. With NO layer
    filter it returns every track and O.Layer gives the real number, so the layer is compared here. }
  Lst := TInterfaceList.Create;
  It := Board.BoardIterator_Create;
  It.AddFilter_ObjectSet(MkSet(eTrackObject));
  It.AddFilter_Method(eProcessAll);
  O := It.FirstPCBObject;
  While O <> Nil Do Begin
    If (O.Layer = GGhostLayer) And (Not O.InComponent) Then Lst.Add(O);
    O := It.NextPCBObject;
  End;
  Board.BoardIterator_Destroy(It);
  If Lst.Count > 0 Then Begin
    PCBServer.PreProcess;
    For I := 0 To Lst.Count - 1 Do Board.RemovePCBObject(Lst.Items[I]);
    PCBServer.PostProcess;
  End;
  Result := Lst.Count;
  Lst.Free;
  Empty := TStringList.Create;
  Empty.Add('# ghost tracks drawn by the router copilot on ROUTE_PROPOSAL (none at the moment)');
  SaveGhostList(Empty);
  Empty.Free;
End;

{ Bug found by Bjorn, Nov 30: he moved ghost lines by hand, pressed Accept, and got the ORIGINAL route, because
  Accept places what apply.hud says, not what is drawn. Accept and Accept batch now refuse while the ghost on
  ROUTE_PROPOSAL differs from what Show ghost drew (preview_drawn.txt): a line moved, added or deleted.
  Returns '' when the ghost is untouched or not shown, else the reason. }
Function GhostEditedReason(Board : IPCB_Board) : String;
Var Reg : String; It : IPCB_BoardIterator; O : IPCB_Track; NOnLayer, NMatch, NListed, I : Integer;
Begin
  Result := '';
  If GGhostLayer = 0 Then GGhostLayer := FindGhostLayer;
  If GGhostLayer = 0 Then Exit;
  Reg := LoadText(GRoot + 'route_session\preview_drawn.txt');
  NListed := 0;
  For I := 1 To Length(Reg) Do If Copy(Reg, I, 1) = '<' Then NListed := NListed + 1;
  NOnLayer := 0; NMatch := 0;
  It := Board.BoardIterator_Create;
  It.AddFilter_ObjectSet(MkSet(eTrackObject));   { no layer filter: it returns nothing on mechanical layers above 16 }
  It.AddFilter_Method(eProcessAll);
  O := It.FirstPCBObject;
  While O <> Nil Do Begin
    If (O.Layer = GGhostLayer) And (Not O.InComponent) Then Begin
      NOnLayer := NOnLayer + 1;
      If Pos(GhostKey(O), Reg) > 0 Then NMatch := NMatch + 1;
    End;
    O := It.NextPCBObject;
  End;
  Board.BoardIterator_Destroy(It);
  If NOnLayer = 0 Then Exit;                                   { no ghost shown: nothing to compare }
  If (NMatch = NOnLayer) And (NOnLayer = NListed) Then Exit;   { exactly what Show ghost drew }
  Result := 'the ghost was changed by hand (' + IntToStr(NOnLayer - NMatch) + ' of ' + IntToStr(NOnLayer) +
    ' lines moved or added, ' + IntToStr(NListed - NMatch) + ' missing)';
End;

Function GhostEditRefusal(Board : IPCB_Board) : String;   { the HUD message when Accept must not go ahead, else '' }
Var R : String;
Begin
  Result := '';
  Try
    R := GhostEditedReason(Board);
  Except
    R := '';
  End;
  If R <> '' Then Result := 'NOT accepted: ' + R + '. Accept would place the ORIGINAL route, not your edit. ' +
    'Clear ghost + Show ghost to go back, or Accept the original and then move the copper (the net becomes yours).';
End;

Function GhostDraw(Board : IPCB_Board) : String;   { returns the message for the HUD }
Var T, Ln, V, Id : String; Reg : TStringList; Tr : IPCB_Track; N, Old : Integer;
Begin
  If GGhostLayer = 0 Then GGhostLayer := FindGhostLayer;
  If GGhostLayer = 0 Then Begin Result := 'nothing drawn: ' + GGhostName + ' (View Configuration)'; Exit; End;
  T := LoadText(GRoot + 'route_session\preview.hud');
  If Pos('seg=', T) = 0 Then Begin Result := 'no proposal to draw (is copilot.py running, and is there a proposal?)'; Exit; End;
  Old := GhostClear(Board);
  Reg := TStringList.Create;
  Reg.Add('# ghost tracks last drawn by the router copilot on ROUTE_PROPOSAL (a record; Clear ghost empties the whole layer)');
  N := 0; Id := '';
  PCBServer.PreProcess;
  GBuf := T;
  While (GBuf <> '') And (N < 5000) Do Begin
    Ln := PopLine;
    If Copy(Ln, 1, 3) = 'id=' Then Id := Copy(Ln, 4, Length(Ln));
    If Copy(Ln, 1, 4) = 'seg=' Then Begin
      V := Copy(Ln, 5, Length(Ln));
      Tr := PCBServer.PCBObjectFactory(eTrackObject, eNoDimension, eCreate_Default);
      Tr.Layer := GGhostLayer;
      Tr.x1 := ParseInt(Field(V, 1)); Tr.y1 := ParseInt(Field(V, 2));
      Tr.x2 := ParseInt(Field(V, 3)); Tr.y2 := ParseInt(Field(V, 4));
      Tr.Width := ParseInt(Field(V, 5));
      Board.AddPCBObject(Tr);
      Reg.Add(GhostKey(Tr));
      N := N + 1;
    End;
  End;
  GBuf := '';
  PCBServer.PostProcess;
  Board.ViewManager_FullUpdate;
  SaveGhostList(Reg);
  Reg.Free;
  Result := Id + ': ' + IntToStr(N) + ' ghost lines on ' + GGhostName;   { kept short: the message line is 454 px wide }
  If Old > 0 Then Result := Result + ', replaced ' + IntToStr(Old);
End;

{ ---------------------------------------------------------------- accept: proposal -> real copper (ROUTING_HITL.md build step 4)
  THE ONLY PART OF THIS FILE THAT CREATES COPPER. It runs only from the Accept buttons and creates exactly the tracks and
  vias listed in route_session\apply.hud, which tools/route/copilot.py writes ONLY for a pending proposal (not blocked:
  no LOCKED net, width / zone / clearance checks passed). It deletes and moves nothing that was on the board before.
  If anything fails half-way, every object created so far is removed again, so an Accept is all or nothing.
  The accepted copper is one undo step, and the last one: one Ctrl+Z removes it.
  Already run in this Altium: PCBObjectFactory(eTrackObject ...), AddPCBObject, RemovePCBObject via TInterfaceList,
  PreProcess / PostProcess, component -> pad iteration, Pd.Net, eTopLayer / eBottomLayer.
  NEW here (confirm in the test): assigning Tr.Net, creating a via (eViaObject factory, LowLayer / HighLayer),
  Board.AnalyzeNet (asked for so the ratsnest follows; if this Altium does not have it the Accept still stands
  and the message says so). }
Function FindNet(Board : IPCB_Board; Nm : String) : IPCB_Net;   { the net object, taken from a pad on that net; Nil if none }
Var It : IPCB_BoardIterator; C : IPCB_Component; G : IPCB_GroupIterator; Pd : IPCB_Pad;
Begin
  Result := Nil;
  It := BIter(Board, eComponentObject, False);
  C := It.FirstPCBObject;
  While (C <> Nil) And (Result = Nil) Do Begin
    G := C.GroupIterator_Create;
    G.AddFilter_ObjectSet(MkSet(ePadObject));
    Pd := G.FirstPCBObject;
    While (Pd <> Nil) And (Result = Nil) Do Begin
      If Pd.Net <> Nil Then Begin
        If Pd.Net.Name = Nm Then Result := Pd.Net;
      End;
      Pd := G.NextPCBObject;
    End;
    C.GroupIterator_Destroy(G);
    C := It.NextPCBObject;
  End;
  Board.BoardIterator_Destroy(It);
End;

Function AcceptApply(Board : IPCB_Board; Lock : Boolean) : String;   { returns the message for the HUD }
Var T, Ln, V, Id, Nm, LastNm, Fail, Note, LockTxt : String; Net : IPCB_Net; Tr : IPCB_Track; Vi : IPCB_Via;
    Lst : TInterfaceList; NT, NV, I : Integer;
Begin
  T := LoadText(GRoot + 'route_session\apply.hud');
  If (Pos('trk=', T) = 0) And (Pos('via=', T) = 0) Then Begin
    If Pos('status=blocked', T) > 0 Then Result := 'NOT accepted: the proposal is BLOCKED (see the card)'
    Else Result := 'nothing to accept (no pending proposal; is copilot.py running?)';
    Exit;
  End;
  { The ghost is cleared BEFORE the copper is made, as an undo step of its own. So the copper is the last step:
    ONE Ctrl+Z takes exactly the accepted copper off and leaves the ghost cleared. (Found Nov 29: clearing after the
    copper made the first Ctrl+Z bring the ghost back and only the second remove the copper.) }
  Try
    If GGhostLayer = 0 Then GGhostLayer := FindGhostLayer;
    I := GhostClear(Board);
  Except
  End;
  Lst := TInterfaceList.Create;
  NT := 0; NV := 0; Id := ''; LastNm := ''; Fail := ''; Note := ''; Net := Nil;
  PCBServer.PreProcess;
  Try
    GBuf := T;
    While (GBuf <> '') And (Fail = '') Do Begin
      Ln := PopLine;
      If Copy(Ln, 1, 3) = 'id=' Then Id := Copy(Ln, 4, Length(Ln));
      If (Copy(Ln, 1, 4) = 'trk=') Or (Copy(Ln, 1, 4) = 'via=') Then Begin
        V := Copy(Ln, 5, Length(Ln));
        Nm := Field(V, 1);
        If Nm <> LastNm Then Begin Net := FindNet(Board, Nm); LastNm := Nm; End;
        If Net = Nil Then Fail := 'net ' + Nm + ' has no pad on this board'
        Else If Copy(Ln, 1, 4) = 'trk=' Then Begin
          Tr := PCBServer.PCBObjectFactory(eTrackObject, eNoDimension, eCreate_Default);
          If Field(V, 2) = 'B' Then Tr.Layer := eBottomLayer Else Tr.Layer := eTopLayer;
          Tr.x1 := ParseInt(Field(V, 3)); Tr.y1 := ParseInt(Field(V, 4));
          Tr.x2 := ParseInt(Field(V, 5)); Tr.y2 := ParseInt(Field(V, 6));
          Tr.Width := ParseInt(Field(V, 7));
          Tr.Net := Net;
          Board.AddPCBObject(Tr);
          Lst.Add(Tr);
          NT := NT + 1;
        End Else Begin
          Vi := PCBServer.PCBObjectFactory(eViaObject, eNoDimension, eCreate_Default);
          Vi.x := ParseInt(Field(V, 2)); Vi.y := ParseInt(Field(V, 3));
          Vi.Size := ParseInt(Field(V, 4)); Vi.HoleSize := ParseInt(Field(V, 5));
          Vi.LowLayer := eTopLayer; Vi.HighLayer := eBottomLayer;
          Vi.Net := Net;
          Board.AddPCBObject(Vi);
          Lst.Add(Vi);
          NV := NV + 1;
        End;
      End;
    End;
  Except
    Fail := 'Altium raised an error after ' + IntToStr(NT) + ' tracks and ' + IntToStr(NV) + ' vias';
  End;
  GBuf := '';
  If Fail <> '' Then Begin
    Try
      For I := 0 To Lst.Count - 1 Do Board.RemovePCBObject(Lst.Items[I]);
    Except
      Fail := Fail + ' - AND the clean-up failed: press Ctrl+Z';
    End;
  End Else If Net <> Nil Then Begin
    Try
      Board.AnalyzeNet(Net);
    Except
      Note := ' (ratsnest not refreshed: Board.AnalyzeNet is not available)';
    End;
  End;
  PCBServer.PostProcess;
  Board.ViewManager_FullUpdate;
  Lst.Free;
  If Fail <> '' Then Begin Result := 'NOT accepted: ' + Fail + '. Nothing was left on the board.'; Exit; End;
  If Lock Then LockTxt := 'true' Else LockTxt := 'false';
  AppendCommand('"cmd":"accept","proposal":"' + JsonEsc(Id) + '","lock":' + LockTxt);
  DoDump(False);   { so the orchestrator sees the new copper together with the accept command }
  Result := 'ACCEPTED ' + Id + ': ' + IntToStr(NT) + ' tracks, ' + IntToStr(NV) + ' vias are copper now' + Note;
End;

Function CurrentProposalId : String;
Var T, Ln : String;
Begin
  Result := '';
  T := LoadText(GRoot + 'route_session\apply.hud');
  GBuf := T;
  While GBuf <> '' Do Begin
    Ln := PopLine;
    If Copy(Ln, 1, 3) = 'id=' Then Begin Result := Copy(Ln, 4, Length(Ln)); GBuf := ''; End;
  End;
End;

{ Nets of the selected PADS, as a JSON list body ('"NET1","NET2"'); '' when no pad is selected (Bjorn, Nov 30:
  "select a pad and route just that one"; selecting the part proposes every net of it). }
Function SelectedPadNets : String;
Var Board : IPCB_Board; I : Integer; O : IPCB_Primitive; N : String;
Begin
  Result := '';
  Board := PCBServer.GetCurrentPCBBoard;
  If Board = Nil Then Exit;
  For I := 0 To Board.SelectecObjectCount - 1 Do Begin
    O := Board.SelectecObject[I];
    If O.ObjectId = ePadObject Then Begin
      N := '';
      If O.Net <> Nil Then N := O.Net.Name;
      If (N <> '') And (Pos('"' + JsonEsc(N) + '"', Result) = 0) Then Begin
        If Result <> '' Then Result := Result + ',';
        Result := Result + '"' + JsonEsc(N) + '"';
      End;
    End;
  End;
End;

{ Auto propose (Bjorn, Nov 30: "selecting a part or pad should propose it; then I decide on the ghost"). Called by
  the timer when the selection changes, and by the Propose button. Selected pads: exactly their nets; otherwise the
  selected parts (at most 4). Clears the previous proposal's ghost so it cannot be mistaken for the new one. }
Function DoPropose(Quiet : Boolean) : Boolean;
Var D, Parts, PadNets, Body, What : String; N, K : Integer; Board : IPCB_Board;
Begin
  Result := False;
  PadNets := '';
  Try
    PadNets := SelectedPadNets;
  Except
    PadNets := '';
  End;
  Body := ''; What := '';
  If PadNets <> '' Then Begin
    Body := '"cmd":"propose","nets":[' + PadNets + ']';
    What := 'pad net(s) ' + ReplaceAll(PadNets, '"', '');
  End Else Begin
    Parts := ''; N := 0;
    GBuf := ReplaceAll(Trim(GLastSel), ' ', #10);
    While (GBuf <> '') And (N < 4) Do Begin
      D := PopLine;
      If (D <> '') And (D <> '-') Then Begin
        If Parts <> '' Then Parts := Parts + ',';
        Parts := Parts + '"' + JsonEsc(D) + '"';
        N := N + 1;
      End;
    End;
    GBuf := '';
    If N > 0 Then Begin Body := '"cmd":"propose","parts":[' + Parts + ']'; What := IntToStr(N) + ' part(s)'; End;
  End;
  If Body = '' Then Begin If Not Quiet Then LocalMsg('select a part or a pad first'); Exit; End;
  If GStale >= 5 Then Begin
    If Not Quiet Then LocalMsg('copilot.py is not running: start it (Start copilot) and try again');
    Exit;
  End;
  Board := PCBServer.GetCurrentPCBBoard;
  Try
    If Board <> Nil Then Begin
      If GGhostLayer = 0 Then GGhostLayer := FindGhostLayer;
      K := GhostClear(Board);
      If K > 0 Then Board.ViewManager_FullUpdate;
    End;
  Except
  End;
  AppendCommand(Body);
  GProposeWait := 2;
  LocalMsg('proposing for ' + What + '...');
  Result := True;
End;

{ Auto mode (build step 5): the orchestrator says auto_ok=yes only for a pending proposal on RELEASED nets with no
  warning, not STALE, no hand-routed class, mode auto and not paused. The HUD then accepts it, once per proposal
  (current_key), never while the ghost was edited by hand, never while the orchestrator is silent, and waits two
  beats so the orchestrator has recorded the accept before the next one. Each accept is its own undo step. }
Procedure AutoAcceptTick(Board : IPCB_Board);
Var R : String;
Begin
  If (GMode <> 'auto') Or (GAutoOk <> 1) Or (GStale >= 5) Or (GProposeWait > 0) Then Exit;
  If (GCurKey = '') Or (GCurKey = GLastAutoKey) Then Exit;
  GLastAutoKey := GCurKey;
  If GhostEditRefusal(Board) <> '' Then Begin LocalMsg('AUTO stopped: ' + GhostEditRefusal(Board)); Exit; End;
  R := AcceptApply(Board, False);
  GProposeWait := 2;
  LocalMsg('AUTO: ' + R);
End;

Procedure HudTick;
Var Board : IPCB_Board; S, P : String;
Begin
  GTicks := GTicks + 1;
  If (GAutoDump = 1) And (GTicks Mod DumpEvery = 0) Then DoDump(False);
  UpdateState;
  If GBatchArm > 0 Then GBatchArm := GBatchArm - 1;   { the 5 s to confirm run down here }
  If GBatchArm > 0 Then btnBatch.Caption := 'Confirm ' + IntToStr(GBatchN) + '?  (' + IntToStr(GBatchArm) + ' s)'
  Else btnBatch.Caption := 'Accept batch (' + IntToStr(GBatchN) + ')';
  Board := PCBServer.GetCurrentPCBBoard;
  If Board = Nil Then Begin GPartsTxt := 'PARTS IN PLAY  (no PCB active)'; PartsCaption; Exit; End;
  S := HudSelection(Board);
  P := '';
  Try
    P := SelectedPadNets;
  Except
    P := '';
  End;
  If S <> GLastSel Then Begin
    GLastSel := S;
    UpdateParts(S);
  End;
  Try
    AutoAcceptTick(Board);
  Except
    GMode := 'manual';   { an error stops Auto in the HUD until the mode is chosen again }
    LocalMsg('AUTO stopped by an error - choose the mode again to restart');
  End;
  If (S + '|' + P) <> GLastSelKey Then Begin   { a new part or pad selected: propose it at once (Auto on) }
    GLastSelKey := S + '|' + P;
    If (GAutoPropose = 1) And (Trim(S + P) <> '') Then DoPropose(True);
  End;
End;

Procedure OpenUrl(U : String);   { RunApplication + explorer.exe opens the default browser (tested Nov 29) }
Begin
  If U = '' Then Exit;
  RunApplication('explorer.exe "' + U + '"');
  LocalMsg('opened in the browser');
End;

{ Copy a link to the clipboard. edUrl is a TEdit placed off the form (Left -1000): TEdit.CopyToClipboard is the
  clipboard route that works in this Altium (Nov 29); the visible URL box was removed on Dec 1. }
Procedure CopyUrl(U : String);
Begin
  If U = '' Then Exit;
  Try
    edUrl.Text := U;
    edUrl.SelectAll;
    edUrl.CopyToClipboard;
    LocalMsg('datasheet link copied: ' + U);
  Except
    LocalMsg('could not copy: ' + U);
  End;
End;

{ ---------------------------------------------------------------- form events }
{ Bug found Nov 30: with copilot.py --watch stopped, Propose only appended a command nobody read, and Show ghost then
  drew the PREVIOUS proposal (the card and preview.hud were never rewritten). Everything that depends on the
  orchestrator's files now refuses while its heartbeat has stopped, and Show ghost / Accept wait 2 ticks after a
  Propose so the new proposal has reached preview.hud and apply.hud. }
Function OrchestratorDown : Boolean;
Begin
  Result := GStale >= 5;
  If Result Then LocalMsg('copilot.py is not running (no heartbeat for ' + IntToStr(GStale) +
    ' s): start  python tools/route/copilot.py --watch  and try again. Card and ghost are OLD.');
End;

Function ProposalNotReady : Boolean;
Begin
  Result := OrchestratorDown;
  If (Not Result) And (GProposeWait > 0) Then Begin
    Result := True;
    LocalMsg('the new proposal is still being made - try again in a second');
  End;
End;

Procedure TCopilotHudForm.Timer1Timer(Sender : TObject);
Begin
  If Not CopilotHudForm.Visible Then Exit;
  Try
    HudTick;
  Except
    Timer1.Enabled := False;
    lblStatus.Caption := 'error in tick ' + IntToStr(GTicks) + ' - HUD stopped (close it and run RunCopilotHud again)';
  End;
End;

Procedure TCopilotHudForm.btnDs1Click(Sender : TObject);    Begin OpenUrl(GDs1); End;
Procedure TCopilotHudForm.btnDs2Click(Sender : TObject);    Begin OpenUrl(GDs2); End;
Procedure TCopilotHudForm.btnDs3Click(Sender : TObject);    Begin OpenUrl(GDs3); End;
Procedure TCopilotHudForm.btnDs4Click(Sender : TObject);    Begin OpenUrl(GDs4); End;
Procedure TCopilotHudForm.btnLay1Click(Sender : TObject);   Begin OpenUrl(GLay1); End;
Procedure TCopilotHudForm.btnLay2Click(Sender : TObject);   Begin OpenUrl(GLay2); End;
Procedure TCopilotHudForm.btnLay3Click(Sender : TObject);   Begin OpenUrl(GLay3); End;
Procedure TCopilotHudForm.btnLay4Click(Sender : TObject);   Begin OpenUrl(GLay4); End;
Procedure TCopilotHudForm.btnNotes1Click(Sender : TObject); Begin lblNotes.Caption := GNote1; End;
Procedure TCopilotHudForm.btnNotes2Click(Sender : TObject); Begin lblNotes.Caption := GNote2; End;
Procedure TCopilotHudForm.btnNotes3Click(Sender : TObject); Begin lblNotes.Caption := GNote3; End;
Procedure TCopilotHudForm.btnNotes4Click(Sender : TObject); Begin lblNotes.Caption := GNote4; End;

{ "Propose for selection": asks the orchestrator for routes (ROUTING_HITL.md 22). Selected pads: exactly their nets.
  Otherwise the selected parts (at most four, like the rows): every net of them. Nothing on the board changes. }
Procedure TCopilotHudForm.btnProposeClick(Sender : TObject);
Begin
  DoPropose(False);
End;

{ Lock / Release (build step 5): the selected pads' nets, else every net of the selected parts. LOCKED = the engineer's,
  the router never touches it; RELEASED = the router may route it (Assist proposes it, Auto may accept it). }
Procedure OwnerCommand(Kind : String);
Var D, Parts, PadNets : String; N : Integer;
Begin
  If OrchestratorDown Then Exit;
  PadNets := '';
  Try
    PadNets := SelectedPadNets;
  Except
    PadNets := '';
  End;
  If PadNets <> '' Then Begin
    AppendCommand('"cmd":"' + Kind + '","nets":[' + PadNets + ']');
    LocalMsg(Kind + ' ' + ReplaceAll(PadNets, '"', '') + '...');
    Exit;
  End;
  Parts := ''; N := 0;
  GBuf := ReplaceAll(Trim(GLastSel), ' ', #10);
  While (GBuf <> '') And (N < 4) Do Begin
    D := PopLine;
    If (D <> '') And (D <> '-') Then Begin
      If Parts <> '' Then Parts := Parts + ',';
      Parts := Parts + '"' + JsonEsc(D) + '"';
      N := N + 1;
    End;
  End;
  GBuf := '';
  If N = 0 Then Begin LocalMsg('select a part or a pad first (or: python tools/route/flow.py ' + Kind + ' CLASS)'); Exit; End;
  AppendCommand('"cmd":"' + Kind + '","parts":[' + Parts + ']');
  LocalMsg(Kind + ' the nets of ' + IntToStr(N) + ' part(s)...');
End;

Procedure TCopilotHudForm.btnLockClick(Sender : TObject);    Begin OwnerCommand('lock'); End;
Procedure TCopilotHudForm.btnReleaseClick(Sender : TObject); Begin OwnerCommand('release'); End;

Procedure TCopilotHudForm.btnAutoPropClick(Sender : TObject);   { auto propose on selection: on by default }
Begin
  If GAutoPropose = 1 Then Begin GAutoPropose := 0; btnAutoProp.Caption := 'Auto: off'; LocalMsg('auto propose off: use Propose'); End
  Else Begin GAutoPropose := 1; btnAutoProp.Caption := 'Auto: on'; LocalMsg('auto propose on: selecting a part or pad proposes it'); End;
End;

{ Start copilot: opens a console window that runs tools\route\start_copilot.bat (python tools\route\copilot.py --watch).
  RunApplication is proven here (it opens the datasheets); this is the first time it starts cmd.exe. Does nothing
  while a heartbeat is already coming in, so it never starts a second copy. }
Procedure TCopilotHudForm.btnStartClick(Sender : TObject);
Var Bat : String;
Begin
  If (GStale < 5) And (GLastBeat <> '-') And (GLastBeat <> '') Then Begin
    LocalMsg('copilot.py is already running (heartbeat ' + GLastBeat + ')');
    Exit;
  End;
  Bat := GRoot + 'tools\route\start_copilot.bat';
  If Not FileExists(Bat) Then Begin LocalMsg('not found: ' + Bat); Exit; End;
  RunApplication('cmd.exe /k "' + Bat + '"');
  GStale := 0;   { give it a few seconds before the "not running" warning comes back }
  LocalMsg('starting copilot.py in a new window - leave that window open');
End;

Procedure StepProposal(Dir : String);   { < and >: which pending proposal the card, ghost and Accept work on }
Var Board : IPCB_Board; N : Integer;
Begin
  If OrchestratorDown Then Exit;
  Board := PCBServer.GetCurrentPCBBoard;
  Try
    If Board <> Nil Then Begin
      If GGhostLayer = 0 Then GGhostLayer := FindGhostLayer;
      N := GhostClear(Board);   { the old ghost belongs to the previous proposal }
      Board.ViewManager_FullUpdate;
    End;
  Except
  End;
  AppendCommand('"cmd":"' + Dir + '"');
  GProposeWait := 2;
  LocalMsg('stepping to the ' + Dir + ' proposal...');
End;

Procedure TCopilotHudForm.btnPrevClick(Sender : TObject); Begin StepProposal('prev'); End;
Procedure TCopilotHudForm.btnNextClick(Sender : TObject); Begin StepProposal('next'); End;

Procedure TCopilotHudForm.btnRouteClick(Sender : TObject);   { Freerouting runs outside Altium; the HUD keeps ticking }
Begin
  If OrchestratorDown Then Exit;
  AppendCommand('"cmd":"route"');
  LocalMsg('asked the orchestrator to run Freerouting...');
End;

Procedure TCopilotHudForm.btnSchClick(Sender : TObject);   { opens the sheet picture in the default viewer }
Begin
  OpenUrl(GSch);
End;

Procedure TCopilotHudForm.btnCopy1Click(Sender : TObject); Begin CopyUrl(GDs1); End;
Procedure TCopilotHudForm.btnCopy2Click(Sender : TObject); Begin CopyUrl(GDs2); End;
Procedure TCopilotHudForm.btnCopy3Click(Sender : TObject); Begin CopyUrl(GDs3); End;
Procedure TCopilotHudForm.btnCopy4Click(Sender : TObject); Begin CopyUrl(GDs4); End;

{ Flat buttons are TPanels: darker while the mouse is down, back to grey (or blue when Tag = 1) on release. }
Procedure TCopilotHudForm.FlatDown(Sender : TObject; Button : TMouseButton; Shift : TShiftState; X, Y : Integer);
Begin
  Try
    Sender.Color := PressColor;
  Except
  End;
End;

Procedure TCopilotHudForm.FlatUp(Sender : TObject; Button : TMouseButton; Shift : TShiftState; X, Y : Integer);
Begin
  Try
    If Sender.Tag = 1 Then Sender.Color := PrimaryColor Else Sender.Color := BtnColor;
  Except
  End;
End;

{ Parts tab: click its header to open or close it; the sections below move up or down. }
Procedure TCopilotHudForm.pnlPartsHdrClick(Sender : TObject);
Begin
  If GPartsOpen = 1 Then Begin GPartsOpen := 0; secParts.Height := PartsClosed; End
  Else Begin GPartsOpen := 1; secParts.Height := PartsOpen; End;
  PartsCaption;
  FitHeight;
End;

{ The pills show the mode from state.json. A click only sends a request; the orchestrator just logs it for now. }
Procedure TCopilotHudForm.pnlManualClick(Sender : TObject); Begin AppendCommand('"cmd":"mode","value":"manual"'); End;
Procedure TCopilotHudForm.pnlAssistClick(Sender : TObject); Begin AppendCommand('"cmd":"mode","value":"assist"'); End;
Procedure TCopilotHudForm.pnlAutoClick(Sender : TObject);   Begin AppendCommand('"cmd":"mode","value":"auto"'); End;
Procedure TCopilotHudForm.btnPauseClick(Sender : TObject);  Begin AppendCommand('"cmd":"pause"'); End;

{ The HUD stays on top of every window. Collapse shrinks it to the top section: pills, progress text and bar. }
Procedure TCopilotHudForm.btnCollapseClick(Sender : TObject);
Begin
  Try
    If GCollapsed = 0 Then Begin GCollapsed := 1; btnCollapse.Caption := 'Expand'; End
    Else Begin GCollapsed := 0; btnCollapse.Caption := 'Collapse'; End;
    FitHeight;
  Except
    LocalMsg('collapse is not available in this Altium');
  End;
End;

Procedure TCopilotHudForm.btnDumpClick(Sender : TObject);
Begin
  Try
    DoDump(True);
  Except
    LocalMsg('bridge dump failed');
  End;
End;

Procedure TCopilotHudForm.btnAutoClick(Sender : TObject);   { the timer dumps every DumpEvery seconds so hand edits are seen }
Begin
  If GAutoDump = 1 Then Begin GAutoDump := 0; btnAuto.Caption := 'Auto: off'; End
  Else Begin GAutoDump := 1; btnAuto.Caption := 'Auto: on'; End;
End;

Procedure TCopilotHudForm.btnGhostClick(Sender : TObject);
Var Board : IPCB_Board;
Begin
  If ProposalNotReady Then Exit;
  Board := PCBServer.GetCurrentPCBBoard;
  If Board = Nil Then Begin LocalMsg('no PCB document active: nothing drawn'); Exit; End;
  Try
    LocalMsg(GhostDraw(Board));
  Except
    LocalMsg('drawing the ghost failed - check the ROUTE_PROPOSAL layer and press Clear ghost');
  End;
End;

Procedure TCopilotHudForm.btnGhostClearClick(Sender : TObject);
Var Board : IPCB_Board; N : Integer;
Begin
  Board := PCBServer.GetCurrentPCBBoard;
  If Board = Nil Then Begin LocalMsg('no PCB document active'); Exit; End;
  Try
    If GGhostLayer = 0 Then GGhostLayer := FindGhostLayer;
    N := GhostClear(Board);
    Board.ViewManager_FullUpdate;
    LocalMsg('ghost cleared: ' + IntToStr(N) + ' lines removed from ROUTE_PROPOSAL');
  Except
    LocalMsg('clearing the ghost failed');
  End;
End;

{ ---- Batch accept (ROUTING_HITL.md section 21). Creates the copper of EVERY proposal in route_session\apply_batch.hud
  (written by copilot.py: only pending proposals of auto classes and GND, cross-checked against each other) in ONE
  PreProcess / PostProcess, so the whole batch is one undo step. All or nothing, like AcceptApply. The ghost is
  cleared first, as its own undo step. Nets are looked up once per run of equal names (FindNet walks every
  component); every net found is analysed once at the end. No new global calls: everything here has run in
  AcceptApply or BridgeDump. }
Function BatchApply(Board : IPCB_Board) : String;
Var T, Ln, V, Ids, Nm, LastNm, Fail : String; Net : IPCB_Net; Tr : IPCB_Track; Vi : IPCB_Via;
    Lst, Nets : TInterfaceList; NT, NV, NP, I, Ms : Integer; T0 : Double;
Begin
  T := LoadText(GRoot + 'route_session\apply_batch.hud');
  If (Pos('trk=', T) = 0) And (Pos('via=', T) = 0) Then Begin
    Result := 'nothing to accept as a batch (is copilot.py running?)';
    Exit;
  End;
  T0 := Now;
  Try
    If GGhostLayer = 0 Then GGhostLayer := FindGhostLayer;
    I := GhostClear(Board);
  Except
  End;
  Lst := TInterfaceList.Create; Nets := TInterfaceList.Create;
  NT := 0; NV := 0; NP := 0; Ids := ''; LastNm := ''; Fail := ''; Net := Nil;
  PCBServer.PreProcess;
  Try
    GBuf := T;
    While (GBuf <> '') And (Fail = '') Do Begin
      Ln := PopLine;
      If Copy(Ln, 1, 4) = 'ids=' Then Ids := Copy(Ln, 5, Length(Ln));
      If Copy(Ln, 1, 5) = 'prop=' Then NP := NP + 1;
      If (Copy(Ln, 1, 4) = 'trk=') Or (Copy(Ln, 1, 4) = 'via=') Then Begin
        V := Copy(Ln, 5, Length(Ln));
        Nm := Field(V, 1);
        If Nm <> LastNm Then Begin
          Net := FindNet(Board, Nm); LastNm := Nm;
          If Net <> Nil Then Nets.Add(Net);
        End;
        If Net = Nil Then Fail := 'net ' + Nm + ' has no pad on this board'
        Else If Copy(Ln, 1, 4) = 'trk=' Then Begin
          Tr := PCBServer.PCBObjectFactory(eTrackObject, eNoDimension, eCreate_Default);
          If Field(V, 2) = 'B' Then Tr.Layer := eBottomLayer Else Tr.Layer := eTopLayer;
          Tr.x1 := ParseInt(Field(V, 3)); Tr.y1 := ParseInt(Field(V, 4));
          Tr.x2 := ParseInt(Field(V, 5)); Tr.y2 := ParseInt(Field(V, 6));
          Tr.Width := ParseInt(Field(V, 7));
          Tr.Net := Net;
          Board.AddPCBObject(Tr);
          Lst.Add(Tr);
          NT := NT + 1;
        End Else Begin
          Vi := PCBServer.PCBObjectFactory(eViaObject, eNoDimension, eCreate_Default);
          Vi.x := ParseInt(Field(V, 2)); Vi.y := ParseInt(Field(V, 3));
          Vi.Size := ParseInt(Field(V, 4)); Vi.HoleSize := ParseInt(Field(V, 5));
          Vi.LowLayer := eTopLayer; Vi.HighLayer := eBottomLayer;
          Vi.Net := Net;
          Board.AddPCBObject(Vi);
          Lst.Add(Vi);
          NV := NV + 1;
        End;
      End;
    End;
  Except
    Fail := 'Altium raised an error after ' + IntToStr(NT) + ' tracks and ' + IntToStr(NV) + ' vias';
  End;
  GBuf := '';
  If Fail <> '' Then Begin
    Try
      For I := 0 To Lst.Count - 1 Do Board.RemovePCBObject(Lst.Items[I]);
    Except
      Fail := Fail + ' - AND the clean-up failed: press Ctrl+Z';
    End;
  End Else Begin
    Try
      For I := 0 To Nets.Count - 1 Do Board.AnalyzeNet(Nets.Items[I]);
    Except
    End;
  End;
  PCBServer.PostProcess;
  Board.ViewManager_FullUpdate;
  Lst.Free; Nets.Free;
  If Fail <> '' Then Begin Result := 'batch NOT accepted: ' + Fail + '. Nothing was left on the board.'; Exit; End;
  Ms := Round((Now - T0) * 86400000);
  AppendCommand('"cmd":"accept_batch","proposals":["' + ReplaceAll(JsonEsc(Ids), ',', '","') + '"],"lock":false,"ms":' + IntToStr(Ms) + ',"tracks":' + IntToStr(NT) + ',"vias":' + IntToStr(NV));
  DoDump(False);
  Result := 'BATCH ACCEPTED: ' + IntToStr(NP) + ' proposals, ' + IntToStr(NT) + ' tracks, ' + IntToStr(NV) + ' vias in ' + IntToStr(Ms) + ' ms (one Ctrl+Z undoes all)';
End;

Procedure TCopilotHudForm.btnBatchClick(Sender : TObject);   { first click arms for 5 s, second click applies: no dialog }
Var Board : IPCB_Board;
Begin
  If ProposalNotReady Then Begin GBatchArm := 0; Exit; End;
  If GBatchN = 0 Then Begin LocalMsg('no batch: ' + lblBatch.Caption); Exit; End;
  If GBatchArm = 0 Then Begin
    GBatchArm := 5;
    btnBatch.Caption := 'Confirm ' + IntToStr(GBatchN) + '?  (5 s)';
    LocalMsg('click again within 5 s to accept ' + IntToStr(GBatchN) + ' proposals as one undo step');
    Exit;
  End;
  GBatchArm := 0;
  Board := PCBServer.GetCurrentPCBBoard;
  If Board = Nil Then Begin LocalMsg('no PCB document active: nothing accepted'); Exit; End;
  If GhostEditRefusal(Board) <> '' Then Begin LocalMsg(GhostEditRefusal(Board)); Exit; End;
  Try
    LocalMsg(BatchApply(Board));
  Except
    LocalMsg('batch accept failed unexpectedly: press Ctrl+Z and check the board');
  End;
End;

Procedure DoAccept(Lock : Boolean);
Var Board : IPCB_Board;
Begin
  If ProposalNotReady Then Exit;
  Board := PCBServer.GetCurrentPCBBoard;
  If Board = Nil Then Begin LocalMsg('no PCB document active: nothing accepted'); Exit; End;
  If GhostEditRefusal(Board) <> '' Then Begin LocalMsg(GhostEditRefusal(Board)); Exit; End;
  Try
    LocalMsg(AcceptApply(Board, Lock));
  Except
    LocalMsg('Accept failed unexpectedly: press Ctrl+Z and check the board');
  End;
End;

Procedure TCopilotHudForm.btnAcceptClick(Sender : TObject);     Begin DoAccept(False); End;
Procedure TCopilotHudForm.btnAcceptLockClick(Sender : TObject); Begin DoAccept(True); End;

Procedure TCopilotHudForm.btnRejectClick(Sender : TObject);   { nothing on the board changes except that the ghost is cleared }
Var Board : IPCB_Board; Id : String; N : Integer;
Begin
  Id := CurrentProposalId;
  If Id = '' Then Begin LocalMsg('no proposal to reject'); Exit; End;
  Board := PCBServer.GetCurrentPCBBoard;
  Try
    If Board <> Nil Then Begin
      If GGhostLayer = 0 Then GGhostLayer := FindGhostLayer;
      N := GhostClear(Board);
      Board.ViewManager_FullUpdate;
    End;
  Except
  End;
  AppendCommand('"cmd":"reject","proposal":"' + JsonEsc(Id) + '"');
  LocalMsg('rejected ' + Id);
End;

Procedure RunCopilotHud;
Begin
  GTicks := 0; GStale := 0; GBeatSeen := 0; GPartsOpen := 0; GNCk := 0; GPartsTxt := 'PARTS IN PLAY'; GProposeWait := 0; GAutoPropose := 1; GLastSelKey := '-'; GAutoOk := 0; GMode := 'manual'; GCurKey := ''; GLastAutoKey := ''; GSelMode := 0; GColorOk := 1; GMsgHold := 0; GCollapsed := 0; GDumpSeq := 0; GAutoDump := 0; GDumpInfo := ''; GGhostLayer := 0; GBatchN := 0; GBatchArm := 0; GLastSel := '-'; GLastBeat := '-';
  GRoot := HudRepoRoot(PCBServer.GetCurrentPCBBoard);
  lblStatus.Caption := 'repo: ' + GRoot;
  UpdateParts('');
  Try
    secParts.Height := PartsClosed; btnCollapse.Caption := 'Collapse';   { a rerun starts expanded, Parts tab closed }
    FitHeight;
  Except
  End;
  Timer1.Enabled := True;
  CopilotHudForm.Show;   { modeless: the procedure returns and Altium stays usable }
End;

Procedure RunBridgeDump;   { one dump without the HUD: File > Run Script > RunBridgeDump }
Var Board : IPCB_Board; R : String;
Begin
  Board := PCBServer.GetCurrentPCBBoard;
  If Board = Nil Then Begin ShowMessage('Open DebugBoard.PcbDoc first'); Exit; End;
  GRoot := HudRepoRoot(Board);
  GDumpSeq := 0;
  R := BridgeDump(Board, True);
  If R = '' Then ShowMessage('Could not write route_session\board_dump.json. Run tools/route/copilot.py once to create the folder.')
  Else ShowMessage('Bridge ' + R);
End;

Procedure RunGhostClear;   { remove the copilot's ghost tracks without the HUD: File > Run Script > RunGhostClear }
Var Board : IPCB_Board; N : Integer;
Begin
  Board := PCBServer.GetCurrentPCBBoard;
  If Board = Nil Then Begin ShowMessage('Open DebugBoard.PcbDoc first'); Exit; End;
  GRoot := HudRepoRoot(Board);
  GGhostLayer := FindGhostLayer;
  N := GhostClear(Board);
  Board.ViewManager_FullUpdate;
  ShowMessage('Ghost cleared: ' + IntToStr(N) + ' lines removed from ROUTE_PROPOSAL.');
End;
