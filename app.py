import requests
import urllib3
import time
import pandas as pd
import logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)
from config import *
from flask import (
    Flask,
    jsonify,
    render_template,
    render_template_string,
    send_file
)

from reportlab.platypus import (
    SimpleDocTemplate,
    Table,
    TableStyle,
    Paragraph,
    Spacer
)

from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.pagesizes import landscape, A4

from datetime import datetime

urllib3.disable_warnings()

app = Flask(__name__)

NODE_IPS = PROXMOX_NODES
USERNAME = PROXMOX_USER
PASSWORD = PROXMOX_PASSWORD

cache_data = {}
last_fetch_time = 0

#Authentication and Session Management
def get_session(ip):
    try:
        url = f"https://{ip}:8006/api2/json/access/ticket"

        res = requests.post(url, data={
            "username": USERNAME,
            "password": PASSWORD
        }, verify=False)

        if res.status_code != 200:
            logging.error(f"Login failed: {ip}")
            return None, None

        json_data = res.json()
        if "data" not in json_data:
            logging.error(f"No login data: {ip}")
            return None, None

        ticket = json_data["data"].get("ticket")
        csrf = json_data["data"].get("CSRFPreventionToken")

        if not ticket:
            logging.error(f"Invalid ticket: {ip}")
            return None, None

        cookies = {"PVEAuthCookie": ticket}
        headers = {"CSRFPreventionToken": csrf}

        return cookies, headers

    except Exception as e:
        logging.error(f"LOGIN ERROR: {ip}")
        return None, None


#Dashboard UI
@app.route("/")
def home():
    return render_template("index.html")


#Dashboard APIs
@app.route("/dashboard")
def dashboard():
    global cache_data, last_fetch_time

    current_time = time.time()

    if current_time - last_fetch_time < 15:
        return jsonify(cache_data)

    servers = {}
    total_vms = 0
    running = 0
    stopped = 0
    db = 0
    app_count = 0
    web = 0

    for ip in NODE_IPS:

        cookies, headers = get_session(ip)

        if not cookies:
            logging.warning(f"Skipping IP: {ip}")
            continue

        try:
            res = requests.get(
                f"https://{ip}:8006/api2/json/nodes",
                cookies=cookies,
                headers=headers,
                verify=False
            )

            if res.status_code != 200:
               logging.error(f"Node fetch failed: {ip}")
                continue

            node_data = res.json()

            if "data" not in node_data:
                print("No node data:", ip)
                continue

            for node in node_data["data"]:

                node_name = node["node"]

                servers[node_name] = {
                    "vms": [],
                    "type": "APP"
                }

                vm_res = requests.get(
                    f"https://{ip}:8006/api2/json/nodes/{node_name}/qemu",
                    cookies=cookies,
                    headers=headers,
                    verify=False
                )

                if vm_res.status_code != 200:
                    logging.error(f"VM fetch failed: {ip}")
                    continue

                vm_data = vm_res.json()

                if "data" not in vm_data:
                    print("No VM data:", ip)
                    continue

                for vm in vm_data["data"]:
                    total_vms += 1

                    name = vm.get("name", "").lower()

                    if "db" in name:
                        servers[node_name]["type"] = "DB"
                        db += 1
                    elif "web" in name:
                        servers[node_name]["type"] = "WEB"
                        web += 1
                    else:
                        app_count += 1

                    if vm.get("status") == "running":
                        running += 1
                    else:
                        stopped += 1

                    servers[node_name]["vms"].append(vm)

        except Exception as e:
            print("ERROR:", ip, e)

    cache_data = {
        "total_vms": total_vms,
        "running": running,
        "stopped": stopped,
        "db": db,
        "app": app_count,
        "web": web,
        "servers": servers
    }
    last_fetch_time = current_time
    return jsonify(cache_data)

#Report Generation

@app.route("/report")
def report():

    if not cache_data:
        dashboard()

    data = cache_data

    html = """
    <html>
    <body>
        <h1>Proxmox Infrastructure Report</h1>

        <h3>Summary</h3>

        <ul>
            <li>Total VMs: {{data.total_vms}}</li>
            <li>Running: {{data.running}}</li>
            <li>Stopped: {{data.stopped}}</li>
            <li>DB: {{data.db}}</li>
            <li>WEB: {{data.web}}</li>
            <li>APP: {{data.app}}</li>
        </ul>

        <table border="1" cellpadding="5">
            <tr>
                <th>Node</th>
                <th>VM Name</th>
                <th>Status</th>
                <th>CPU Cores</th>
                <th>CPU %</th>
                <th>RAM Used</th>
                <th>RAM Total</th>
                <th>RAM %</th>
                <th>Disk Used</th>
                <th>Disk Total</th>
            </tr>

            {% for node, server in data.servers.items() %}
                {% for vm in server.vms %}
                <tr>
                    <td>{{node}}</td>
                    <td>{{vm.name}}</td>
                    <td>{{vm.status}}</td>
                    <td>{{vm.maxcpu}}</td>
                    <td>{{"%.2f"|format(vm.cpu * 100)}}%</td>
                    <td>{{"%.1f"|format(vm.mem/1024/1024)}}</td>
                    <td>{{"%.1f"|format(vm.maxmem/1024/1024)}}</td>
                    <td>{{"%.1f"|format((vm.mem/vm.maxmem)*100)}}%</td>
                    <td>{{"%.1f"|format(vm.disk/1024/1024/1024)}}</td>
                    <td>{{"%.1f"|format(vm.maxdisk/1024/1024/1024)}}</td>
                </tr>
                {% endfor %}
            {% endfor %}
        </table>
    </body>
    </html>
    """

    return render_template_string(html, data=data)

