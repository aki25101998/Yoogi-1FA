$ErrorActionPreference = 'Stop'
$finalDir = 'D:\Project\yoogi 1fa\research\Yoogi ECB Final'
$repDir = Join-Path $finalDir 'mt5_reports_v2'
New-Item -ItemType Directory -Path $repDir -Force | Out-Null

$id = '6FE846653CB9AC4D5ACECF98EF447F40'
$term = Join-Path $env:APPDATA "MetaQuotes\Terminal\$id"
$prog = 'C:\Program Files\MetaTrader 5 EXNESS - Copy\terminal64.exe'
$me   = 'C:\Program Files\MetaTrader 5 EXNESS - Copy\metaeditor64.exe'

Start-Process -FilePath $me -ArgumentList "/compile:`"$finalDir\YoogiECBAuto_v2.mq5`" /log:`"$finalDir\compile_YoogiECBAuto_v2.log`"" -Wait -PassThru -WindowStyle Hidden | Out-Null
Get-Content "$finalDir\compile_YoogiECBAuto_v2.log" -Tail 6
if (-not (Test-Path "$finalDir\YoogiECBAuto_v2.ex5")) { throw "Compile failed!" }
Copy-Item "$finalDir\YoogiECBAuto_v2.ex5" (Join-Path $term 'MQL5\Experts\YoogiECBAuto_v2.ex5') -Force

$acct = @(Get-Content -LiteralPath (Join-Path $term 'config\common.ini'))
$login = @($acct | Where-Object { $_ -match '^Login=\d+$' })[0]
$srv = @($acct | Where-Object { $_ -eq 'Server=Exness-MT5Trial7' })[0]
$reportSrc = Join-Path $term 'Tester'

foreach ($m in @(
  @{Code=1; Name='SAFE'},
  @{Code=0; Name='BALANCED'},
  @{Code=2; Name='GROWTH'}
)) {
  $preset = "YECBV2-$($m.Name).set"
  $lines = @("InpMode=$($m.Code)", 'InpAllowDemo=true', 'InpAllowLive=false')
  [IO.File]::WriteAllLines((Join-Path $term "MQL5\Profiles\Tester\$preset"), $lines, [Text.Encoding]::ASCII)
  $rep = "YECBV2-$($m.Name).htm"
  Remove-Item (Join-Path $reportSrc $rep) -ErrorAction SilentlyContinue
  $iniBody = @(
    '[Common]',$srv,$login,'KeepPrivate=1','NewsEnable=0',
    '[Experts]','AllowLiveTrading=0','AllowDllImport=0','Enabled=0',
    '[Tester]','Expert=YoogiECBAuto_v2.ex5',"ExpertParameters=$preset",
    'Symbol=EURUSD.YG26R','Period=M1','Model=4','ExecutionMode=0','Optimization=0',
    'FromDate=2015.08.10','ToDate=2026.12.19','ForwardMode=0',
    'Deposit=100000','Currency=USD','Leverage=1:100',
    'UseLocal=1','UseRemote=0','UseCloud=0','Visual=0',
    "Report=Tester\$rep",'ReplaceReport=1','ShutdownTerminal=1'
  )
  $ini = Join-Path ([IO.Path]::GetTempPath()) ("YECBV2-$($m.Name)-" + [guid]::NewGuid() + '.ini')
  try {
    [IO.File]::WriteAllLines($ini, $iniBody, [Text.Encoding]::ASCII)
    $t0 = Get-Date
    $p = Start-Process -FilePath $prog -ArgumentList ('/config:"{0}"' -f $ini) -WindowStyle Hidden -PassThru
    $p.WaitForExit()
    $el = [math]::Round(((Get-Date)-$t0).TotalSeconds, 1)
    if (-not (Test-Path (Join-Path $reportSrc $rep))) { throw "Missing report $rep" }
    Copy-Item (Join-Path $reportSrc $rep) (Join-Path $repDir $rep) -Force
    Write-Host "OK YECBV2-$($m.Name) elapsed=${el}s size=$((Get-Item (Join-Path $repDir $rep)).Length)"
  } finally {
    Remove-Item $ini -ErrorAction SilentlyContinue
  }
}
Write-Host "ALL 3 V2 RUNS COMPLETE."
