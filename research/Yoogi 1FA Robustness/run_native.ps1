param(
    [Parameter(Mandatory=$true)][string]$TerminalData,
    [Parameter(Mandatory=$true)][string]$TerminalExe,
    [Parameter(Mandatory=$true)][string]$ExpertFile,
    [Parameter(Mandatory=$true)][string]$Output,
    [Parameter(Mandatory=$true)][ValidatePattern('^[A-Za-z0-9_-]+$')][string]$Tag,
    [string]$From = '2021.06.01',
    [string]$Until = '2026.01.01',
    [ValidateSet(1,2,4)][int]$Model = 1,
    [int]$Delay = 0,
    [double]$Deposit = 100000,
    [double]$Risk = 0.25,
    [int]$Score = 0,
    [int]$StopPips = 35,
    [double[]]$Weights = @(1,1,1,1,1),
    [int[]]$PairScores = @(0,0,0,0,0),
    [switch]$ContinuousMomentum,
    [switch]$Grid,
    [switch]$Portable
)
$ErrorActionPreference = 'Stop'
$invariant = [Globalization.CultureInfo]::InvariantCulture
$account = @(Get-Content -LiteralPath (Join-Path $TerminalData 'config\common.ini'))
$server = $account | Where-Object { $_ -match '^Server=[\w.-]+$' } | Select-Object -First 1
$login = $account | Where-Object { $_ -match '^Login=\d+$' } | Select-Object -First 1
if (!$server -or !$login) { throw 'The selected MT5 terminal must have a saved tester server and login.' }
if ($Weights.Count -ne 5) { throw 'Supply five pair weights in the order EURUSD, AUDUSD, USDCAD, EURGBP, NZDUSD.' }
if ($PairScores.Count -ne 5 -or @($PairScores | Where-Object {$_ -lt 0 -or $_ -gt 100}).Count) {
    throw 'Supply five scores from 0 to 100 in pair order. Zero uses the shared setting.'
}
$common = Join-Path $env:APPDATA 'MetaQuotes\Terminal\Common\Files'
$tester = Join-Path $TerminalData 'Tester'
$previous = @(Get-ChildItem -LiteralPath $tester -File -Filter "YG1FA-$Tag.*" -ErrorAction SilentlyContinue)
$previous += @(Get-ChildItem -LiteralPath $common -File -Filter "YG1FA-$Tag-*.csv" -ErrorAction SilentlyContinue)
if ($previous.Count) { throw "The tag $Tag was already used. Use a fresh tag for an independent run." }

New-Item -ItemType Directory -Force -Path $Output | Out-Null
$expert = Split-Path $ExpertFile -Leaf
$bounded = $expert -like '*AuditBounded*'
if ($Grid -and !$bounded) { throw 'The grid requires the bounded audit expert.' }
$dest = Join-Path $TerminalData "MQL5\Experts\$expert"
if ([IO.Path]::GetFullPath($ExpertFile) -ne [IO.Path]::GetFullPath($dest)) {
    Copy-Item -LiteralPath $ExpertFile -Destination $dest -Force
}

$preset = "YG1FA-Audit-$Tag.set"
$depositValue = $Deposit.ToString($invariant)
$riskValue = $Risk.ToString($invariant)
$settings = @('InpSetBalance=0','InpTesterWithdrawalEnabled=false')
if ($bounded) {
    $settings += "AuditRunTag=$Tag"
    if ($ContinuousMomentum) { $settings += 'AuditContinuousMomentum=true' }
    $pairs = @('EURUSD','AUDUSD','USDCAD','EURGBP','NZDUSD')
    for ($index=0; $index -lt $pairs.Count; $index++) {
        $settings += ('Audit{0}Weight={1}' -f $pairs[$index],$Weights[$index].ToString($invariant))
        if ($PairScores[$index] -gt 0) { $settings += ('Audit{0}Score={1}' -f $pairs[$index],$PairScores[$index]) }
    }
}
$optimization = 0
if ($Grid) {
    $optimization = 1
    $settings += @('InpRiskPercent=0.25||0.125||0.125||0.375||Y',
                   'AuditScore=90||90||5||100||Y','AuditStopPips=35||20||15||50||Y')
} else {
    $settings += "InpRiskPercent=$riskValue"
    if ($bounded) { $settings += @("AuditScore=$Score","AuditStopPips=$StopPips") }
}
$settings | Set-Content -LiteralPath (Join-Path $TerminalData "MQL5\Profiles\Tester\$preset") -Encoding Ascii

$report = "YG1FA-$Tag.htm"
$ini = Join-Path ([IO.Path]::GetTempPath()) ("YG1FA-$Tag-" + [guid]::NewGuid() + '.ini')
@('[Common]',$server,$login,'KeepPrivate=1','NewsEnable=0',
  '[Experts]','AllowLiveTrading=0','AllowDllImport=0','Enabled=0',
  '[Tester]',"Expert=$expert","ExpertParameters=$preset",'Symbol=EURUSDm','Period=M1',
  "Model=$Model","ExecutionMode=$Delay","Optimization=$optimization",'OptimizationCriterion=6',
  "FromDate=$From","ToDate=$Until",'ForwardMode=0',"Deposit=$depositValue",'Currency=USD','Leverage=1:100',
  'UseLocal=1','UseRemote=0','UseCloud=0','Visual=0',"Report=Tester\$report",'ReplaceReport=1','ShutdownTerminal=1') |
    Set-Content -LiteralPath $ini -Encoding Ascii
$arguments = '/config:"{0}"' -f $ini
if ($Portable) { $arguments = '/portable ' + $arguments }
try {
    $process = Start-Process -FilePath $TerminalExe -ArgumentList $arguments -PassThru -WindowStyle Hidden
    $process.WaitForExit()
} finally {
    Remove-Item -LiteralPath $ini -ErrorAction SilentlyContinue
}
$files = @(Get-ChildItem -LiteralPath $tester -File -Filter "YG1FA-$Tag.*" -ErrorAction SilentlyContinue)
if ($files.Count) { $files | Copy-Item -Destination $Output -Force }
Get-ChildItem -LiteralPath $tester -File -Filter "YG1FA-$Tag-*.png" -ErrorAction SilentlyContinue |
    Copy-Item -Destination $Output -Force
$deals = @(Get-ChildItem -LiteralPath $common -File -Filter "YG1FA-$Tag-*.csv" -ErrorAction SilentlyContinue)
if ($deals.Count) { $deals | Copy-Item -Destination $Output -Force }
$expectedDeals = 0
if ($Grid) { $expectedDeals = 27 }
elseif ($bounded) { $expectedDeals = 1 }
if ($files.Count -eq 0 -or $deals.Count -ne $expectedDeals) {
    throw "MT5 did not produce the expected results for $Tag. Inspect the tester logs. Found $($files.Count) reports and $($deals.Count) deal files."
}
Write-Output "Completed $Tag with $($files.Count) reports and $($deals.Count) deal files."