@app.route("/excel-report")
def excel_report():

    if not cache_data:
        dashboard()

    rows = []

    for node, server in cache_data["servers"].items():
        for vm in server["vms"]:

            rows.append({
                "Node": node,
                "VM Name": vm.get("name", ""),
                "Status": vm.get("status", ""),
                "CPU Cores": vm.get("maxcpu", ""),
                "CPU %": round(vm.get("cpu", 0) * 100, 2),
                "RAM Used (MB)": round(vm.get("mem", 0) / 1024 / 1024, 1),
                "RAM Total (MB)": round(vm.get("maxmem", 0) / 1024 / 1024, 1),
                "Disk Used (GB)": round(vm.get("disk", 0) / 1024 / 1024 / 1024, 1),
                "Disk Total (GB)": round(vm.get("maxdisk", 0) / 1024 / 1024 / 1024, 1)
            })

    df = pd.DataFrame(rows)

    filename = "proxmox_report.xlsx"

    with pd.ExcelWriter(filename, engine="openpyxl") as writer:
        df.to_excel(writer, index=False)

    return send_file(
        filename,
        as_attachment=True
    )

@app.route("/pdf-report")
def pdf_report():

    data = cache_data

    filename = "proxmox_report.pdf"

    doc = SimpleDocTemplate(
        filename,
        pagesize=landscape(A4)
    )

    elements = []

    styles = getSampleStyleSheet()

    elements.append(
        Paragraph(
            "Proxmox Infrastructure Report",
            styles['Title']
        )
    )

    elements.append(
        Paragraph(
            f"Generated On : {datetime.now()}",
            styles['Normal']
        )
    )

    elements.append(Spacer(1,20))

    summary = [
        ["Metric","Value"],
        ["Total VMs", str(data["total_vms"])],
        ["Running", str(data["running"])],
        ["Stopped", str(data["stopped"])],
        ["DB", str(data["db"])],
        ["WEB", str(data["web"])],
        ["APP", str(data["app"])]
    ]

    summary_table = Table(summary)

    summary_table.setStyle(TableStyle([
        ('BACKGROUND',(0,0),(-1,0),colors.blue),
        ('TEXTCOLOR',(0,0),(-1,0),colors.white),
        ('GRID',(0,0),(-1,-1),1,colors.black)
    ]))

    elements.append(summary_table)
    elements.append(Spacer(1,20))

    vm_rows = [["Node","VM Name","Status", "CPU Cores", "CPU %", "RAM Used(MB)", "RAM Total(MB)", "RAM %", "Disk Used(GB)", "Disk Total(GB)"]]

    for node, server in data["servers"].items():

        for vm in server["vms"]:

            cpu = round(vm.get("cpu", 0) * 100, 2)

            ram_used = round(
                vm.get("mem", 0) / 1024 / 1024,
                1
            )

            ram_total = round(
                vm.get("maxmem", 0) / 1024 / 1024,
                1
            )

            ram_perc = round(
                (vm.get("mem", 0) / vm.get("maxmem", 1)) * 100,
                1
            )

            disk_used = round(
                vm.get("disk", 0) / 1024 / 1024 / 1024,
                1
            )

            disk_total = round(
                vm.get("maxdisk", 0) / 1024 / 1024 / 1024,
                1
            )

            vm_rows.append([
                node,
                vm.get("name", ""),
                vm.get("status", ""),
                str(vm.get("cpus", "-")),
                f"{cpu}%",
                str(ram_used),
                str(ram_total),
                f"{ram_perc}%",
                str(disk_used),
                str(disk_total)
            ])

    vm_table = Table(vm_rows)

    vm_table.setStyle(TableStyle([
        ('BACKGROUND',(0,0),(-1,0),colors.green),
        ('TEXTCOLOR',(0,0),(-1,0),colors.white),
        ('GRID',(0,0),(-1,-1),1,colors.black)
    ]))

    elements.append(vm_table)

    doc.build(elements)

    return send_file(
        filename,
        as_attachment=True
    )


# VM Details API
@app.route("/vm/<node>/<vmid>")
def vm_details(node, vmid):

    for ip in NODE_IPS:

        cookies, headers = get_session(ip)

        if not cookies:
            continue

        try:
            res = requests.get(
                f"https://{ip}:8006/api2/json/nodes/{node}/qemu/{vmid}/status/current",
                cookies=cookies,
                headers=headers,
                verify=False
            )

            if res.status_code == 200:
                return jsonify(res.json()["data"])

        except:
            continue

    return jsonify({"error": "VM not found"})

@app.route("/health")
def health():
    return jsonify({
        "status": "UP"
    })

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080, debug=True)
