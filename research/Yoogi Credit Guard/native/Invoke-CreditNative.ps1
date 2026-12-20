param(
  [Parameter(Mandatory=$true)][ValidateSet('Import','Smoke','Holdout','Stress','History','Combined')][string]$Stage,
  [ValidatePattern('^[A-Za-z0-9_-]+$')][string]$Run = ''
)

$ErrorActionPreference='Stop'
$root=$PSScriptRoot
$id='6FE846653CB9AC4D5ACECF98EF447F40'
$meta=Join-Path $env:APPDATA 'MetaQuotes'
$terminal=Join-Path $meta "Terminal\$id"
$program='C:\Program Files\MetaTrader 5 EXNESS - Copy\terminal64.exe'
$shared=Join-Path $meta 'Terminal\Common\Files\YoogiCredit1220'
$reportSource=Join-Path $terminal 'Tester'
if (!$Run) { $Run=$Stage }
if (Get-Process terminal64,metatester64 -ErrorAction SilentlyContinue) { throw 'An MT5 terminal or tester is already running' }
$account = @(Get-Content -LiteralPath (Join-Path $terminal 'config\common.ini'))
$login = @($account | Where-Object {$_ -match '^Login=\d+$'})
$server = @($account | Where-Object { $_ -eq 'Server=Exness-MT5Trial7' })
if ($login.Count -ne 1 -or $server.Count -ne 1) { throw 'The existing Exness demo profile is required' }
foreach ($path in @($shared,$reportSource,(Join-Path $terminal 'MQL5\Scripts'),(Join-Path $terminal 'MQL5\Experts'),(Join-Path $terminal 'MQL5\Profiles\Tester'))) {
  New-Item -Path $path -ItemType Directory -Force | Out-Null
}
$sourceData=Join-Path $root 'sessions.bin'
$sharedData=Join-Path $shared 'sessions.bin'
Copy-Item -LiteralPath $sourceData -Destination $sharedData -Force
$digest=(Get-FileHash -LiteralPath $sourceData -Algorithm SHA256).Hash
if ($digest -ne (Get-FileHash -LiteralPath $sharedData -Algorithm SHA256).Hash) { throw 'Daily input copy hash mismatch' }
$iniBody = @('[Common]',$server[0],$login[0],'KeepPrivate=1','NewsEnable=0',
             '[Experts]','AllowLiveTrading=0','AllowDllImport=0','Enabled=0')
