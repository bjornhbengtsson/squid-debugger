object CopilotSpikeForm: TCopilotSpikeForm
  Left = 220
  Top = 160
  BorderStyle = bsToolWindow
  Caption = 'Router copilot - spike (read-only)'
  ClientHeight = 236
  ClientWidth = 440
  FormStyle = fsStayOnTop
  object lblTick: TLabel
    Left = 10
    Top = 10
    Width = 420
    Height = 13
    Caption = 'timer: not started'
  end
  object lblState: TLabel
    Left = 10
    Top = 32
    Width = 420
    Height = 13
    Caption = 'state.json: -'
  end
  object lblSel: TLabel
    Left = 10
    Top = 54
    Width = 420
    Height = 13
    Caption = 'selected: -'
  end
  object lblRoot: TLabel
    Left = 10
    Top = 76
    Width = 420
    Height = 13
    Caption = 'repo: -'
  end
  object lblUrl: TLabel
    Left = 10
    Top = 104
    Width = 420
    Height = 13
    Caption = 'URL test (TPS2121 datasheet, layout page 33):'
  end
  object edUrl: TEdit
    Left = 10
    Top = 122
    Width = 420
    Height = 21
    Text = 'https://www.ti.com/lit/ds/symlink/tps2121.pdf#page=33'
  end
  object btnOpenA: TButton
    Left = 10
    Top = 152
    Width = 135
    Height = 25
    Caption = 'Open A: Shell.Application'
    OnClick = btnOpenAClick
  end
  object btnOpenB: TButton
    Left = 152
    Top = 152
    Width = 135
    Height = 25
    Caption = 'Open B: WScript.Shell'
    OnClick = btnOpenBClick
  end
  object btnCopy: TButton
    Left = 294
    Top = 152
    Width = 136
    Height = 25
    Caption = 'C: copy to clipboard'
    OnClick = btnCopyClick
  end
  object lblResult: TLabel
    Left = 10
    Top = 188
    Width = 420
    Height = 13
    Caption = 'last action: -'
  end
  object btnClose: TButton
    Left = 355
    Top = 204
    Width = 75
    Height = 25
    Caption = 'Close'
    OnClick = btnCloseClick
  end
  object Timer1: TTimer
    Interval = 1000
    OnTimer = Timer1Timer
    Left = 300
    Top = 200
  end
end
