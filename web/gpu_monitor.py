"""Read-only nvidia-smi telemetry collector for real-time GPU visualization."""
import os
from pathlib import Path
import re
import subprocess
import time
import xml.etree.ElementTree as ET

NUM_RE = re.compile(r'[-+]?\d+(?:\.\d+)?')


def _text(node, path, default=''):
    if node is None:
        return default
    val = node.findtext(path)
    if val is None:
        return default
    val = val.strip()
    return default if val in ('', 'N/A', 'Not Supported', '[N/A]') else val


def _num(node, path):
    raw = _text(node, path)
    if not raw:
        return None
    m = NUM_RE.search(raw)
    if not m:
        return None
    s = m.group(0)
    return float(s) if '.' in s else int(s)


def parse_nvidia_smi_xml(xml_text, raw_text=''):
    root = ET.fromstring(xml_text)
    driver = _text(root, 'driver_version', '—')
    cuda = _text(root, 'cuda_version', '—')
    timestamp = _text(root, 'timestamp', '')
    gpus = []
    all_processes = []

    for idx, g in enumerate(root.findall('gpu')):
        minor = _num(g, 'minor_number')
        gpu_index = minor if isinstance(minor, int) else idx
        mem_used = _num(g, 'fb_memory_usage/used') or 0
        mem_total = _num(g, 'fb_memory_usage/total') or 0
        mem_free = _num(g, 'fb_memory_usage/free')
        mem_reserved = _num(g, 'fb_memory_usage/reserved')
        mem_pct = round((mem_used / mem_total) * 100.0, 2) if mem_total > 0 else 0.0

        pwr_draw = (
            _num(g, 'gpu_power_readings/instant_power_draw')
            if _num(g, 'gpu_power_readings/instant_power_draw') is not None
            else _num(g, 'gpu_power_readings/average_power_draw')
        )
        if pwr_draw is None:
            pwr_draw = _num(g, 'power_readings/power_draw')
        pwr_limit = _num(g, 'gpu_power_readings/current_power_limit')
        if pwr_limit is None:
            pwr_limit = _num(g, 'power_readings/power_limit')

        ecc_uncorr = 0
        has_ecc_counts = False
        for sub in (
            'ecc_errors/volatile/dram_uncorrectable',
            'ecc_errors/volatile/sram_uncorrectable_parity',
            'ecc_errors/volatile/sram_uncorrectable_secded',
            'ecc_errors/volatile/double_bit/total',
        ):
            v = _num(g, sub)
            if v is not None:
                ecc_uncorr += int(v)
                has_ecc_counts = True

        procs = []
        for p in g.findall('processes/process_info'):
            proc_item = {
                'gpu_index': gpu_index,
                'pid': _num(p, 'pid'),
                'type': _text(p, 'type', 'C'),
                'process_name': _text(p, 'process_name', '—'),
                'used_memory_mib': _num(p, 'used_memory'),
            }
            procs.append(proc_item)
            all_processes.append(proc_item)

        gpus.append({
            'index': gpu_index,
            'name': _text(g, 'product_name', 'NVIDIA GPU'),
            'architecture': _text(g, 'product_architecture', ''),
            'uuid': _text(g, 'uuid', ''),
            'bus_id': _text(g, 'pci/pci_bus_id') or g.attrib.get('id', ''),
            'memory_used_mib': mem_used,
            'memory_total_mib': mem_total,
            'memory_free_mib': mem_free,
            'memory_reserved_mib': mem_reserved,
            'memory_percent': mem_pct,
            'gpu_util': _num(g, 'utilization/gpu_util'),
            'memory_util': _num(g, 'utilization/memory_util'),
            'temp_c': _num(g, 'temperature/gpu_temp'),
            'memory_temp_c': _num(g, 'temperature/memory_temp'),
            'power_draw_w': round(float(pwr_draw), 2) if pwr_draw is not None else None,
            'power_limit_w': round(float(pwr_limit), 2) if pwr_limit is not None else None,
            'memory_power_w': _num(g, 'gpu_memory_power_readings/average_power_draw'),
            'pstate': _text(g, 'performance_state', '—'),
            'fan_speed': _text(g, 'fan_speed', 'N/A'),
            'compute_mode': _text(g, 'compute_mode', '—'),
            'persistence_mode': _text(g, 'persistence_mode', '—'),
            'mig_mode': _text(g, 'mig_mode/current_mig', 'Disabled'),
            'ecc_mode': _text(g, 'ecc_mode/current_ecc', 'N/A'),
            'ecc_uncorr': ecc_uncorr if has_ecc_counts else None,
            'clock_graphics_mhz': _num(g, 'clocks/graphics_clock'),
            'clock_sm_mhz': _num(g, 'clocks/sm_clock'),
            'clock_mem_mhz': _num(g, 'clocks/mem_clock'),
            'clock_max_graphics_mhz': _num(g, 'max_clocks/graphics_clock'),
            'clock_max_mem_mhz': _num(g, 'max_clocks/mem_clock'),
            'pcie_gen': _text(g, 'pci/pci_gpu_link_info/pcie_gen/current_link_gen', ''),
            'pcie_max_gen': _text(g, 'pci/pci_gpu_link_info/pcie_gen/max_link_gen', ''),
            'pcie_width': _text(g, 'pci/pci_gpu_link_info/link_widths/current_link_width', ''),
            'pcie_tx': _text(g, 'pci/tx_util', ''),
            'pcie_rx': _text(g, 'pci/rx_util', ''),
            'process_count': len(procs),
        })

    gpus.sort(key=lambda item: item['index'])
    return {
        'available': True,
        'sampled_at': time.time(),
        'timestamp': timestamp,
        'driver_version': driver,
        'cuda_version': cuda,
        'count': len(gpus),
        'gpus': gpus,
        'processes': all_processes,
        'raw': raw_text,
    }


def snapshot():
    fixture = os.environ.get('MLOPS_NVIDIA_SMI_XML')
    if fixture:
        xml_path = Path(fixture)
        if not xml_path.is_file():
            return {'available': False, 'sampled_at': time.time(), 'count': 0, 'gpus': [], 'processes': [], 'error': 'nvidia-smi fixture missing'}
        return parse_nvidia_smi_xml(xml_path.read_text(encoding='utf-8'), '')

    try:
        xml_res = subprocess.run(['nvidia-smi', '-q', '-x'], capture_output=True, text=True, timeout=5)
        if xml_res.returncode != 0:
            err = (xml_res.stderr or xml_res.stdout or 'nvidia-smi 执行失败').strip()
            return {'available': False, 'sampled_at': time.time(), 'count': 0, 'gpus': [], 'processes': [], 'error': err}
        raw_res = subprocess.run(['nvidia-smi'], capture_output=True, text=True, timeout=4)
        raw_text = raw_res.stdout if raw_res.returncode == 0 else ''
        return parse_nvidia_smi_xml(xml_res.stdout, raw_text)
    except FileNotFoundError:
        return {'available': False, 'sampled_at': time.time(), 'count': 0, 'gpus': [], 'processes': [], 'error': '未检测到 nvidia-smi'}
    except Exception as error:
        return {'available': False, 'sampled_at': time.time(), 'count': 0, 'gpus': [], 'processes': [], 'error': str(error)}
