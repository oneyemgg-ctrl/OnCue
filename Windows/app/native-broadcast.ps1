$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes
$p = @(Get-Process -Name obs64 -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowHandle -ne 0 })
if ($p.Count -ne 1) { exit 2 }
$root = [System.Windows.Automation.AutomationElement]::FromHandle($p[0].MainWindowHandle)
$cond = New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::NameProperty, 'Manage Broadcast', [System.Windows.Automation.PropertyConditionFlags]::IgnoreCase)
$items = $root.FindAll([System.Windows.Automation.TreeScope]::Descendants, $cond)
$buttons = @($items | Where-Object { $_.Current.ControlType -eq [System.Windows.Automation.ControlType]::Button -and $_.Current.IsEnabled })
if ($buttons.Count -ne 1) { exit 3 }
$pattern = $null
if (-not $buttons[0].TryGetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern, [ref]$pattern)) { exit 4 }
$pattern.Invoke()
Write-Output 'ONCUE_OPEN_OK'
