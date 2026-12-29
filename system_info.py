import datetime
import json
import os
import platform
import socket
import subprocess
from functools import lru_cache
import psutil


def _bytes_to_gb(value: int) -> str:
    return f"{value / (1024 ** 3):.2f} GB"


def _bytes_to_mb(value: int) -> str:
    return f"{value / (1024 ** 2):.2f} MB"


def _run_cim_query(class_name: str, properties: list[str]) -> list[dict]:
    """Ejecuta una consulta CIM en Windows vía PowerShell y devuelve una lista de dicts."""
    if platform.system() != "Windows":
        return []
    props = ", ".join(properties)
    cmd = (
        f"Get-CimInstance -ClassName {class_name} | "
        f"Select-Object {props} | ConvertTo-Json -Compress"
    )
    try:
        res = subprocess.run(
            ["powershell", "-NoProfile", "-Command", cmd],
            capture_output=True,
            text=True,
            timeout=6,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if res.returncode != 0 or not res.stdout.strip():
            return []
        data = json.loads(res.stdout)
        return data if isinstance(data, list) else [data]
    except Exception:
        return []


def get_summary_info() -> list[tuple[str, str]]:
    """Resumen general del sistema."""
    uname = platform.uname()
    mem = psutil.virtual_memory()
    boot_time = datetime.datetime.fromtimestamp(psutil.boot_time())
    uptime = datetime.datetime.now() - boot_time
    uptime_str = str(uptime).split(".")[0]

    return [
        ("Nombre del equipo", socket.gethostname()),
        ("Sistema Operativo", f"{uname.system} {uname.release}"),
        ("Versión del SO", uname.version),
        ("Arquitectura", uname.machine),
        ("Procesador", uname.processor or platform.processor() or "Desconocido"),
        ("Núcleos físicos / lógicos", f"{psutil.cpu_count(logical=False)} / {psutil.cpu_count(logical=True)}"),
        ("Memoria RAM Total", _bytes_to_gb(mem.total)),
        ("Memoria RAM Usada", f"{_bytes_to_gb(mem.used)} ({mem.percent}%)"),
        ("Tiempo de actividad", uptime_str),
        ("Usuario actual", os.getlogin() if hasattr(os, "getlogin") else "N/A"),
    ]


def get_cpu_info() -> list[tuple[str, str]]:
    """Información detallada del procesador."""
    uname = platform.uname()
    freq = psutil.cpu_freq()
    cpu_percent = psutil.cpu_percent(interval=0.1)
    per_core = psutil.cpu_percent(interval=0.1, percpu=True)

    rows = [
        ("Modelo", uname.processor or platform.processor() or "Desconocido"),
        ("Arquitectura", uname.machine),
        ("Núcleos físicos", str(psutil.cpu_count(logical=False) or "N/A")),
        ("Hilos (lógicos)", str(psutil.cpu_count(logical=True) or "N/A")),
        ("Uso total de CPU", f"{cpu_percent:.1f} %"),
    ]

    if freq:
        rows.extend([
            ("Frecuencia actual", f"{freq.current:.0f} MHz"),
            ("Frecuencia mínima", f"{freq.min:.0f} MHz"),
            ("Frecuencia máxima", f"{freq.max:.0f} MHz"),
        ])

    for idx, pct in enumerate(per_core):
        rows.append((f"Núcleo / Hilo #{idx}", f"{pct:.1f} %"))

    return rows


def get_memory_info() -> list[tuple[str, str]]:
    """Información de memoria RAM y Swap."""
    mem = psutil.virtual_memory()
    swap = psutil.swap_memory()

    return [
        ("RAM Total", _bytes_to_gb(mem.total)),
        ("RAM Disponible", _bytes_to_gb(mem.available)),
        ("RAM Usada", _bytes_to_gb(mem.used)),
        ("Uso de RAM", f"{mem.percent:.1f} %"),
        ("Memoria Virtual (Swap) Total", _bytes_to_gb(swap.total)),
        ("Memoria Virtual (Swap) Usada", _bytes_to_gb(swap.used)),
        ("Memoria Virtual (Swap) Libre", _bytes_to_gb(swap.free)),
        ("Uso de Swap", f"{swap.percent:.1f} %"),
    ]


@lru_cache(maxsize=1)
def get_gpu_motherboard_bios_info() -> list[tuple[str, str]]:
    """Información de GPU, Placa Base y BIOS vía CIM/WMI (cacheada)."""
    rows: list[tuple[str, str]] = []

    gpus = _run_cim_query("Win32_VideoController", ["Name", "AdapterRAM", "DriverVersion", "VideoProcessor"])
    if gpus:
        for idx, gpu in enumerate(gpus, start=1):
            prefix = f"GPU #{idx}" if len(gpus) > 1 else "GPU"
            rows.append((f"{prefix} Nombre", str(gpu.get("Name") or "N/A")))
            ram = gpu.get("AdapterRAM")
            if isinstance(ram, (int, float)) and ram > 0:
                rows.append((f"{prefix} VRAM", _bytes_to_gb(int(ram))))
            rows.append((f"{prefix} Procesador de video", str(gpu.get("VideoProcessor") or "N/A")))
            rows.append((f"{prefix} Versión de controlador", str(gpu.get("DriverVersion") or "N/A")))
    else:
        rows.append(("GPU", "No disponible"))

    boards = _run_cim_query("Win32_BaseBoard", ["Manufacturer", "Product", "SerialNumber"])
    if boards:
        b = boards[0]
        rows.append(("Placa Base Fabricante", str(b.get("Manufacturer") or "N/A")))
        rows.append(("Placa Base Modelo", str(b.get("Product") or "N/A")))
        rows.append(("Placa Base Serie", str(b.get("SerialNumber") or "N/A")))

    bios_list = _run_cim_query("Win32_BIOS", ["Manufacturer", "SMBIOSBIOSVersion", "ReleaseDate"])
    if bios_list:
        bios = bios_list[0]
        rows.append(("BIOS Fabricante", str(bios.get("Manufacturer") or "N/A")))
        rows.append(("BIOS Versión", str(bios.get("SMBIOSBIOSVersion") or "N/A")))
        rows.append(("BIOS Fecha", str(bios.get("ReleaseDate") or "N/A")))

    return rows


def get_storage_info() -> list[tuple[str, str]]:
    """Información de discos y particiones."""
    rows = []
    partitions = psutil.disk_partitions(all=False)
    for part in partitions:
        rows.append((f"Unidad {part.device}", f"Sistema: {part.fstype or 'N/A'} | Punto: {part.mountpoint}"))
        try:
            usage = psutil.disk_usage(part.mountpoint)
            rows.append((f"  Capacidad ({part.device})", _bytes_to_gb(usage.total)))
            rows.append((f"  Usado ({part.device})", f"{_bytes_to_gb(usage.used)} ({usage.percent}%)"))
            rows.append((f"  Libre ({part.device})", _bytes_to_gb(usage.free)))
        except PermissionError:
            rows.append((f"  Estado ({part.device})", "Acceso denegado / No listo"))

    io = psutil.disk_io_counters()
    if io:
        rows.append(("Lecturas totales", _bytes_to_mb(io.read_bytes)))
        rows.append(("Escrituras totales", _bytes_to_mb(io.write_bytes)))

    return rows


def get_network_info() -> list[tuple[str, str]]:
    """Información de interfaces de red."""
    rows = []
    addrs = psutil.net_if_addrs()
    stats = psutil.net_if_stats()
    io = psutil.net_io_counters()

    for iface, addr_list in addrs.items():
        is_up = stats[iface].isup if iface in stats else False
        speed = stats[iface].speed if iface in stats else 0
        rows.append((f"Interfaz: {iface}", f"{'Activa' if is_up else 'Inactiva'} ({speed} Mbps)"))
        for addr in addr_list:
            if addr.family == socket.AF_INET:
                rows.append(("  IPv4", addr.address))
                if addr.netmask:
                    rows.append(("  Máscara", addr.netmask))
            elif addr.family == socket.AF_INET6:
                rows.append(("  IPv6", addr.address))

    if io:
        rows.append(("Bytes enviados", _bytes_to_mb(io.bytes_sent)))
        rows.append(("Bytes recibidos", _bytes_to_mb(io.bytes_recv)))

    return rows


def get_os_info() -> list[tuple[str, str]]:
    """Detalles del Sistema Operativo."""
    uname = platform.uname()
    boot_time = datetime.datetime.fromtimestamp(psutil.boot_time())
    return [
        ("Sistema", uname.system),
        ("Nombre de nodo", uname.node),
        ("Release", uname.release),
        ("Versión", uname.version),
        ("Máquina", uname.machine),
        ("Python", platform.python_version()),
        ("Último arranque", boot_time.strftime("%Y-%m-%d %H:%M:%S")),
    ]


def get_processes_info() -> list[tuple[str, str]]:
    """Top 30 procesos ordenados por uso de memoria RAM."""
    procs = []
    for p in psutil.process_iter(["pid", "name", "cpu_percent", "memory_info"]):
        try:
            info = p.info
            mem_mb = (info["memory_info"].rss / (1024 ** 2)) if info.get("memory_info") else 0.0
            procs.append((
                f"{info.get('name') or 'N/A'} (PID {info.get('pid')})",
                f"RAM: {mem_mb:.1f} MB | CPU: {info.get('cpu_percent') or 0.0:.1f} %",
                mem_mb,
            ))
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue

    procs.sort(key=lambda x: x[2], reverse=True)
    return [(name, val) for name, val, _ in procs[:30]]


def get_live_performance() -> list[tuple[str, str]]:
    """Métricas en tiempo real."""
    cpu = psutil.cpu_percent(interval=0.1)
    mem = psutil.virtual_memory()
    net = psutil.net_io_counters()
    disk = psutil.disk_io_counters()

    rows = [
        ("Uso de CPU", f"{cpu:.1f} %"),
        ("Uso de RAM", f"{mem.percent:.1f} % ({_bytes_to_gb(mem.used)} / {_bytes_to_gb(mem.total)})"),
        ("Procesos activos", str(len(psutil.pids()))),
    ]
    if net:
        rows.append(("Red Enviado", _bytes_to_mb(net.bytes_sent)))
        rows.append(("Red Recibido", _bytes_to_mb(net.bytes_recv)))
    if disk:
        rows.append(("Disco Leído", _bytes_to_mb(disk.read_bytes)))
        rows.append(("Disco Escrito", _bytes_to_mb(disk.write_bytes)))
    return rows


CATEGORIES = {
    "Resumen del Sistema": get_summary_info,
    "CPU (Procesador)": get_cpu_info,
    "Memoria (RAM)": get_memory_info,
    "GPU, Placa Base y BIOS": get_gpu_motherboard_bios_info,
    "Almacenamiento": get_storage_info,
    "Red": get_network_info,
    "Sistema Operativo": get_os_info,
    "Procesos Activos": get_processes_info,
    "Rendimiento en Vivo": get_live_performance,
}