if ($Stage -eq 'Import') {
  Copy-Item -LiteralPath (Join-Path $root 'YoogiCreditImport.ex5') -Destination (Join-Path $terminal 'MQL5\Scripts\YoogiCreditImport.ex5') -Force
  $iniBody += @('[StartUp]','Script=YoogiCreditImport','Symbol=EURUSDm','Period=M1','ShutdownTerminal=1')
} else {
  $binary=Join-Path $root 'YoogiCreditGuard.ex5'
  $expert=Join-Path $terminal 'MQL5\Experts\YoogiCreditGuard.ex5'
  Copy-Item -LiteralPath $binary -Destination $expert -Force
  $eaDigest=(Get-FileHash -LiteralPath $binary -Algorithm SHA256).Hash
  if ($eaDigest -ne (Get-FileHash -LiteralPath $expert -Algorithm SHA256).Hash) { throw 'EA copy hash mismatch' }
  $from='2020.01.01'; $through='2026.12.18'; $to='2026.12.19'; $fee='1.0'; $tax='0.15'; $jump='0.0'
  switch ($Stage) {
    'Smoke' {$through='2020.05.29'; $to='2020.05.30'}
    'Stress' {$fee='2.0'; $tax='0.30'; $jump='1.0'}
    'Combined' {$from='2008.01.01'}
    'History' {$from='2008.01.01'; $through='2019.12.31'; $to='2020.01.01'}
  }
  $preset="YoogiCredit-$Run.set"
  $presets=@("InpFirst=$from 00:00:00","InpLast=$through 00:00:00","InpRunName=$Run","InpFeeScale=$fee","InpDividendHaircut=$tax","InpGapInflator=$jump")
  [IO.File]::WriteAllLines((Join-Path $terminal "MQL5\Profiles\Tester\$preset"),$presets,[Text.Encoding]::ASCII)
  [IO.File]::WriteAllLines((Join-Path $root $preset),$presets,[Text.Encoding]::ASCII)
  $name="YoogiCredit-$Run.htm"
  $nativeReport=Join-Path $reportSource $name
  $localReport=Join-Path $root $name
  $trace=Join-Path $shared "Credit-$Run.csv"
  if ((Test-Path -LiteralPath $nativeReport) -or (Test-Path -LiteralPath $trace)) { throw 'Use a new run identifier to preserve existing results' }
  $iniBody+=@('[Tester]','Expert=YoogiCreditGuard.ex5',"ExpertParameters=$preset",'Symbol=SPY.YC1220','Period=H1',
              'Model=4','ExecutionMode=0','Optimization=0',"FromDate=$from","ToDate=$to",'ForwardMode=0',
              'Deposit=100000','Currency=USD','Leverage=1:100','UseLocal=1','UseRemote=0','UseCloud=0',
              'Visual=0',"Report=Tester\$name",'ReplaceReport=0','ShutdownTerminal=1')
  [ordered]@{Stage=$Stage;Run=$Run;start=$from;end=$through;deposit=100000;EA_SHA256=$eaDigest;Data_SHA256=$digest;fee=$fee;tax=$tax;jump=$jump} | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $root "Native-$Run.json") -Encoding utf8
}
$temp=Join-Path ([IO.Path]::GetTempPath()) ('YoogiCredit-'+[guid]::NewGuid().ToString()+'.ini')
try {
  [IO.File]::WriteAllLines($temp,$iniBody,[Text.Encoding]::ASCII)
  $start=[DateTime]::UtcNow
  $process=Start-Process -FilePath $program -ArgumentList ('/config:"{0}"' -f $temp) -WindowStyle Hidden -PassThru
  Write-Output "Started MT5 $Stage $Run PID $($process.Id)"
  $process.WaitForExit()
  if ($Stage -eq 'Import') {
    $marker=Join-Path $shared 'import-status.txt'
    if (-not (Test-Path -LiteralPath $marker -PathType Leaf) -or (Get-Item -LiteralPath $marker).LastWriteTimeUtc -lt $start) { throw 'Import did not complete' }
    Get-Content -LiteralPath $marker
  } else {
    if (-not (Test-Path -LiteralPath $nativeReport -PathType Leaf)) { throw 'MT5 report missing' }
    if (-not (Test-Path -LiteralPath $trace -PathType Leaf)) { throw 'EA daily trace missing' }
    $tail = Get-Content -LiteralPath $trace -Tail 1
    $fields = $tail.Split(',')
    if ($fields.Count -ne 12 -or $fields[0] -ne $through -or ($fields[5..8] -ne '0')) {
      throw "MT5 replay did not close every position on the intended last session for $Run"
    }
    Copy-Item -LiteralPath $nativeReport -Destination $localReport
    foreach ($suffix in @('.png','-hst.png','-mfemae.png','-holding.png')) {
      $chart=Join-Path $reportSource ('YoogiCredit-'+$Run+$suffix)
      if (Test-Path -LiteralPath $chart -PathType Leaf) { Copy-Item -LiteralPath $chart -Destination $root }
    }
    Copy-Item -LiteralPath $trace -Destination (Join-Path $root "Credit-$Run.csv")
    Get-Item -LiteralPath $localReport | Select-Object Name,Length
  }
} finally {
  if (Test-Path -LiteralPath $temp -PathType Leaf) { [IO.File]::Delete($temp) }
}
