# -*- coding: utf-8 -*-

"""
HUAWEI SWITCH AUTOMATION SCRIPT

FEATURES
---------------------------------------------------
1. Read switches from Excel file
2. Connect via SSH
3. Try multiple passwords automatically
4. Save current configuration
5. Execute commands from TXT file
6. Handle interactive prompts automatically
7. Wait for slow Huawei commands
8. Generate detailed logs
9. Save backup files
10. Continue even if one switch fails

REQUIRED FILES
---------------------------------------------------
switches.xlsx
commands.txt
script.py

EXCEL FORMAT (WITHOUT HEADER)
---------------------------------------------------
COLUMN A = IP ADDRESS
COLUMN B = USERNAME
COLUMN C = PASSWORD
COLUMN D = SYSNAME

EXAMPLE:
---------------------------------------------------
10.1.1.1 | admin | password123 | SW_CORE
10.1.1.2 | admin | password456 | SW_ACCESS

INSTALL LIBRARIES
---------------------------------------------------
python3 -m pip install pandas openpyxl netmiko
"""

import pandas as pd
from netmiko import ConnectHandler
from netmiko import NetmikoTimeoutException
from netmiko import NetmikoAuthenticationException
from datetime import datetime
import traceback
import os
import time

# =====================================================
# FILES
# =====================================================

EXCEL_FILE = "switches.xlsx"
COMMANDS_FILE = "commands.txt"

BACKUP_DIR = "backups"
LOG_DIR = "logs"

os.makedirs(BACKUP_DIR, exist_ok=True)
os.makedirs(LOG_DIR, exist_ok=True)

# =====================================================
# LOAD COMMANDS
# =====================================================

try:

    commands = []

    with open(COMMANDS_FILE, "r", encoding="utf-8") as f:

        for line in f:

            line = line.strip()

            # Ignore empty lines
            if not line:
                continue

            # Ignore comments
            if line.startswith("#"):
                continue

            commands.append(line)

    print(f"[OK] {len(commands)} commands loaded")

except Exception as e:

    print("[ERROR] Failed to load commands.txt")
    print(str(e))
    input("Press ENTER to exit...")
    exit()

# =====================================================
# LOAD EXCEL
# =====================================================

try:

    df = pd.read_excel(EXCEL_FILE, header=None)

    print(f"[OK] {len(df)} switches found")

except Exception as e:

    print("[ERROR] Failed to read Excel file")
    print(str(e))
    input("Press ENTER to exit...")
    exit()

# =====================================================
# PROCESS EACH SWITCH
# =====================================================

