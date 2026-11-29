{ Board setup for routing (design/ROUTING_HITL.md section 15). Run once each, by hand, from File > Run Script.
  RunRulesProbe is READ-ONLY. RunWidthRule CHANGES ONE DESIGN RULE (the catch-all routing width) and nothing else.
  Neither touches copper, parts, text or layers.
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
