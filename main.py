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

from colorama import init, Fore
from tabulate import tabulate

# =========================================================
# ADVANCED NETWORK DEVICE SCANNER
# =========================================================
#
# FEATURES:
# - Fast multithreaded scanning
# - Better local IP detection
# - Hostname detection
# - MAC address detection
# - Detects NEW devices
# - Detects REMOVED devices
# - Saves scan history
# - Professional coloured output
# - Cross platform support
#
# =========================================================

# =========================================================
# CONFIG
# =========================================================

THREAD_COUNT = 150
PING_TIMEOUT_MS = 300
DATABASE_FILE = "network_devices.json"

# =========================================================
# SETUP
# =========================================================

init(autoreset=True)

devices_found = []
lock = threading.Lock()

system = platform.system().lower()

# =========================================================
# GET LOCAL IP
# =========================================================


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


# =========================================================
# GET NETWORK
# =========================================================


def get_network():

    local_ip = get_local_ip()

    # /24 subnet
    network = ipaddress.ip_network(local_ip + "/24", strict=False)

    return local_ip, network


# =========================================================
# GET HOSTNAME
# =========================================================


def get_hostname(ip):

    try:
        return socket.gethostbyaddr(ip)[0]

    except:
        return "Unknown"


# =========================================================
# GET MAC ADDRESS
# =========================================================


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


# =========================================================
# ADD DEVICE
# =========================================================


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

    print(Fore.GREEN + f"[ONLINE] {ip:<16} " f"{hostname:<25} " f"{mac}")


# =========================================================
# PING
# =========================================================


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


# =========================================================
# THREAD WORKER
# =========================================================


def worker(queue):

    while not queue.empty():

        ip = queue.get()

        ping(ip)

        queue.task_done()


# =========================================================
# LOAD DATABASE
# =========================================================


def load_database():

    path = Path(DATABASE_FILE)

    if not path.exists():
        return []

    try:

        with open(DATABASE_FILE, "r") as f:
            return json.load(f)

    except:
        return []


# =========================================================
# SAVE DATABASE
# =========================================================


def save_database(data):

    with open(DATABASE_FILE, "w") as f:

        json.dump(data, f, indent=4)


# =========================================================
# MAIN
# =========================================================


def main():

    print(Fore.CYAN + "=" * 70)
    print(Fore.CYAN + "              ADVANCED NETWORK SCANNER")
    print(Fore.CYAN + "=" * 70)

    # -----------------------------------------------------
    # NETWORK
    # -----------------------------------------------------

    local_ip, network = get_network()

    print(Fore.YELLOW + f"\nLocal IP : {local_ip}")

    print(Fore.YELLOW + f"Network  : {network}")

    print(Fore.YELLOW + f"Threads  : {THREAD_COUNT}")

    print(Fore.YELLOW + "\nScanning network...\n")

    # -----------------------------------------------------
    # LOAD OLD DATABASE
    # -----------------------------------------------------

    previous_devices = load_database()

    previous_ips = {device["ip"] for device in previous_devices}

    # -----------------------------------------------------
    # BUILD QUEUE
    # -----------------------------------------------------

    queue = Queue()

    for ip in network.hosts():
        queue.put(ip)

    # -----------------------------------------------------
    # START THREADS
    # -----------------------------------------------------

    threads = []

    start_time = time.time()

    for _ in range(THREAD_COUNT):

        t = threading.Thread(target=worker, args=(queue,))

        t.daemon = True
        t.start()

        threads.append(t)

    queue.join()

    scan_time = round(time.time() - start_time, 2)

    # -----------------------------------------------------
    # COMPARE SCANS
    # -----------------------------------------------------

    current_ips = {device["ip"] for device in devices_found}

    new_ips = current_ips - previous_ips

    removed_ips = previous_ips - current_ips

    # =====================================================
    # RESULTS
    # =====================================================

    print("\n")
    print(Fore.CYAN + "=" * 70)
    print(Fore.CYAN + "                 NETWORK SCAN COMPLETE")
    print(Fore.CYAN + "=" * 70)

    print(Fore.GREEN + f"\n✓ Devices Online : {len(devices_found)}")

    print(Fore.GREEN + f"✓ Scan Time      : {scan_time} seconds")

    print(Fore.GREEN + f"✓ Network        : {network}")

    print(Fore.GREEN + f"✓ Local IP       : {local_ip}")

    # =====================================================
    # DEVICE TABLE
    # =====================================================

    print("\n")
    print(Fore.YELLOW + "-" * 70)
    print(Fore.YELLOW + "                    ONLINE DEVICES")
    print(Fore.YELLOW + "-" * 70)

    table_data = []

    for device in sorted(devices_found, key=lambda x: x["ip"]):

        status = "ONLINE"

        if device["ip"] in new_ips:
            status = "NEW"

        table_data.append(
            [
                status,
                device["ip"],
                device["hostname"],
                device["mac"],
                device["last_seen"],
            ]
        )

    print(
        tabulate(
            table_data,
            headers=["STATUS", "IP ADDRESS", "HOSTNAME", "MAC ADDRESS", "LAST SEEN"],
            tablefmt="fancy_grid",
        )
    )

    # =====================================================
    # NEW DEVICES
    # =====================================================

    print("\n")
    print(Fore.GREEN + "=" * 70)
    print(Fore.GREEN + "                     NEW DEVICES")
    print(Fore.GREEN + "=" * 70)

    if new_ips:

        for device in devices_found:

            if device["ip"] in new_ips:

                print(Fore.GREEN + f"""
[+] NEW DEVICE DETECTED

    IP ADDRESS : {device['ip']}
    HOSTNAME   : {device['hostname']}
    MAC        : {device['mac']}
    LAST SEEN  : {device['last_seen']}
""")

    else:

        print(Fore.YELLOW + "No new devices detected.")

    # =====================================================
    # REMOVED DEVICES
    # =====================================================

    print("\n")
    print(Fore.RED + "=" * 70)
    print(Fore.RED + "                  REMOVED DEVICES")
    print(Fore.RED + "=" * 70)

    if removed_ips:

        for device in previous_devices:

            if device["ip"] in removed_ips:

                print(Fore.RED + f"""
[-] DEVICE REMOVED

    IP ADDRESS : {device['ip']}
    HOSTNAME   : {device['hostname']}
    MAC        : {device['mac']}
""")

    else:

        print(Fore.YELLOW + "No devices removed.")

    # =====================================================
    # SAVE DATABASE
    # =====================================================

    save_database(devices_found)

    # =====================================================
    # SUMMARY
    # =====================================================

    print("\n")
    print(Fore.CYAN + "=" * 70)
    print(Fore.CYAN + "                        SUMMARY")
    print(Fore.CYAN + "=" * 70)

    print(Fore.GREEN + f"New Devices     : {len(new_ips)}")

    print(Fore.RED + f"Removed Devices : {len(removed_ips)}")

    print(Fore.YELLOW + f"Total Devices   : {len(devices_found)}")

    print(Fore.CYAN + f"\nDatabase saved to: {DATABASE_FILE}")

    print(Fore.CYAN + "=" * 70)
    print(Fore.CYAN + "Finished.")
    print(Fore.CYAN + "=" * 70)


# =========================================================
# START
# =========================================================

if __name__ == "__main__":
    main()
