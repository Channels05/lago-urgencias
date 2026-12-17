<#
.SYNOPSIS
  Apaga ordenadamente las tres VM del clúster.

.DESCRIPTION
  Envía "system_powerdown" al monitor de QEMU de cada nodo (puertos 4560-4562),
  que equivale a presionar el botón de encendido: acpid de Alpine recibe el
  evento y apaga el sistema de forma limpia. Si una VM no se apaga en 60 s,
  se cierra solo ese proceso QEMU (identificado por -name nodoN).
#>
$monitores = [ordered]@{ nodo0 = 4560; nodo1 = 4561; nodo2 = 4562 }

foreach ($nodo in $monitores.Keys) {
    $cliente = New-Object System.Net.Sockets.TcpClient
    try {
        $cliente.Connect('127.0.0.1', $monitores[$nodo])
        $escritor = New-Object System.IO.StreamWriter($cliente.GetStream())
        $escritor.WriteLine('system_powerdown')
        $escritor.Flush()
        Start-Sleep -Milliseconds 300
        "${nodo}: apagado ACPI enviado"
    } catch {
        "${nodo}: monitor no disponible (¿ya estaba apagado?)"
    } finally { $cliente.Close() }
}

function Get-VmsCluster {
    Get-CimInstance Win32_Process -Filter "Name='qemu-system-x86_64.exe'" |
        Where-Object { $_.CommandLine -match '-name nodo[012](\s|$)' }
}

$limite = (Get-Date).AddSeconds(60)
while (($vivos = Get-VmsCluster) -and (Get-Date) -lt $limite) { Start-Sleep 2 }

foreach ($v in $vivos) {
    "Cerrando a la fuerza PID $($v.ProcessId) (no se apagó en 60 s)"
    Stop-Process -Id $v.ProcessId -Force
}
"Cluster detenido."
exit 0