for index, row in df.iterrows():

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    log = None

    try:

        # =================================================
        # GET DATA FROM EXCEL
        # =================================================

        ip = str(row[0]).strip()
        username = str(row[1]).strip()
        password = str(row[2]).strip()
        sysname = str(row[3]).strip()

        if sysname == "" or sysname.lower() == "nan":
            sysname = ip.replace(".", "_")

        # =================================================
        # CREATE LOG FILE
        # =================================================

        log_file = os.path.join(
            LOG_DIR,
            f"{sysname}_{timestamp}.log"
        )

        log = open(log_file, "w", encoding="utf-8")

        # =================================================
        # LOG FUNCTION
        # =================================================

        def write_log(message):
            print(message)
            log.write(message + "\n")
            log.flush()

        write_log("=" * 60)
        write_log(f"DEVICE: {sysname}")
        write_log(f"IP: {ip}")
        write_log("=" * 60)

        # =================================================
        # PASSWORD LIST
        # =================================================

        PASSWORD_LIST = [
            password,
            "Byd@2024",
            "Byd@12#$",
            "Byd@bxwl2026"
        ]

        # Remove duplicates
        PASSWORD_LIST = list(dict.fromkeys(PASSWORD_LIST))

        # =================================================
        # SSH PARAMETERS
        # =================================================

        device = {
            "device_type": "huawei",
            "host": ip,
            "username": username,
            "password": "",
            "port": 22,
            "timeout": 20,
            "conn_timeout": 20,
            "banner_timeout": 20,
            "auth_timeout": 20,
            "fast_cli": False,
        }

        # =================================================
        # TRY MULTIPLE PASSWORDS
        # =================================================

        conn = None
        authenticated = False

        for current_password in PASSWORD_LIST:

            try:

                write_log(
                    f"[INFO] Trying password: {current_password}"
                )

                device["password"] = current_password

                conn = ConnectHandler(**device)

                authenticated = True

                write_log(
                    "[OK] SSH connected successfully"
                )

                break

            except NetmikoAuthenticationException:

                write_log(
                    f"[AUTH FAILED] {current_password}"
                )

                time.sleep(3)

            except Exception as e:

                write_log(
                    f"[CONNECTION ERROR] {str(e)}"
                )

                time.sleep(3)

        # =================================================
        # VALIDATE AUTHENTICATION
        # =================================================

        if not authenticated:

            raise Exception(
                "Authentication failed for all passwords"
            )

        # =================================================
        # DISABLE PAGINATION
        # =================================================

        conn.send_command_timing(
            "screen-length 0 temporary"
        )

        time.sleep(2)

        # =================================================
        # BACKUP CURRENT CONFIGURATION
        # =================================================

        write_log(
            "[INFO] Collecting current configuration..."
        )

        config = conn.send_command_timing(
            "display current-configuration",
            delay_factor=5,
            read_timeout=300
        )

        time.sleep(3)

        # =================================================
        # SAVE BACKUP
        # =================================================

        backup_file = os.path.join(
            BACKUP_DIR,
            f"{sysname}_{timestamp}.txt"
        )

        with open(backup_file, "w", encoding="utf-8") as backup:

            backup.write(config)

        write_log(
            f"[OK] Backup saved: {backup_file}"
        )

        # =================================================
        # EXECUTE COMMANDS
        # =================================================

        write_log(
            "[INFO] Executing commands manually..."
        )

        device_output = ""

        for cmd in commands:

            try:

                write_log(f"CMD -> {cmd}")

                # =========================================
                # DEFAULT WAIT TIME
                # =========================================

                wait_time = 1

                # =========================================
                # LONG EXECUTION COMMANDS
                # =========================================

                slow_commands = [
                    "rsa local-key-pair create",
                    "save",
                    "stelnet",
                    "aaa",
                    "snmp-agent",
                ]

                for slow_cmd in slow_commands:

                    if slow_cmd in cmd.lower():

                        wait_time = 3

                # RSA KEY SIZE COMMAND
                if "3072" in cmd:

                    wait_time = 30

                write_log(
                    f"[INFO] Waiting {wait_time}s"
                )

                # =========================================
                # SEND COMMAND
                # =========================================

                output = conn.send_command_timing(
                    cmd,
                    strip_prompt=False,
                    strip_command=False,
                    delay_factor=5,
                    read_timeout=300
                )

                time.sleep(wait_time)

                device_output += output + "\n"

                write_log(output)

                lower_output = output.lower()

                # =========================================
                # HANDLE INTERACTIVE QUESTIONS
                # =========================================

                if (
                    "y/n" in lower_output
                    or "[y/n]" in lower_output
                    or "continue" in lower_output
                    or "confirm" in lower_output
                ):

                    write_log(
                        "[INFO] Auto-confirmation: y"
                    )

                    output2 = conn.send_command_timing(
                        "y",
                        strip_prompt=False,
                        strip_command=False,
                        delay_factor=5,
                        read_timeout=300
                    )

                    time.sleep(wait_time)

                    device_output += output2 + "\n"

                    write_log(output2)

            except Exception as e:

                write_log(
                    f"[COMMAND ERROR] {cmd} -> {str(e)}"
                )

        # =================================================
        # FINAL DEVICE OUTPUT
        # =================================================

        write_log("DEVICE OUTPUT:")
        write_log(device_output)

        # =================================================
        # DISCONNECT
        # =================================================

        conn.disconnect()

        write_log("[OK] DEVICE FINISHED")

    except NetmikoTimeoutException as e:

        if log:
            write_log("[TIMEOUT ERROR]")
            write_log(str(e))

    except Exception as e:

        if log:
            write_log("[GENERAL ERROR]")
            write_log(str(e))
            write_log(traceback.format_exc())

    finally:

        try:
            if log:
                log.close()
        except:
            pass

print("\nPROCESS FINISHED")
input("Press ENTER to exit...")