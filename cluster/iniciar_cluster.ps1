<#
.SYNOPSIS
  Arranca las tres VM Alpine del clúster (nodo0 coordinador, nodo1 y nodo2 workers).

.DESCRIPTION
  Cada VM corre en su propio proceso QEMU, con su propio disco qcow2 y su propia
  red user-mode. Los puertos reenviados quedan solo en 127.0.0.1 (tabla 2.5 de la guía):

    nodo0  127.0.0.1:2220 -> 22    SSH coordinador
    nodo1  127.0.0.1:2221 -> 22    SSH worker 1
    nodo2  127.0.0.1:2222 -> 22    SSH worker 2
    nodo1  127.0.0.1:9001 -> 9000  TCP worker 1
    nodo2  127.0.0.1:9002 -> 9000  TCP worker 2

  Además, la consola serie de cada nodo queda en 127.0.0.1:4550/4551/4552
  (sirve para administrar la VM aunque falle la red) y el monitor de QEMU en
  127.0.0.1:4560/4561/4562 (lo usa detener_cluster.ps1 para el apagado ACPI).

.EXAMPLE
  .\iniciar_cluster.ps1                    # 256 MB y 1 vCPU por nodo, con ventana
  .\iniciar_cluster.ps1 -RamMB 512 -SinVentana
  .\iniciar_cluster.ps1 -Acelerador tcg    # emulación pura, sin WHPX
  .\iniciar_cluster.ps1 -CarpetaDiscos D:\vm   # discos qcow2 en otra carpeta

  Proyecto final: por defecto reutiliza los discos de las VM de la Guía 2.
  No se copian porque pesan ~700 MB y el disco C tiene poco espacio libre.
#>
param(
    [int]$RamMB = 256,
    [int]$Vcpu = 1,
    [ValidateSet('whpx', 'tcg')][string]$Acelerador = 'whpx',
    [switch]$SinVentana,
    [string]$CarpetaDiscos = (Join-Path $env:USERPROFILE 'Desktop\TRABAJO-2-INFRAESTRUCTURA\guia-2\experimentos\D_cluster_qemu\vm')
)

$ErrorActionPreference = 'Stop'
$aqui = $PSScriptRoot
$qemu = 'C:\Program Files\qemu\qemu-system-x86_64.exe'

$nodos = @(
    @{ Nombre = 'nodo0'; Ssh = 2220; Tcp = $null; Serie = 4550; Monitor = 4560 },
    @{ Nombre = 'nodo1'; Ssh = 2221; Tcp = 9001; Serie = 4551; Monitor = 4561 },
    @{ Nombre = 'nodo2'; Ssh = 2222; Tcp = 9002; Serie = 4552; Monitor = 4562 }
)

# Los puertos del anfitrión tienen que estar libres
$ocupados = foreach ($n in $nodos) {
    foreach ($p in @($n.Ssh, $n.Tcp, $n.Serie, $n.Monitor)) {
        if ($p -and (Get-NetTCPConnection -LocalPort $p -State Listen -ErrorAction SilentlyContinue)) { $p }
    }
}
if ($ocupados) { throw "Puertos ocupados: $($ocupados -join ', '). ¿El clúster ya está corriendo?" }

$registro = Join-Path $aqui 'registros'
New-Item -ItemType Directory -Force $registro | Out-Null

foreach ($n in $nodos) {
    $disco = Join-Path $CarpetaDiscos "$($n.Nombre).qcow2"
    if (-not (Test-Path $disco)) { throw "Falta $disco. Instálalo con instalar_nodo.py o indica -CarpetaDiscos." }

    $red = "user,id=net0,hostfwd=tcp:127.0.0.1:$($n.Ssh)-:22"
    if ($n.Tcp) { $red += ",hostfwd=tcp:127.0.0.1:$($n.Tcp)-:9000" }

    $argumentos = @(
        '-name', $n.Nombre,
        '-accel', $Acelerador,
        '-m', $RamMB, '-smp', $Vcpu,
        '-drive', "file=$disco,format=qcow2",
        '-netdev', $red,
        '-device', 'e1000,netdev=net0',
        '-serial', "tcp:127.0.0.1:$($n.Serie),server=on,wait=off",
        '-monitor', "tcp:127.0.0.1:$($n.Monitor),server=on,wait=off"
    )
    if ($SinVentana) { $argumentos += @('-display', 'none') }

    $p = Start-Process -FilePath $qemu -ArgumentList $argumentos -PassThru -WindowStyle Hidden `
        -RedirectStandardError (Join-Path $registro "qemu_$($n.Nombre).err")
    "{0}  PID {1,-6} RAM {2} MB  vCPU {3}  accel {4}  SSH 127.0.0.1:{5}{6}" -f `
        $n.Nombre, $p.Id, $RamMB, $Vcpu, $Acelerador, $n.Ssh, $(if ($n.Tcp) { "  TCP 127.0.0.1:$($n.Tcp)" } else { '' })
}

# Deja constancia de la configuración usada (para el informe)
[pscustomobject]@{
    fecha = (Get-Date).ToString('s'); ram_mb = $RamMB; vcpu = $Vcpu; acelerador = $Acelerador
    qemu = (& $qemu --version | Select-Object -First 1)
} | ConvertTo-Json | Set-Content -Encoding utf8 (Join-Path $registro 'config_cluster.json')

# QEMU abre el puerto del anfitrión apenas parte, antes de que el invitado arranque:
# que el puerto acepte conexiones no prueba nada (sección 2.11 de la guía).
# Se espera a que sshd del invitado envíe su saludo "SSH-2.0-...".
function Get-SaludoSsh([int]$Puerto) {
    $cliente = New-Object System.Net.Sockets.TcpClient
    try {
        $cliente.Connect('127.0.0.1', $Puerto)
        $flujo = $cliente.GetStream()
        $flujo.ReadTimeout = 3000
        $buf = New-Object byte[] 64
        $n = $flujo.Read($buf, 0, 64)
        return [Text.Encoding]::ASCII.GetString($buf, 0, $n).Trim()
    } catch { return $null } finally { $cliente.Close() }
}

Write-Host "`nEsperando que sshd responda en los tres nodos..."
$limite = (Get-Date).AddSeconds(240)
foreach ($n in $nodos) {
    do {
        $saludo = Get-SaludoSsh $n.Ssh
        $ok = $saludo -like 'SSH-2.0-*'
        if (-not $ok) { Start-Sleep 3 }
    } until ($ok -or (Get-Date) -gt $limite)
    "{0}: {1}" -f $n.Nombre, $(if ($ok) { "sshd responde ($saludo)" } else { 'SIN RESPUESTA' })
}
"`nConexión: ssh -i $CarpetaDiscos\ssh\id_ed25519 -p 2220 alumno@127.0.0.1   (2221 nodo1, 2222 nodo2)"
exit 0
