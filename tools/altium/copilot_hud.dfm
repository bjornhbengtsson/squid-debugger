object CopilotHudForm: TCopilotHudForm
  Left = 220
  Top = 120
  BorderStyle = bsToolWindow
  Caption = 'Router copilot'
  ClientHeight = 756
  ClientWidth = 470
  FormStyle = fsStayOnTop
  object pnlManual: TPanel
    Left = 8
    Top = 8
    Width = 80
    Height = 24
    Caption = 'MANUAL'
    ParentBackground = False
    OnClick = pnlManualClick
  end
  object pnlAssist: TPanel
    Left = 92
    Top = 8
    Width = 80
    Height = 24
    Caption = 'ASSIST'
    ParentBackground = False
    OnClick = pnlAssistClick
  end
  object pnlAuto: TPanel
    Left = 176
    Top = 8
    Width = 80
    Height = 24
    Caption = 'AUTO'
    ParentBackground = False
    OnClick = pnlAutoClick
  end
  object lblPaused: TLabel
    Left = 260
    Top = 13
    Width = 46
    Height = 13
    AutoSize = False
    Caption = ''
  end
  object btnCollapse: TButton
    Left = 310
    Top = 8
    Width = 70
    Height = 23
    Caption = 'Collapse'
    OnClick = btnCollapseClick
  end
  object btnPause: TButton
    Left = 384
    Top = 8
    Width = 78
    Height = 23
    Caption = 'Pause'
    OnClick = btnPauseClick
  end
  object lblProgress: TLabel
    Left = 8
    Top = 40
    Width = 454
    Height = 13
    AutoSize = False
    Caption = 'progress: -'
    Font.Charset = DEFAULT_CHARSET
    Font.Color = clWindowText
    Font.Height = -11
    Font.Name = 'Tahoma'
    Font.Style = [fsBold]
    ParentFont = False
  end
  object lblBar: TLabel
    Left = 8
    Top = 58
    Width = 454
    Height = 14
    AutoSize = False
    Caption = '[........................................]'
    Font.Charset = DEFAULT_CHARSET
    Font.Color = clWindowText
    Font.Height = -11
    Font.Name = 'Courier New'
    Font.Style = []
    ParentFont = False
  end
  object btnDump: TButton
    Left = 310
    Top = 79
    Width = 70
    Height = 21
    Caption = 'Dump board'
    OnClick = btnDumpClick
  end
  object btnAuto: TButton
    Left = 384
    Top = 79
    Width = 78
    Height = 21
    Caption = 'Auto: off'
    OnClick = btnAutoClick
  end
  object lblOwners: TLabel
    Left = 8
    Top = 82
    Width = 298
    Height = 13
    AutoSize = False
    Caption = 'owners: -'
  end
  object lblChecksHdr: TLabel
    Left = 8
    Top = 102
    Width = 454
    Height = 13
    AutoSize = False
    Caption = 'Checks'
    Font.Charset = DEFAULT_CHARSET
    Font.Color = clWindowText
    Font.Height = -11
    Font.Name = 'Tahoma'
    Font.Style = [fsBold]
    ParentFont = False
  end
  object lblChecks: TLabel
    Left = 8
    Top = 118
    Width = 454
    Height = 112
    AutoSize = False
    Caption = '-'
  end
  object lblPartsHdr: TLabel
    Left = 8
    Top = 236
    Width = 160
    Height = 13
    AutoSize = False
    Caption = 'Parts in play (select a part)'
    Font.Charset = DEFAULT_CHARSET
    Font.Color = clWindowText
    Font.Height = -11
    Font.Name = 'Tahoma'
    Font.Style = [fsBold]
    ParentFont = False
  end
  object btnAutoProp: TButton
    Left = 252
    Top = 231
    Width = 56
    Height = 23
    Caption = 'Auto: on'
    OnClick = btnAutoPropClick
  end
  object btnPropose: TButton
    Left = 172
    Top = 231
    Width = 76
    Height = 22
    Caption = 'Propose'
    OnClick = btnProposeClick
  end
  object btnSch: TButton
    Left = 312
    Top = 231
    Width = 150
    Height = 22
    Caption = 'Schematic'
    Visible = False
    OnClick = btnSchClick
  end
  object lblPart1: TLabel
    Left = 8
    Top = 261
    Width = 232
    Height = 13
    AutoSize = False
    Caption = ''
  end
  object btnDs1: TButton
    Left = 244
    Top = 256
    Width = 66
    Height = 23
    Caption = 'Datasheet'
    OnClick = btnDs1Click
  end
  object btnLay1: TButton
    Left = 314
    Top = 256
    Width = 96
    Height = 23
    Caption = 'Layout'
    OnClick = btnLay1Click
  end
  object btnNotes1: TButton
    Left = 414
    Top = 256
    Width = 48
    Height = 23
    Caption = 'Notes'
    OnClick = btnNotes1Click
  end
  object lblPart2: TLabel
    Left = 8
    Top = 287
    Width = 232
    Height = 13
    AutoSize = False
    Caption = ''
  end
  object btnDs2: TButton
    Left = 244
    Top = 282
    Width = 66
    Height = 23
    Caption = 'Datasheet'
    OnClick = btnDs2Click
  end
  object btnLay2: TButton
    Left = 314
    Top = 282
    Width = 96
    Height = 23
    Caption = 'Layout'
    OnClick = btnLay2Click
  end
  object btnNotes2: TButton
    Left = 414
    Top = 282
    Width = 48
    Height = 23
    Caption = 'Notes'
    OnClick = btnNotes2Click
  end
  object lblPart3: TLabel
    Left = 8
    Top = 313
    Width = 232
    Height = 13
    AutoSize = False
    Caption = ''
  end
  object btnDs3: TButton
    Left = 244
    Top = 308
    Width = 66
    Height = 23
    Caption = 'Datasheet'
    OnClick = btnDs3Click
  end
  object btnLay3: TButton
    Left = 314
    Top = 308
    Width = 96
    Height = 23
    Caption = 'Layout'
    OnClick = btnLay3Click
  end
  object btnNotes3: TButton
    Left = 414
    Top = 308
    Width = 48
    Height = 23
    Caption = 'Notes'
    OnClick = btnNotes3Click
  end
  object lblPart4: TLabel
    Left = 8
    Top = 339
    Width = 232
    Height = 13
    AutoSize = False
    Caption = ''
  end
  object btnDs4: TButton
    Left = 244
    Top = 334
    Width = 66
    Height = 23
    Caption = 'Datasheet'
    OnClick = btnDs4Click
  end
  object btnLay4: TButton
    Left = 314
    Top = 334
    Width = 96
    Height = 23
    Caption = 'Layout'
    OnClick = btnLay4Click
  end
  object btnNotes4: TButton
    Left = 414
    Top = 334
    Width = 48
    Height = 23
    Caption = 'Notes'
    OnClick = btnNotes4Click
  end
  object lblMore: TLabel
    Left = 8
    Top = 360
    Width = 454
    Height = 13
    AutoSize = False
    Caption = ''
  end
  object lblNotes: TLabel
    Left = 8
    Top = 378
    Width = 454
    Height = 174
    AutoSize = False
    Caption = ''
    WordWrap = True
  end
  object lblPropHdr: TLabel
    Left = 8
    Top = 556
    Width = 240
    Height = 13
    AutoSize = False
    Caption = 'Proposal (ghost on ROUTE_PROPOSAL)'
    Font.Charset = DEFAULT_CHARSET
    Font.Color = clWindowText
    Font.Height = -11
    Font.Name = 'Tahoma'
    Font.Style = [fsBold]
    ParentFont = False
  end
  object lblProp: TLabel
    Left = 8
    Top = 574
    Width = 454
    Height = 28
    AutoSize = False
    Caption = 'none'
    WordWrap = True
  end
  object btnPrev: TButton
    Left = 250
    Top = 552
    Width = 26
    Height = 21
    Caption = '<'
    OnClick = btnPrevClick
  end
  object btnNext: TButton
    Left = 278
    Top = 552
    Width = 26
    Height = 21
    Caption = '>'
    OnClick = btnNextClick
  end
  object btnGhost: TButton
    Left = 310
    Top = 552
    Width = 70
    Height = 21
    Caption = 'Show ghost'
    OnClick = btnGhostClick
  end
  object btnGhostClear: TButton
    Left = 384
    Top = 552
    Width = 78
    Height = 21
    Caption = 'Clear ghost'
    OnClick = btnGhostClearClick
  end
  object btnAccept: TButton
    Left = 8
    Top = 606
    Width = 80
    Height = 23
    Caption = 'Accept'
    OnClick = btnAcceptClick
  end
  object btnAcceptLock: TButton
    Left = 92
    Top = 606
    Width = 110
    Height = 23
    Caption = 'Accept and lock'
    OnClick = btnAcceptLockClick
  end
  object btnReject: TButton
    Left = 206
    Top = 606
    Width = 80
    Height = 23
    Caption = 'Reject'
    OnClick = btnRejectClick
  end
  object btnBatch: TButton
    Left = 296
    Top = 606
    Width = 166
    Height = 23
    Caption = 'Accept batch (0)'
    OnClick = btnBatchClick
  end
  object btnLock: TButton
    Left = 208
    Top = 630
    Width = 76
    Height = 21
    Caption = 'Lock sel'
    OnClick = btnLockClick
  end
  object btnRelease: TButton
    Left = 288
    Top = 630
    Width = 76
    Height = 21
    Caption = 'Release sel'
    OnClick = btnReleaseClick
  end
  object lblBatch: TLabel
    Left = 8
    Top = 634
    Width = 196
    Height = 13
    AutoSize = False
    Caption = 'batch: none'
  end
  object btnRoute: TButton
    Left = 368
    Top = 630
    Width = 94
    Height = 21
    Caption = 'Route board'
    OnClick = btnRouteClick
  end
  object edUrl: TEdit
    Left = 8
    Top = 656
    Width = 150
    Height = 21
    ReadOnly = True
    Text = ''
  end
  object btnCopy: TButton
    Left = 388
    Top = 655
    Width = 74
    Height = 23
    Caption = 'Copy URL'
    OnClick = btnCopyClick
  end
  object edAsk: TEdit
    Left = 8
    Top = 686
    Width = 300
    Height = 21
    Text = ''
  end
  object btnAsk: TButton
    Left = 312
    Top = 685
    Width = 72
    Height = 23
    Caption = 'Ask'
    OnClick = btnAskClick
  end
  object btnRule: TButton
    Left = 388
    Top = 685
    Width = 74
    Height = 23
    Caption = 'Add rule'
    OnClick = btnRuleClick
  end
  object btnAnswer: TButton
    Left = 162
    Top = 655
    Width = 66
    Height = 23
    Caption = 'Answer'
    OnClick = btnAnswerClick
  end
  object btnApprove: TButton
    Left = 232
    Top = 655
    Width = 74
    Height = 23
    Caption = 'Approve rule'
    OnClick = btnApproveClick
  end
  object btnDiscard: TButton
    Left = 310
    Top = 655
    Width = 74
    Height = 23
    Caption = 'Discard rule'
    OnClick = btnDiscardClick
  end
  object lblMsg: TLabel
    Left = 8
    Top = 716
    Width = 454
    Height = 13
    AutoSize = False
    Caption = ''
  end
  object btnStart: TButton
    Left = 368
    Top = 730
    Width = 94
    Height = 21
    Caption = 'Start copilot'
    OnClick = btnStartClick
  end
  object lblStatus: TLabel
    Left = 8
    Top = 734
    Width = 356
    Height = 13
    AutoSize = False
    Caption = 'not started'
  end
  object Timer1: TTimer
    Interval = 1000
    OnTimer = Timer1Timer
    Left = 420
    Top = 96
  end
end
