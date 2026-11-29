{ Router copilot - Step 0 spike (design/ROUTING_HITL.md, build steps 1 and 7).
  READ-ONLY: creates, moves and deletes no board object. It only reads the selection,
  reads route_session\state.json and appends to route_session\spike_log.txt.
  Run: File > Run Script > RouterCopilot.PrjScr > RunCopilotSpike.
  Own code; github.com/pegacha/AltiumProgressHUD was read for ideas only (it has no license). }

Const FallbackRoot = 'C:\Users\Public\Documents\Altium\Squid-Debugger\Squid-Debugger\';

Var GTicks   : Integer;
    GRoot    : String;
    GSelMode : Integer;   { 0 = Board.SelectecObject list, 1 = component iterator (fallback) }
    GLastSel : String;

Function ParentDir(P : String) : String;   { 'a\b\c\' or 'a\b\c' -> 'a\b\' }
Var I : Integer;
Begin
  I := Length(P);
  If Copy(P, I, 1) = '\' Then I := I - 1;
  While (I > 0) And (Copy(P, I, 1) <> '\') Do I := I - 1;
  Result := Copy(P, 1, I);
End;

Function RepoRoot(Board : IPCB_Board) : String;   { ...\hardware\DebugBoard.PcbDoc -> repo folder, with trailing \ }
Begin
  Result := '';
  If Board <> Nil Then Result := ParentDir(ExtractFilePath(Board.FileName));
  If Not FileExists(Result + 'CLAUDE.md') Then Result := FallbackRoot;
End;

Procedure SpikeLog(Msg : String);
Var L : TStringList; F : String;
Begin
  F := GRoot + 'route_session\spike_log.txt';
  L := TStringList.Create;
  Try
    If FileExists(F) Then L.LoadFromFile(F);
    L.Add(DateTimeToStr(Now) + '  ' + Msg);
    L.SaveToFile(F);
  Except
  End;
  L.Free;
End;

Function JsonField(Txt, Key : String) : String;   { first "Key": value in the text; enough for flat fields }
Var I, J : Integer; Rest, Ch : String;
Begin
  Result := '?';
  I := Pos('"' + Key + '"', Txt);
  If I = 0 Then Exit;
  Rest := Copy(Txt, I + Length(Key) + 2, 200);
  J := Pos(':', Rest);
  If J = 0 Then Exit;
  Rest := Trim(Copy(Rest, J + 1, 200));
  If Copy(Rest, 1, 1) = '"' Then Begin
    Rest := Copy(Rest, 2, 200);
    Result := Copy(Rest, 1, Pos('"', Rest) - 1);
  End Else Begin
    Result := '';
    For J := 1 To Length(Rest) Do Begin
      Ch := Copy(Rest, J, 1);
      If (Ch = ',') Or (Ch = '}') Or (Ch = #13) Or (Ch = #10) Then Break;
      Result := Result + Ch;
    End;
    Result := Trim(Result);
  End;
End;

Function ReadState : String;
Var L : TStringList; F, T : String;
Begin
  F := GRoot + 'route_session\state.json';
  If Not FileExists(F) Then Begin Result := 'state.json: not found (run tools/route/spike_state.py)'; Exit; End;
  L := TStringList.Create;
  Try
    L.LoadFromFile(F);
    T := L.Text;
    Result := 'state.json: mode=' + JsonField(T, 'mode') + '  routed=' + JsonField(T, 'routed') + '/' + JsonField(T, 'total') + '  heartbeat=' + JsonField(T, 'heartbeat');
  Except
    Result := 'state.json: read failed this tick (file busy?)';
  End;
  L.Free;
End;

Function SelFast(Board : IPCB_Board) : String;
Var I : Integer; O : IPCB_Primitive;
Begin
  Result := '';
  For I := 0 To Board.SelectecObjectCount - 1 Do Begin
    O := Board.SelectecObject[I];
    If O.ObjectId = eComponentObject Then Result := Result + O.Name.Text + ' ';
  End;
End;

Function SelIter(Board : IPCB_Board) : String;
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

Function Selection(Board : IPCB_Board) : String;
Begin
  If GSelMode = 0 Then Begin
    Try
      Result := SelFast(Board);
    Except
      GSelMode := 1;
      SpikeLog('selection: Board.SelectecObject failed, using the component iterator');
    End;
  End;
  If GSelMode = 1 Then Result := SelIter(Board);
End;

Procedure SpikeTick;
Var Board : IPCB_Board; S : String;
Begin
  GTicks := GTicks + 1;
  lblTick.Caption := 'timer: tick ' + IntToStr(GTicks) + '   ' + TimeToStr(Now);
  Board := PCBServer.GetCurrentPCBBoard;
  If Board = Nil Then Begin lblSel.Caption := 'selected: (no PCB document active)'; Exit; End;
  lblState.Caption := ReadState;
  S := Selection(Board);
  If S = '' Then lblSel.Caption := 'selected: (no component)' Else lblSel.Caption := 'selected: ' + S;
  If S <> GLastSel Then Begin
    GLastSel := S;
    SpikeLog('selection (mode ' + IntToStr(GSelMode) + '): ' + S);
  End;
End;

Procedure TCopilotSpikeForm.Timer1Timer(Sender : TObject);
Begin
  If Not CopilotSpikeForm.Visible Then Exit;
  Try
    SpikeTick;
  Except
    Timer1.Enabled := False;
    lblTick.Caption := 'timer: error in tick ' + IntToStr(GTicks) + ' - stopped';
    SpikeLog('timer stopped by an exception in tick ' + IntToStr(GTicks));
  End;
End;

Procedure TCopilotSpikeForm.btnOpenAClick(Sender : TObject);
Var Sh : Variant;
Begin
  Try
    Sh := CreateOleObject('Shell.Application');
    Sh.ShellExecute(edUrl.Text, '', '', 'open', 1);
    lblResult.Caption := 'last action: A returned without error - did the browser open?';
    SpikeLog('URL A (Shell.Application.ShellExecute): no exception');
  Except
    lblResult.Caption := 'last action: A raised an exception';
    SpikeLog('URL A (Shell.Application.ShellExecute): EXCEPTION');
  End;
End;

Procedure TCopilotSpikeForm.btnOpenBClick(Sender : TObject);
Var W : Variant;
Begin
  Try
    W := CreateOleObject('WScript.Shell');
    W.Run('"' + edUrl.Text + '"', 1, False);
    lblResult.Caption := 'last action: B returned without error - did the browser open?';
    SpikeLog('URL B (WScript.Shell.Run): no exception');
  Except
    lblResult.Caption := 'last action: B raised an exception';
    SpikeLog('URL B (WScript.Shell.Run): EXCEPTION');
  End;
End;

Procedure TCopilotSpikeForm.btnCopyClick(Sender : TObject);
Begin
  Try
    edUrl.SelectAll;
    edUrl.CopyToClipboard;
    lblResult.Caption := 'last action: C copied - paste somewhere to check';
    SpikeLog('URL C (TEdit.CopyToClipboard): no exception');
  Except
    lblResult.Caption := 'last action: C raised an exception';
    SpikeLog('URL C (TEdit.CopyToClipboard): EXCEPTION');
  End;
End;

Procedure TCopilotSpikeForm.btnCloseClick(Sender : TObject);
Begin
  Timer1.Enabled := False;
  SpikeLog('closed after ' + IntToStr(GTicks) + ' ticks');
  Close;
End;

Procedure RunCopilotSpike;
Begin
  GTicks := 0; GSelMode := 0; GLastSel := '-';
  GRoot := RepoRoot(PCBServer.GetCurrentPCBBoard);
  lblRoot.Caption := 'repo: ' + GRoot;
  SpikeLog('spike started, repo = ' + GRoot);
  Timer1.Enabled := True;
  CopilotSpikeForm.Show;   { modeless: the procedure returns and Altium stays usable }
End;
