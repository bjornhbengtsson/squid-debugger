object CopilotHudForm: TCopilotHudForm
  Left = 220
  Top = 120
  BorderStyle = bsToolWindow
  Caption = 'Router copilot'
  ClientHeight = 548
  ClientWidth = 460
  Color = 2829099
  FormStyle = fsStayOnTop
  Font.Charset = DEFAULT_CHARSET
  Font.Color = 14474460
  Font.Height = -12
  Font.Name = 'Segoe UI'
  Font.Style = []
  ParentFont = False
  object secTop: TPanel
    Left = 0
    Top = 0
    Width = 460
    Height = 74
    BevelOuter = bvNone
    Caption = ''
    Color = 2829099
    ParentBackground = False
    Align = alTop
    object pnlBeat: TPanel
      Left = 0
      Top = 0
      Width = 460
      Height = 3
      BevelOuter = bvNone
      Caption = ''
      Color = 9868950
      ParentBackground = False
    end
    object pnlManual: TPanel
      Left = 8
      Top = 10
      Width = 74
      Height = 22
      BevelOuter = bvNone
      Caption = 'MANUAL'
      Color = 4473924
      ParentBackground = False
      Cursor = crHandPoint
      Tag = 0
      OnClick = pnlManualClick
      OnMouseDown = FlatDown
      OnMouseUp = FlatUp
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 14474460
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = [fsBold]
      ParentFont = False
    end
    object pnlAssist: TPanel
      Left = 86
      Top = 10
      Width = 74
      Height = 22
      BevelOuter = bvNone
      Caption = 'ASSIST'
      Color = 4473924
      ParentBackground = False
      Cursor = crHandPoint
      Tag = 0
      OnClick = pnlAssistClick
      OnMouseDown = FlatDown
      OnMouseUp = FlatUp
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 14474460
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = [fsBold]
      ParentFont = False
    end
    object pnlAuto: TPanel
      Left = 164
      Top = 10
      Width = 74
      Height = 22
      BevelOuter = bvNone
      Caption = 'AUTO'
      Color = 4473924
      ParentBackground = False
      Cursor = crHandPoint
      Tag = 0
      OnClick = pnlAutoClick
      OnMouseDown = FlatDown
      OnMouseUp = FlatUp
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 14474460
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = [fsBold]
      ParentFont = False
    end
    object lblPaused: TLabel
      Left = 244
      Top = 14
      Width = 56
      Height = 16
      AutoSize = False
      Caption = ''
      Transparent = True
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 2665195
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = [fsBold]
      ParentFont = False
    end
    object btnPause: TPanel
      Left = 304
      Top = 10
      Width = 70
      Height = 22
      BevelOuter = bvNone
      Caption = 'Pause'
      Color = 4473924
      ParentBackground = False
      Cursor = crHandPoint
      Tag = 0
      OnClick = btnPauseClick
      OnMouseDown = FlatDown
      OnMouseUp = FlatUp
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 14474460
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = []
      ParentFont = False
    end
    object btnCollapse: TPanel
      Left = 378
      Top = 10
      Width = 74
      Height = 22
      BevelOuter = bvNone
      Caption = 'Collapse'
      Color = 4473924
      ParentBackground = False
      Cursor = crHandPoint
      Tag = 0
      OnClick = btnCollapseClick
      OnMouseDown = FlatDown
      OnMouseUp = FlatUp
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 14474460
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = []
      ParentFont = False
    end
    object lblProgress: TLabel
      Left = 8
      Top = 38
      Width = 444
      Height = 16
      AutoSize = False
      Caption = 'progress: -'
      Transparent = True
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 14474460
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = [fsBold]
      ParentFont = False
    end
    object pnlBarBg: TPanel
      Left = 8
      Top = 58
      Width = 444
      Height = 6
      BevelOuter = bvNone
      Caption = ''
      Color = 1973790
      ParentBackground = False
    end
    object pnlBarFill: TPanel
      Left = 8
      Top = 58
      Width = 0
      Height = 6
      BevelOuter = bvNone
      Caption = ''
      Color = 14453760
      ParentBackground = False
    end
  end
  object secProp: TPanel
    Left = 0
    Top = 74
    Width = 460
    Height = 138
    BevelOuter = bvNone
    Caption = ''
    Color = 2829099
    ParentBackground = False
    Align = alTop
    object secPropHdr: TPanel
      Left = 0
      Top = 0
      Width = 460
      Height = 22
      BevelOuter = bvNone
      Caption = ''
      Color = 3815994
      ParentBackground = False
      Alignment = taLeftJustify
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 14474460
      Font.Height = -11
      Font.Name = 'Segoe UI'
      Font.Style = [fsBold]
      ParentFont = False
      object lblPropHdr: TLabel
        Left = 8
        Top = 4
        Width = 300
        Height = 15
        AutoSize = False
        Caption = 'PROPOSAL'
        Transparent = True
        Font.Charset = DEFAULT_CHARSET
        Font.Color = 14474460
        Font.Height = -11
        Font.Name = 'Segoe UI'
        Font.Style = [fsBold]
        ParentFont = False
      end
    end
    object btnPrev: TPanel
      Left = 386
      Top = 2
      Width = 32
      Height = 18
      BevelOuter = bvNone
      Caption = '<'
      Color = 4473924
      ParentBackground = False
      Cursor = crHandPoint
      Tag = 0
      OnClick = btnPrevClick
      OnMouseDown = FlatDown
      OnMouseUp = FlatUp
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 14474460
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = []
      ParentFont = False
    end
    object btnNext: TPanel
      Left = 420
      Top = 2
      Width = 32
      Height = 18
      BevelOuter = bvNone
      Caption = '>'
      Color = 4473924
      ParentBackground = False
      Cursor = crHandPoint
      Tag = 0
      OnClick = btnNextClick
      OnMouseDown = FlatDown
      OnMouseUp = FlatUp
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 14474460
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = []
      ParentFont = False
    end
    object lblProp: TLabel
      Left = 8
      Top = 28
      Width = 444
      Height = 48
      AutoSize = False
      Caption = 'none'
      Transparent = True
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 14474460
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = []
      ParentFont = False
      WordWrap = True
    end
    object btnGhost: TPanel
      Left = 8
      Top = 78
      Width = 100
      Height = 22
      BevelOuter = bvNone
      Caption = 'Show ghost'
      Color = 4473924
      ParentBackground = False
      Cursor = crHandPoint
      Tag = 0
      OnClick = btnGhostClick
      OnMouseDown = FlatDown
      OnMouseUp = FlatUp
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 14474460
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = []
      ParentFont = False
    end
    object btnGhostClear: TPanel
      Left = 112
      Top = 78
      Width = 100
      Height = 22
      BevelOuter = bvNone
      Caption = 'Clear ghost'
      Color = 4473924
      ParentBackground = False
      Cursor = crHandPoint
      Tag = 0
      OnClick = btnGhostClearClick
      OnMouseDown = FlatDown
      OnMouseUp = FlatUp
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 14474460
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = []
      ParentFont = False
    end
    object btnAccept: TPanel
      Left = 224
      Top = 78
      Width = 72
      Height = 22
      BevelOuter = bvNone
      Caption = 'Accept'
      Color = 12480000
      ParentBackground = False
      Cursor = crHandPoint
      Tag = 1
      OnClick = btnAcceptClick
      OnMouseDown = FlatDown
      OnMouseUp = FlatUp
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 14474460
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = [fsBold]
      ParentFont = False
    end
    object btnAcceptLock: TPanel
      Left = 300
      Top = 78
      Width = 84
      Height = 22
      BevelOuter = bvNone
      Caption = 'Accept + lock'
      Color = 4473924
      ParentBackground = False
      Cursor = crHandPoint
      Tag = 0
      OnClick = btnAcceptLockClick
      OnMouseDown = FlatDown
      OnMouseUp = FlatUp
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 14474460
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = []
      ParentFont = False
    end
    object btnReject: TPanel
      Left = 388
      Top = 78
      Width = 64
      Height = 22
      BevelOuter = bvNone
      Caption = 'Reject'
      Color = 4473924
      ParentBackground = False
      Cursor = crHandPoint
      Tag = 0
      OnClick = btnRejectClick
      OnMouseDown = FlatDown
      OnMouseUp = FlatUp
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 14474460
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = []
      ParentFont = False
    end
    object lblBatch: TLabel
      Left = 8
      Top = 112
      Width = 210
      Height = 16
      AutoSize = False
      Caption = 'batch: none'
      Transparent = True
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 9868950
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = []
      ParentFont = False
    end
    object btnBatch: TPanel
      Left = 224
      Top = 108
      Width = 130
      Height = 22
      BevelOuter = bvNone
      Caption = 'Accept batch (0)'
      Color = 4473924
      ParentBackground = False
      Cursor = crHandPoint
      Tag = 0
      OnClick = btnBatchClick
      OnMouseDown = FlatDown
      OnMouseUp = FlatUp
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 14474460
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = []
      ParentFont = False
    end
    object btnRoute: TPanel
      Left = 358
      Top = 108
      Width = 94
      Height = 22
      BevelOuter = bvNone
      Caption = 'Route board'
      Color = 4473924
      ParentBackground = False
      Cursor = crHandPoint
      Tag = 0
      OnClick = btnRouteClick
      OnMouseDown = FlatDown
      OnMouseUp = FlatUp
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 14474460
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = []
      ParentFont = False
    end
  end
  object secSel: TPanel
    Left = 0
    Top = 212
    Width = 460
    Height = 56
    BevelOuter = bvNone
    Caption = ''
    Color = 2829099
    ParentBackground = False
    Align = alTop
    object secSelHdr: TPanel
      Left = 0
      Top = 0
      Width = 460
      Height = 22
      BevelOuter = bvNone
      Caption = '  SELECTION'
      Color = 3815994
      ParentBackground = False
      Alignment = taLeftJustify
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 14474460
      Font.Height = -11
      Font.Name = 'Segoe UI'
      Font.Style = [fsBold]
      ParentFont = False
    end
    object btnPropose: TPanel
      Left = 8
      Top = 28
      Width = 100
      Height = 22
      BevelOuter = bvNone
      Caption = 'Propose'
      Color = 4473924
      ParentBackground = False
      Cursor = crHandPoint
      Tag = 0
      OnClick = btnProposeClick
      OnMouseDown = FlatDown
      OnMouseUp = FlatUp
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 14474460
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = []
      ParentFont = False
    end
    object btnAutoProp: TPanel
      Left = 112
      Top = 28
      Width = 100
      Height = 22
      BevelOuter = bvNone
      Caption = 'Auto: on'
      Color = 4473924
      ParentBackground = False
      Cursor = crHandPoint
      Tag = 0
      OnClick = btnAutoPropClick
      OnMouseDown = FlatDown
      OnMouseUp = FlatUp
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 14474460
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = []
      ParentFont = False
    end
    object btnLock: TPanel
      Left = 224
      Top = 28
      Width = 112
      Height = 22
      BevelOuter = bvNone
      Caption = 'Lock selection'
      Color = 4473924
      ParentBackground = False
      Cursor = crHandPoint
      Tag = 0
      OnClick = btnLockClick
      OnMouseDown = FlatDown
      OnMouseUp = FlatUp
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 14474460
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = []
      ParentFont = False
    end
    object btnRelease: TPanel
      Left = 340
      Top = 28
      Width = 112
      Height = 22
      BevelOuter = bvNone
      Caption = 'Release selection'
      Color = 4473924
      ParentBackground = False
      Cursor = crHandPoint
      Tag = 0
      OnClick = btnReleaseClick
      OnMouseDown = FlatDown
      OnMouseUp = FlatUp
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 14474460
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = []
      ParentFont = False
    end
  end
  object secParts: TPanel
    Left = 0
    Top = 268
    Width = 460
    Height = 24
    BevelOuter = bvNone
    Caption = ''
    Color = 2829099
    ParentBackground = False
    Align = alTop
    object secPartsHdr: TPanel
      Left = 0
      Top = 0
      Width = 460
      Height = 22
      BevelOuter = bvNone
      Caption = ''
      Color = 3815994
      ParentBackground = False
      Alignment = taLeftJustify
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 14474460
      Font.Height = -11
      Font.Name = 'Segoe UI'
      Font.Style = [fsBold]
      ParentFont = False
      Cursor = crHandPoint
      OnClick = pnlPartsHdrClick
      object lblPartsHdr: TLabel
        Left = 8
        Top = 4
        Width = 444
        Height = 15
        AutoSize = False
        Caption = '> PARTS IN PLAY'
        Transparent = True
        Font.Charset = DEFAULT_CHARSET
        Font.Color = 14474460
        Font.Height = -11
        Font.Name = 'Segoe UI'
        Font.Style = [fsBold]
        ParentFont = False
        Cursor = crHandPoint
        OnClick = pnlPartsHdrClick
      end
    end
    object btnSch: TPanel
      Left = 8
      Top = 28
      Width = 200
      Height = 22
      BevelOuter = bvNone
      Caption = 'Schematic'
      Color = 4473924
      ParentBackground = False
      Cursor = crHandPoint
      Tag = 0
      OnClick = btnSchClick
      OnMouseDown = FlatDown
      OnMouseUp = FlatUp
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 14474460
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = []
      ParentFont = False
    end
    object lblMore: TLabel
      Left = 216
      Top = 32
      Width = 236
      Height = 16
      AutoSize = False
      Caption = ''
      Transparent = True
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 9868950
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = []
      ParentFont = False
    end
    object lblPart1: TLabel
      Left = 8
      Top = 60
      Width = 180
      Height = 16
      AutoSize = False
      Caption = ''
      Transparent = True
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 14474460
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = []
      ParentFont = False
    end
    object btnDs1: TPanel
      Left = 192
      Top = 56
      Width = 66
      Height = 22
      BevelOuter = bvNone
      Caption = 'Datasheet'
      Color = 4473924
      ParentBackground = False
      Cursor = crHandPoint
      Tag = 0
      OnClick = btnDs1Click
      OnMouseDown = FlatDown
      OnMouseUp = FlatUp
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 14474460
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = []
      ParentFont = False
    end
    object btnCopy1: TPanel
      Left = 262
      Top = 56
      Width = 44
      Height = 22
      BevelOuter = bvNone
      Caption = 'Copy'
      Color = 4473924
      ParentBackground = False
      Cursor = crHandPoint
      Tag = 0
      OnClick = btnCopy1Click
      OnMouseDown = FlatDown
      OnMouseUp = FlatUp
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 14474460
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = []
      ParentFont = False
    end
    object btnLay1: TPanel
      Left = 310
      Top = 56
      Width = 90
      Height = 22
      BevelOuter = bvNone
      Caption = 'Layout'
      Color = 4473924
      ParentBackground = False
      Cursor = crHandPoint
      Tag = 0
      OnClick = btnLay1Click
      OnMouseDown = FlatDown
      OnMouseUp = FlatUp
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 14474460
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = []
      ParentFont = False
    end
    object btnNotes1: TPanel
      Left = 404
      Top = 56
      Width = 48
      Height = 22
      BevelOuter = bvNone
      Caption = 'Notes'
      Color = 4473924
      ParentBackground = False
      Cursor = crHandPoint
      Tag = 0
      OnClick = btnNotes1Click
      OnMouseDown = FlatDown
      OnMouseUp = FlatUp
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 14474460
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = []
      ParentFont = False
    end
    object lblPart2: TLabel
      Left = 8
      Top = 86
      Width = 180
      Height = 16
      AutoSize = False
      Caption = ''
      Transparent = True
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 14474460
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = []
      ParentFont = False
    end
    object btnDs2: TPanel
      Left = 192
      Top = 82
      Width = 66
      Height = 22
      BevelOuter = bvNone
      Caption = 'Datasheet'
      Color = 4473924
      ParentBackground = False
      Cursor = crHandPoint
      Tag = 0
      OnClick = btnDs2Click
      OnMouseDown = FlatDown
      OnMouseUp = FlatUp
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 14474460
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = []
      ParentFont = False
    end
    object btnCopy2: TPanel
      Left = 262
      Top = 82
      Width = 44
      Height = 22
      BevelOuter = bvNone
      Caption = 'Copy'
      Color = 4473924
      ParentBackground = False
      Cursor = crHandPoint
      Tag = 0
      OnClick = btnCopy2Click
      OnMouseDown = FlatDown
      OnMouseUp = FlatUp
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 14474460
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = []
      ParentFont = False
    end
    object btnLay2: TPanel
      Left = 310
      Top = 82
      Width = 90
      Height = 22
      BevelOuter = bvNone
      Caption = 'Layout'
      Color = 4473924
      ParentBackground = False
      Cursor = crHandPoint
      Tag = 0
      OnClick = btnLay2Click
      OnMouseDown = FlatDown
      OnMouseUp = FlatUp
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 14474460
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = []
      ParentFont = False
    end
    object btnNotes2: TPanel
      Left = 404
      Top = 82
      Width = 48
      Height = 22
      BevelOuter = bvNone
      Caption = 'Notes'
      Color = 4473924
      ParentBackground = False
      Cursor = crHandPoint
      Tag = 0
      OnClick = btnNotes2Click
      OnMouseDown = FlatDown
      OnMouseUp = FlatUp
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 14474460
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = []
      ParentFont = False
    end
    object lblPart3: TLabel
      Left = 8
      Top = 112
      Width = 180
      Height = 16
      AutoSize = False
      Caption = ''
      Transparent = True
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 14474460
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = []
      ParentFont = False
    end
    object btnDs3: TPanel
      Left = 192
      Top = 108
      Width = 66
      Height = 22
      BevelOuter = bvNone
      Caption = 'Datasheet'
      Color = 4473924
      ParentBackground = False
      Cursor = crHandPoint
      Tag = 0
      OnClick = btnDs3Click
      OnMouseDown = FlatDown
      OnMouseUp = FlatUp
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 14474460
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = []
      ParentFont = False
    end
    object btnCopy3: TPanel
      Left = 262
      Top = 108
      Width = 44
      Height = 22
      BevelOuter = bvNone
      Caption = 'Copy'
      Color = 4473924
      ParentBackground = False
      Cursor = crHandPoint
      Tag = 0
      OnClick = btnCopy3Click
      OnMouseDown = FlatDown
      OnMouseUp = FlatUp
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 14474460
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = []
      ParentFont = False
    end
    object btnLay3: TPanel
      Left = 310
      Top = 108
      Width = 90
      Height = 22
      BevelOuter = bvNone
      Caption = 'Layout'
      Color = 4473924
      ParentBackground = False
      Cursor = crHandPoint
      Tag = 0
      OnClick = btnLay3Click
      OnMouseDown = FlatDown
      OnMouseUp = FlatUp
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 14474460
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = []
      ParentFont = False
    end
    object btnNotes3: TPanel
      Left = 404
      Top = 108
      Width = 48
      Height = 22
      BevelOuter = bvNone
      Caption = 'Notes'
      Color = 4473924
      ParentBackground = False
      Cursor = crHandPoint
      Tag = 0
      OnClick = btnNotes3Click
      OnMouseDown = FlatDown
      OnMouseUp = FlatUp
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 14474460
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = []
      ParentFont = False
    end
    object lblPart4: TLabel
      Left = 8
      Top = 138
      Width = 180
      Height = 16
      AutoSize = False
      Caption = ''
      Transparent = True
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 14474460
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = []
      ParentFont = False
    end
    object btnDs4: TPanel
      Left = 192
      Top = 134
      Width = 66
      Height = 22
      BevelOuter = bvNone
      Caption = 'Datasheet'
      Color = 4473924
      ParentBackground = False
      Cursor = crHandPoint
      Tag = 0
      OnClick = btnDs4Click
      OnMouseDown = FlatDown
      OnMouseUp = FlatUp
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 14474460
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = []
      ParentFont = False
    end
    object btnCopy4: TPanel
      Left = 262
      Top = 134
      Width = 44
      Height = 22
      BevelOuter = bvNone
      Caption = 'Copy'
      Color = 4473924
      ParentBackground = False
      Cursor = crHandPoint
      Tag = 0
      OnClick = btnCopy4Click
      OnMouseDown = FlatDown
      OnMouseUp = FlatUp
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 14474460
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = []
      ParentFont = False
    end
    object btnLay4: TPanel
      Left = 310
      Top = 134
      Width = 90
      Height = 22
      BevelOuter = bvNone
      Caption = 'Layout'
      Color = 4473924
      ParentBackground = False
      Cursor = crHandPoint
      Tag = 0
      OnClick = btnLay4Click
      OnMouseDown = FlatDown
      OnMouseUp = FlatUp
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 14474460
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = []
      ParentFont = False
    end
    object btnNotes4: TPanel
      Left = 404
      Top = 134
      Width = 48
      Height = 22
      BevelOuter = bvNone
      Caption = 'Notes'
      Color = 4473924
      ParentBackground = False
      Cursor = crHandPoint
      Tag = 0
      OnClick = btnNotes4Click
      OnMouseDown = FlatDown
      OnMouseUp = FlatUp
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 14474460
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = []
      ParentFont = False
    end
    object lblNotes: TLabel
      Left = 8
      Top = 162
      Width = 444
      Height = 122
      AutoSize = False
      Caption = ''
      Transparent = True
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 14474460
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = []
      ParentFont = False
      WordWrap = True
    end
  end
  object secBoard: TPanel
    Left = 0
    Top = 292
    Width = 460
    Height = 192
    BevelOuter = bvNone
    Caption = ''
    Color = 2829099
    ParentBackground = False
    Align = alTop
    object secBoardHdr: TPanel
      Left = 0
      Top = 0
      Width = 460
      Height = 22
      BevelOuter = bvNone
      Caption = '  BOARD AND CHECKS'
      Color = 3815994
      ParentBackground = False
      Alignment = taLeftJustify
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 14474460
      Font.Height = -11
      Font.Name = 'Segoe UI'
      Font.Style = [fsBold]
      ParentFont = False
    end
    object lblOwners: TLabel
      Left = 8
      Top = 32
      Width = 290
      Height = 16
      AutoSize = False
      Caption = 'owners: -'
      Transparent = True
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 9868950
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = []
      ParentFont = False
    end
    object btnDump: TPanel
      Left = 300
      Top = 28
      Width = 74
      Height = 22
      BevelOuter = bvNone
      Caption = 'Dump board'
      Color = 4473924
      ParentBackground = False
      Cursor = crHandPoint
      Tag = 0
      OnClick = btnDumpClick
      OnMouseDown = FlatDown
      OnMouseUp = FlatUp
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 14474460
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = []
      ParentFont = False
    end
    object btnAuto: TPanel
      Left = 378
      Top = 28
      Width = 74
      Height = 22
      BevelOuter = bvNone
      Caption = 'Auto: off'
      Color = 4473924
      ParentBackground = False
      Cursor = crHandPoint
      Tag = 0
      OnClick = btnAutoClick
      OnMouseDown = FlatDown
      OnMouseUp = FlatUp
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 14474460
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = []
      ParentFont = False
    end
    object lblCkM1: TLabel
      Left = 8
      Top = 56
      Width = 34
      Height = 16
      AutoSize = False
      Caption = ''
      Transparent = True
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 9868950
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = [fsBold]
      ParentFont = False
    end
    object lblCk1: TLabel
      Left = 44
      Top = 56
      Width = 408
      Height = 16
      AutoSize = False
      Caption = ''
      Transparent = True
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 14474460
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = []
      ParentFont = False
    end
    object lblCkM2: TLabel
      Left = 8
      Top = 72
      Width = 34
      Height = 16
      AutoSize = False
      Caption = ''
      Transparent = True
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 9868950
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = [fsBold]
      ParentFont = False
    end
    object lblCk2: TLabel
      Left = 44
      Top = 72
      Width = 408
      Height = 16
      AutoSize = False
      Caption = ''
      Transparent = True
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 14474460
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = []
      ParentFont = False
    end
    object lblCkM3: TLabel
      Left = 8
      Top = 88
      Width = 34
      Height = 16
      AutoSize = False
      Caption = ''
      Transparent = True
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 9868950
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = [fsBold]
      ParentFont = False
    end
    object lblCk3: TLabel
      Left = 44
      Top = 88
      Width = 408
      Height = 16
      AutoSize = False
      Caption = ''
      Transparent = True
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 14474460
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = []
      ParentFont = False
    end
    object lblCkM4: TLabel
      Left = 8
      Top = 104
      Width = 34
      Height = 16
      AutoSize = False
      Caption = ''
      Transparent = True
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 9868950
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = [fsBold]
      ParentFont = False
    end
    object lblCk4: TLabel
      Left = 44
      Top = 104
      Width = 408
      Height = 16
      AutoSize = False
      Caption = ''
      Transparent = True
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 14474460
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = []
      ParentFont = False
    end
    object lblCkM5: TLabel
      Left = 8
      Top = 120
      Width = 34
      Height = 16
      AutoSize = False
      Caption = ''
      Transparent = True
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 9868950
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = [fsBold]
      ParentFont = False
    end
    object lblCk5: TLabel
      Left = 44
      Top = 120
      Width = 408
      Height = 16
      AutoSize = False
      Caption = ''
      Transparent = True
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 14474460
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = []
      ParentFont = False
    end
    object lblCkM6: TLabel
      Left = 8
      Top = 136
      Width = 34
      Height = 16
      AutoSize = False
      Caption = ''
      Transparent = True
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 9868950
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = [fsBold]
      ParentFont = False
    end
    object lblCk6: TLabel
      Left = 44
      Top = 136
      Width = 408
      Height = 16
      AutoSize = False
      Caption = ''
      Transparent = True
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 14474460
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = []
      ParentFont = False
    end
    object lblCkM7: TLabel
      Left = 8
      Top = 152
      Width = 34
      Height = 16
      AutoSize = False
      Caption = ''
      Transparent = True
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 9868950
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = [fsBold]
      ParentFont = False
    end
    object lblCk7: TLabel
      Left = 44
      Top = 152
      Width = 408
      Height = 16
      AutoSize = False
      Caption = ''
      Transparent = True
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 14474460
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = []
      ParentFont = False
    end
    object lblCkM8: TLabel
      Left = 8
      Top = 168
      Width = 34
      Height = 16
      AutoSize = False
      Caption = ''
      Transparent = True
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 9868950
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = [fsBold]
      ParentFont = False
    end
    object lblCk8: TLabel
      Left = 44
      Top = 168
      Width = 408
      Height = 16
      AutoSize = False
      Caption = ''
      Transparent = True
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 14474460
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = []
      ParentFont = False
    end
  end
  object secFoot: TPanel
    Left = 0
    Top = 484
    Width = 460
    Height = 64
    BevelOuter = bvNone
    Caption = ''
    Color = 2368548
    ParentBackground = False
    Align = alTop
    object lblMsg: TLabel
      Left = 8
      Top = 6
      Width = 444
      Height = 30
      AutoSize = False
      Caption = ''
      Transparent = True
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 14474460
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = []
      ParentFont = False
      WordWrap = True
    end
    object lblStatus: TLabel
      Left = 8
      Top = 42
      Width = 336
      Height = 16
      AutoSize = False
      Caption = 'not started'
      Transparent = True
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 9868950
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = []
      ParentFont = False
    end
    object btnStart: TPanel
      Left = 352
      Top = 38
      Width = 100
      Height = 22
      BevelOuter = bvNone
      Caption = 'Start copilot'
      Color = 12480000
      ParentBackground = False
      Cursor = crHandPoint
      Tag = 1
      OnClick = btnStartClick
      OnMouseDown = FlatDown
      OnMouseUp = FlatUp
      Font.Charset = DEFAULT_CHARSET
      Font.Color = 14474460
      Font.Height = -12
      Font.Name = 'Segoe UI'
      Font.Style = [fsBold]
      ParentFont = False
    end
  end
  object edUrl: TEdit
    Left = -1000
    Top = 0
    Width = 100
    Height = 21
    TabStop = False
  end
  object Timer1: TTimer
    Interval = 1000
    OnTimer = Timer1Timer
    Left = 420
    Top = 96
  end
end
