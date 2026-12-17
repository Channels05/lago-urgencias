"""Instala Alpine Linux de forma persistente en el disco de un nodo, sin intervención.

Uso (desde esta carpeta):
    py -3.14 instalar_nodo.py nodo0
    py -3.14 instalar_nodo.py nodo1 --ram 256 --accel whpx

Qué hace:
 1. Arranca QEMU con la ISO y el disco nodoN.qcow2, sin ventana y con la consola
    serie expuesta en un puerto TCP local.
 2. Entra como root al sistema en vivo de la ISO y ejecuta `setup-alpine` con un
    archivo de respuestas (hostname, red DHCP, repositorios, SSH, usuario alumno,
    instalación "sys" en /dev/sda).
 3. Sobre el sistema ya instalado (montado en /mnt): instala python3, copia la
    clave pública SSH de alumno, desactiva el acceso SSH con contraseña y el de
    root, y asigna a root una contraseña aleatoria que se guarda solo en local.
 4. Apaga la VM. El registro completo de la consola queda en registros/.

Es lo mismo que la guía pide hacer a mano con `setup-alpine` (Fase 1), pero
reproducible. El disco debe existir (qemu-img create -f qcow2 nodoN.qcow2 2G).
"""
from __future__ import annotations

import argparse
import re
import secrets
import subprocess
import sys
import time
from pathlib import Path

from consola_serie import ConsolaSerie

AQUI = Path(__file__).resolve().parent
QEMU = Path(r"C:\Program Files\qemu\qemu-system-x86_64.exe")
ISO = AQUI / "alpine-virt-3.24.4-x86_64.iso"
CLAVE_PUB = AQUI / "ssh" / "id_ed25519.pub"
CREDENCIALES = AQUI / "credenciales_locales.txt"  # ignorado por git
PUERTO_SERIE_BASE = 4550
PROMPT = r"# $"

RESPUESTAS = """\
KEYMAPOPTS="latam latam"
HOSTNAMEOPTS={nodo}
DEVDOPTS=mdev
INTERFACESOPTS="auto lo
iface lo inet loopback

auto eth0
iface eth0 inet dhcp
    hostname {nodo}
"
TIMEZONEOPTS="-z America/Santiago"
PROXYOPTS=none
APKREPOSOPTS="-1"
USEROPTS="-a -u -k none alumno"
SSHDOPTS=openssh
NTPOPTS=busybox
DISKOPTS="-m sys /dev/sda"
LBUOPTS=none
APKCACHEOPTS=none
"""

CONFIG_SSHD = "PasswordAuthentication no\\nKbdInteractiveAuthentication no\\nPermitRootLogin no\\n"


def lanzar_qemu(nodo: str, ram: int, accel: str, puerto_serie: int) -> subprocess.Popen:
    disco = AQUI / f"{nodo}.qcow2"
    if not disco.exists():
        sys.exit(f"No existe {disco.name}; créalo con qemu-img create -f qcow2 {disco.name} 2G")
    args = [
        str(QEMU), "-name", f"{nodo}-instalacion", "-accel", accel,
        "-m", str(ram), "-smp", "1",
        "-drive", f"file={disco},format=qcow2",
        "-cdrom", str(ISO), "-boot", "d",
        "-netdev", "user,id=net0", "-device", "e1000,netdev=net0",
        "-display", "none",
        "-serial", f"tcp:127.0.0.1:{puerto_serie},server=on,wait=off",
    ]
    return subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)


def setup_alpine(c: ConsolaSerie) -> None:
    """Ejecuta setup-alpine y responde las preguntas que todavía aparezcan."""
    c.linea("ERASE_DISKS=/dev/sda setup-alpine -e -f /tmp/respuestas; echo __SETUP__$?")
    patrones = {
        r"__SETUP__(\d+)": "fin",
        r"Erase the above disk\(s\) and continue\? \(y/n\) \[n\] $": "y",
    }
    limite = time.monotonic() + 900
    while time.monotonic() < limite:
        for patron, respuesta in patrones.items():
            m = re.search(patron, c.buffer)
            if not m:
                continue
            c.buffer = c.buffer[m.end():]
            if respuesta == "fin":
                if m.group(1) != "0":
                    raise RuntimeError(f"setup-alpine terminó con código {m.group(1)}")
                return
            c.linea(respuesta)
            break
        else:
            c._leer()
    raise TimeoutError("setup-alpine no terminó en 15 minutos")


