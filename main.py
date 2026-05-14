import subprocess
import platform
import ipaddress
import socket
import threading
import json
import time
from queue import Queue
from pathlib import Path
from datetime import datetime

# =========================================================
# ADVANCED NETWORK DEVICE SCANNER
# =========================================================
#
# FEATURES:
# - Better local IP detection
# - Fast multithreaded scanning
# - Hostname detection
# - MAC address detection (ARP)
# - Detect NEW devices
# - Detect REMOVED devices
# - JSON database storage
# - Timestamp tracking
# - Better output formatting
# - Cross platform support
#
# =========================================================

# -----------------------------
# CONFIG
# -----------------------------

THREAD_COUNT = 150
PING_TIMEOUT_MS = 300
DATABASE_FILE = "network_devices.json"

# -----------------------------
# GLOBALS
# -----------------------------

devices_found = []
lock = threading.Lock()

system = platform.system().lower()

# -----------------------------
# GET REAL LOCAL IP
# -----------------------------


def get_local_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    try:
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
    except:
        ip = "127.0.0.1"
    finally:
        s.close()

    return ip


# -----------------------------
# GET NETWORK RANGE
# -----------------------------


def get_network():
    local_ip = get_local_ip()

    # Assumes /24 subnet
    network = ipaddress.ip_network(local_ip + "/24", strict=False)

    return local_ip, network


# -----------------------------
# PING DEVICE
# -----------------------------


def ping(ip):
    ip = str(ip)

    if system == "windows":
        command = ["ping", "-n", "1", "-w", str(PING_TIMEOUT_MS), ip]
    else:
        command = ["ping", "-c", "1", "-W", "1", ip]

    try:
        result = subprocess.run(
            command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )

        if result.returncode == 0:
            add_device(ip)

    except:
        pass


# -----------------------------
# GET HOSTNAME
# -----------------------------


def get_hostname(ip):
    try:
        hostname = socket.gethostbyaddr(ip)[0]
        return hostname
    except:
        return "Unknown"


# -----------------------------
# GET MAC ADDRESS FROM ARP
# -----------------------------


def get_mac(ip):

    try:

        if system == "windows":
            output = subprocess.check_output(["arp", "-a", ip], text=True)
        else:
            output = subprocess.check_output(["arp", "-n", ip], text=True)

        lines = output.splitlines()

        for line in lines:

            if ip in line:

                parts = line.split()

                for part in parts:

                    if "-" in part or ":" in part:

                        if len(part) >= 11:
                            return part.upper()

    except:
        pass

    return "Unknown"


# -----------------------------
# ADD DEVICE
# -----------------------------


def add_device(ip):

    hostname = get_hostname(ip)
    mac = get_mac(ip)

    device = {
        "ip": ip,
        "hostname": hostname,
        "mac": mac,
        "last_seen": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }

    with lock:
        devices_found.append(device)

    print(f"""
[ONLINE]
IP:        {ip}
Hostname:  {hostname}
MAC:       {mac}
""")


# -----------------------------
# THREAD WORKER
# -----------------------------


def worker(queue):

    while not queue.empty():

        ip = queue.get()

        ping(ip)

        queue.task_done()


# -----------------------------
# LOAD DATABASE
# -----------------------------


def load_database():

    path = Path(DATABASE_FILE)

    if not path.exists():
        return []

    try:
        with open(DATABASE_FILE, "r") as f:
            return json.load(f)

    except:
        return []


# -----------------------------
# SAVE DATABASE
# -----------------------------


def save_database(data):

    with open(DATABASE_FILE, "w") as f:
        json.dump(data, f, indent=4)


# -----------------------------
# MAIN
# -----------------------------


def main():

    print("=" * 60)
    print("ADVANCED NETWORK SCANNER")
    print("=" * 60)

    local_ip, network = get_network()

    print(f"\nYour IP:       {local_ip}")
    print(f"Network:       {network}")
    print(f"Scanning...")

    # Load previous scan
    previous_devices = load_database()

    previous_ips = {device["ip"] for device in previous_devices}

    # Build queue
    queue = Queue()

    for ip in network.hosts():
        queue.put(ip)

    # Start threads
    threads = []

    start_time = time.time()

    for _ in range(THREAD_COUNT):

        t = threading.Thread(target=worker, args=(queue,))

        t.daemon = True
        t.start()

        threads.append(t)

    queue.join()

    scan_time = round(time.time() - start_time, 2)

    # Compare scans
    current_ips = {device["ip"] for device in devices_found}

    new_ips = current_ips - previous_ips
    removed_ips = previous_ips - current_ips

    # =====================================================
    # RESULTS
    # =====================================================

    print("\n" + "=" * 60)
    print("SCAN COMPLETE")
    print("=" * 60)

    print(f"\nDevices Online: {len(devices_found)}")
    print(f"Scan Time:      {scan_time} sec")

    # -----------------------------
    # NEW DEVICES
    # -----------------------------

    print("\n" + "-" * 60)
    print("NEW DEVICES")
    print("-" * 60)

    if new_ips:

        for device in devices_found:

            if device["ip"] in new_ips:

                print(f"""
+ NEW DEVICE
IP:        {device['ip']}
Hostname:  {device['hostname']}
MAC:       {device['mac']}
""")

    else:
        print("No new devices found.")

    # -----------------------------
    # REMOVED DEVICES
    # -----------------------------

    print("\n" + "-" * 60)
    print("REMOVED DEVICES")
    print("-" * 60)

    if removed_ips:

        for device in previous_devices:

            if device["ip"] in removed_ips:

                print(f"""
- REMOVED DEVICE
IP:        {device['ip']}
Hostname:  {device['hostname']}
MAC:       {device['mac']}
""")

    else:
        print("No removed devices.")

    # -----------------------------
    # SAVE RESULTS
    # -----------------------------

    save_database(devices_found)

    print("\nDatabase updated:")
    print(DATABASE_FILE)

    print("\nFinished.")


# =========================================================
# START
# =========================================================

if __name__ == "__main__":
    main()
