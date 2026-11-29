{ Router copilot HUD - READ-ONLY (design/ROUTING_HITL.md, build steps 1 and 7).
  It creates, moves and deletes no board object. It reads the selection, reads route_session\state.hud and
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
      PillOn  = 11855540;   { light green, as a plain number (blue*65536 + green*256 + red) }
      PillOff = 15790320;   { light grey }
      FullHeight = 546;     { ClientHeight in the .dfm }
      SmallHeight = 78;     { pills + progress text + bar }

Var GRoot, GLastSel, GLastBeat, GBuf : String;
    GTicks, GStale, GSelMode, GColorOk, GMsgHold, GCollapsed : Integer;   { GMsgHold: ticks a HUD-local message stays before the state message returns }
    GDs1, GDs2, GDs3, GDs4 : String;          { datasheet URL per row }
    GLay1, GLay2, GLay3, GLay4 : String;      { layout URL per row }
    GNote1, GNote2, GNote3, GNote4 : String;  { notes per row }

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

{ ---------------------------------------------------------------- state display }
Procedure SetPills(Mode : String);
Begin
  If Mode = 'manual' Then pnlManual.Caption := '[ MANUAL ]' Else pnlManual.Caption := 'MANUAL';
  If Mode = 'assist' Then pnlAssist.Caption := '[ ASSIST ]' Else pnlAssist.Caption := 'ASSIST';
  If Mode = 'auto'   Then pnlAuto.Caption   := '[ AUTO ]'   Else pnlAuto.Caption   := 'AUTO';
  If GColorOk = 0 Then Exit;
  Try
    If Mode = 'manual' Then pnlManual.Color := PillOn Else pnlManual.Color := PillOff;
    If Mode = 'assist' Then pnlAssist.Color := PillOn Else pnlAssist.Color := PillOff;
    If Mode = 'auto'   Then pnlAuto.Color   := PillOn Else pnlAuto.Color   := PillOff;
  Except
    GColorOk := 0;   { colours are a nicety: the [ ] markers already show the mode }
  End;
End;

Procedure UpdateState;
Var T, Ln, K, V, Checks, Beat, St : String; I : Integer;
Begin
  T := LoadText(GRoot + 'route_session\state.hud');
  If T = '' Then Begin
    lblProgress.Caption := 'no state yet - run: python tools/route/copilot.py --watch';
    Exit;
  End;
  Checks := ''; Beat := '';
  GBuf := T;
  While GBuf <> '' Do Begin
    Ln := PopLine;
    I := Pos('=', Ln);
    If (I > 1) And (Copy(Ln, 1, 1) <> '#') Then Begin
      K := Copy(Ln, 1, I - 1);
      V := Copy(Ln, I + 1, Length(Ln));
      If K = 'mode' Then SetPills(V)
      Else If K = 'paused' Then Begin If V = 'yes' Then lblPaused.Caption := 'PAUSED' Else lblPaused.Caption := ''; End
      Else If K = 'heartbeat' Then Beat := V
      Else If K = 'progress_text' Then lblProgress.Caption := V
      Else If K = 'progress_bar' Then lblBar.Caption := V
      Else If K = 'owners_text' Then lblOwners.Caption := 'Owners:  ' + V
      Else If K = 'message' Then Begin If GMsgHold > 0 Then GMsgHold := GMsgHold - 1 Else lblMsg.Caption := V; End
      Else If K = 'check' Then Begin
        St := Field(V, 1);
        If St = 'OK' Then St := '[ok]   ' Else If St = 'WARN' Then St := '[ ! ]   ' Else If St = 'FAIL' Then St := '[ X ]   ' Else St := '[ -- ]   ';
        Checks := Checks + St + Field(V, 2) + #13#10;
      End;
    End;
  End;
  lblChecks.Caption := Checks;
  If Beat = GLastBeat Then GStale := GStale + 1 Else GStale := 0;
  GLastBeat := Beat;
  If GStale >= 5 Then lblStatus.Caption := 'tick ' + IntToStr(GTicks) + ' - state not updating for ' + IntToStr(GStale) + ' s (is copilot.py --watch running?)'
  Else lblStatus.Caption := 'tick ' + IntToStr(GTicks) + ' - orchestrator heartbeat ' + Beat + ' - ' + TimeToStr(Now);
End;

{ ---------------------------------------------------------------- parts in play }
Procedure StoreRow(N : Integer; Ds, Lay, Notes : String);
Begin
  If N = 1 Then Begin GDs1 := Ds; GLay1 := Lay; GNote1 := Notes; End;
  If N = 2 Then Begin GDs2 := Ds; GLay2 := Lay; GNote2 := Notes; End;
  If N = 3 Then Begin GDs3 := Ds; GLay3 := Lay; GNote3 := Notes; End;
  If N = 4 Then Begin GDs4 := Ds; GLay4 := Lay; GNote4 := Notes; End;
End;

Procedure FillRow(N : Integer; Lbl, BDs, BLay, BNotes : TObject; Des, Parts : String);
Var I : Integer; Ln, Part, UseTxt, Ds, Notes : String;
Begin
  Ln := '';
  If Des <> '' Then Begin
    I := Pos(#10 + Des + '|', Parts);   { every data line follows the header line, so it starts after a line feed }
    If I > 0 Then Begin
      Ln := Copy(Parts, I + 1, 2000);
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
  Else If UseTxt = '' Then Lbl.Caption := Des + '  -  ' + Part
  Else Lbl.Caption := Des + '  -  ' + Part + '  -  ' + UseTxt;
  BDs.Visible := Ds <> '';
  BLay.Visible := Ds <> '';
  BNotes.Visible := Notes <> '';
  If Ds <> '' Then BLay.Caption := Field(Ln, 6);
End;

Procedure UpdateParts(Sel : String);   { Sel = 'U6 D7 ' }
Var Parts, D1, D2, D3, D4, Skip : String; I : Integer;
Begin
  Parts := LoadText(GRoot + 'route_session\parts.hud');
  GBuf := ReplaceAll(Trim(Sel), ' ', #10);
  D1 := PopLine; D2 := PopLine; D3 := PopLine; D4 := PopLine;
  FillRow(1, lblPart1, btnDs1, btnLay1, btnNotes1, D1, Parts);
  FillRow(2, lblPart2, btnDs2, btnLay2, btnNotes2, D2, Parts);
  FillRow(3, lblPart3, btnDs3, btnLay3, btnNotes3, D3, Parts);
  FillRow(4, lblPart4, btnDs4, btnLay4, btnNotes4, D4, Parts);
  I := 0;
  While GBuf <> '' Do Begin Skip := PopLine; I := I + 1; End;
  If I > 0 Then lblMore.Caption := '+ ' + IntToStr(I) + ' more selected (showing the first 4)' Else lblMore.Caption := '';
  If D1 = '' Then lblPartsHdr.Caption := 'Parts in play (select a component in Altium)'
  Else lblPartsHdr.Caption := 'Parts in play';
  lblNotes.Caption := '';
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
    Else If (O.ObjectId = eComponentBodyObject) And O.InComponent Then N := O.Component.Name.Text;   { 3D view: a click selects the body }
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

Procedure HudTick;
Var Board : IPCB_Board; S : String;
Begin
  GTicks := GTicks + 1;
  UpdateState;
  Board := PCBServer.GetCurrentPCBBoard;
  If Board = Nil Then Begin lblPartsHdr.Caption := 'Parts in play (no PCB document active)'; Exit; End;
  S := HudSelection(Board);
  If S <> GLastSel Then Begin
    GLastSel := S;
    UpdateParts(S);
  End;
End;

Procedure OpenUrl(U : String);   { RunApplication + explorer.exe opens the default browser (tested Nov 29) }
Begin
  If U = '' Then Exit;
  edUrl.Text := U;   { always shown, so Copy URL is the fallback }
  RunApplication('explorer.exe "' + U + '"');
  LocalMsg('opened in the browser (or use Copy URL)');
End;

{ ---------------------------------------------------------------- form events }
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

Procedure TCopilotHudForm.btnCopyClick(Sender : TObject);
Begin
  If edUrl.Text = '' Then Exit;
  edUrl.SelectAll;
  edUrl.CopyToClipboard;
  LocalMsg('URL copied to the clipboard');
End;

{ The pills show the mode from state.json. A click only sends a request; the orchestrator just logs it for now. }
Procedure TCopilotHudForm.pnlManualClick(Sender : TObject); Begin AppendCommand('"cmd":"mode","value":"manual"'); End;
Procedure TCopilotHudForm.pnlAssistClick(Sender : TObject); Begin AppendCommand('"cmd":"mode","value":"assist"'); End;
Procedure TCopilotHudForm.pnlAutoClick(Sender : TObject);   Begin AppendCommand('"cmd":"mode","value":"auto"'); End;
Procedure TCopilotHudForm.btnPauseClick(Sender : TObject);  Begin AppendCommand('"cmd":"pause"'); End;

{ The HUD stays on top of every window. Collapse shrinks it to the pills, progress text and bar. }
Procedure TCopilotHudForm.btnCollapseClick(Sender : TObject);
Begin
  Try
    If GCollapsed = 0 Then Begin
      CopilotHudForm.ClientHeight := SmallHeight; GCollapsed := 1; btnCollapse.Caption := 'Expand';
    End Else Begin
      CopilotHudForm.ClientHeight := FullHeight; GCollapsed := 0; btnCollapse.Caption := 'Collapse';
    End;
  Except
    LocalMsg('collapse is not available in this Altium');
  End;
End;

Procedure TCopilotHudForm.btnAskClick(Sender : TObject);
Begin
  If Trim(edAsk.Text) = '' Then Exit;
  AppendCommand('"cmd":"ask","text":"' + JsonEsc(Trim(edAsk.Text)) + '"');
  edAsk.Text := '';
End;

Procedure RunCopilotHud;
Begin
  GTicks := 0; GStale := 0; GSelMode := 0; GColorOk := 1; GMsgHold := 0; GCollapsed := 0; GLastSel := '-'; GLastBeat := '-';
  GRoot := HudRepoRoot(PCBServer.GetCurrentPCBBoard);
  lblStatus.Caption := 'repo: ' + GRoot;
  UpdateParts('');
  Try
    CopilotHudForm.ClientHeight := FullHeight; btnCollapse.Caption := 'Collapse';   { a rerun starts expanded }
  Except
  End;
  Timer1.Enabled := True;
  CopilotHudForm.Show;   { modeless: the procedure returns and Altium stays usable }
End;