def configurar_instalado(c: ConsolaSerie, clave_pub: str, pass_root: str) -> str:
    """Configura el sistema instalado en /dev/sda3 antes del primer arranque."""
    c.ejecutar("mountpoint -q /mnt || mount /dev/sda3 /mnt")
    c.ejecutar("mountpoint -q /mnt/boot || mount /dev/sda1 /mnt/boot")
    c.ejecutar("apk --root /mnt add python3", timeout=600)
    c.ejecutar("mkdir -p /mnt/home/alumno/.ssh")
    c.ejecutar(f"echo '{clave_pub}' > /mnt/home/alumno/.ssh/authorized_keys")
    c.ejecutar("chroot /mnt chown -R alumno:alumno /home/alumno/.ssh")
    c.ejecutar("chmod 700 /mnt/home/alumno/.ssh && chmod 600 /mnt/home/alumno/.ssh/authorized_keys")
    # Solo laboratorio: alumno administra la VM con doas sin contraseña (la cuenta no tiene).
    c.ejecutar("echo 'permit nopass alumno' > /mnt/etc/doas.d/30-alumno.conf")
    c.ejecutar("mkdir -p /mnt/etc/ssh/sshd_config.d")
    c.ejecutar(f"printf '{CONFIG_SSHD}' > /mnt/etc/ssh/sshd_config.d/10-guia2.conf")
    c.ejecutar("grep -q '^Include /etc/ssh/sshd_config.d' /mnt/etc/ssh/sshd_config")
    # Sin eco, para que la contraseña no quede en el registro de la consola.
    c.ejecutar("stty -echo")
    c.ejecutar(f"echo 'root:{pass_root}' | chroot /mnt chpasswd")
    c.ejecutar("stty echo")
    resumen = c.ejecutar(
        "chroot /mnt python3 --version; cat /mnt/etc/hostname; "
        "grep -h -E 'console|APPEND' /mnt/boot/extlinux.conf | head -3; "
        "grep ttyS0 /mnt/etc/inittab; chroot /mnt rc-update show default"
    )
    c.ejecutar("sync; umount /mnt/boot; umount /mnt")
    return resumen


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("nodo", choices=["nodo0", "nodo1", "nodo2"])
    ap.add_argument("--ram", type=int, default=256, help="MB de RAM durante la instalación")
    ap.add_argument("--accel", default="whpx", help="whpx o tcg")
    a = ap.parse_args()

    clave_pub = CLAVE_PUB.read_text(encoding="utf-8").strip()
    pass_root = secrets.token_urlsafe(18)
    puerto = PUERTO_SERIE_BASE + int(a.nodo[-1])
    registro = AQUI / "registros" / f"instalacion_{a.nodo}.log"
    registro.unlink(missing_ok=True)

    t0 = time.perf_counter()
    qemu = lanzar_qemu(a.nodo, a.ram, a.accel, puerto)
    c = ConsolaSerie(puerto, registro)
    try:
        c.esperar(r"login: $", 180)
        c.linea("root")
        c.esperar(PROMPT, 30)
        print(f"[{a.nodo}] sistema en vivo listo ({time.perf_counter() - t0:.0f} s)")

        texto = RESPUESTAS.format(nodo=a.nodo)
        c.ejecutar("cat > /tmp/respuestas <<'FIN_RESPUESTAS'\n" + texto + "FIN_RESPUESTAS")
        setup_alpine(c)
        print(f"[{a.nodo}] setup-alpine terminado ({time.perf_counter() - t0:.0f} s)")

        resumen = configurar_instalado(c, clave_pub, pass_root)
        print(f"[{a.nodo}] configuración final:\n{resumen}")

        lineas = [l for l in CREDENCIALES.read_text(encoding="utf-8").splitlines()
                  if not l.startswith(f"{a.nodo} ")] if CREDENCIALES.exists() else []
        lineas.append(f"{a.nodo} root {pass_root}")
        CREDENCIALES.write_text("\n".join(sorted(lineas)) + "\n", encoding="utf-8")

        c.linea("poweroff")
        try:
            qemu.wait(timeout=90)
        except subprocess.TimeoutExpired:
            qemu.kill()
    finally:
        c.cerrar()
        if qemu.poll() is None:  # si algo falló, no dejar la VM corriendo
            qemu.kill()
    print(f"[{a.nodo}] instalación completa en {time.perf_counter() - t0:.0f} s. Registro: {registro.relative_to(AQUI)}")


if __name__ == "__main__":
    main()
