param([string]$Sortie = ".\sonde_pi.txt", [double]$Minutes = 30)
# Sonde toutes les 2 s : ping, SSH (22), ChirpStack (8080), Node-RED (1880). Une ligne par changement d'état.
$ip = "192.168.137.131"
function Test-Port($p) { $c = New-Object Net.Sockets.TcpClient; try { $a = $c.BeginConnect($ip, $p, $null, $null); $ok = $a.AsyncWaitHandle.WaitOne(800) -and $c.Connected; $ok } catch { $false } finally { $c.Close() } }
function Test-Http($u) { try { $r = Invoke-WebRequest -UseBasicParsing -TimeoutSec 3 $u; $r.StatusCode } catch { if ($_.Exception.Response) { [int]$_.Exception.Response.StatusCode } else { 0 } } }
$w = New-Object IO.StreamWriter($Sortie, $true); $w.AutoFlush = $true
$avant = ""; $debut = Get-Date
while (((Get-Date) - $debut).TotalMinutes -lt $Minutes) {
  $ping = Test-Connection $ip -Count 1 -Quiet
  $etat = "ping=$([int]$ping) ssh=$([int](Test-Port 22))"
  if ($ping) { $etat += " chirpstack=$(Test-Http "http://${ip}:8080/") nodered=$(Test-Http "http://${ip}:1880/") dashboard=$(Test-Http "http://${ip}:1880/dashboard/simple")" }
  if ($etat -ne $avant) { $w.WriteLine((Get-Date).ToUniversalTime().ToString("HH:mm:ss") + "Z " + $etat); $avant = $etat }
  Start-Sleep -Seconds 2
}
$w.Close()

