**Infrastructure Monitoring Dashboard**  
A centralized infrastructure monitoring dashboard developed using Flask and the Proxmox REST API to provide real-time visibility into virtual machines across multiple Proxmox nodes.

**Project Overview**  
This solution was developed to eliminate the manual effort of checking VM status across multiple Proxmox nodes.
The dashboard aggregates infrastructure information into a single interface, providing operational visibility and resource utilization insights. The application is containerized using Docker, enabling consistent deployment across environments.

**Key Features**  
✅ Multi-node Proxmox integration  
✅ Real-time VM monitoring  
✅ Running/Stopped VM tracking  
✅ CPU utilization monitoring  
✅ Memory usage monitoring  
✅ Storage utilization reporting   
✅ VM detail view  
✅ Auto refresh capability  
✅ PDF and Excel report generation  
✅ REST API based architecture   
✅ Containerized deployment using Docker  
✅ Centralized infrastructure visibility  

**Installation (Local Setup)**  
- mkdir proxmox-infra-monitoring-dashboard  
- cd mkdir proxmox-infra-monitoring-dashboard  

**1.Create Virtual Environment**  
- python3 -m venv venv  
- source venv/bin/activate  

**2.Install Dependencies**  
- pip install -r requirements.txt  

**3.Run Application**  
- python app.py  

**4.Access:**  
- http://localhost:8080  

**Run Using Docker**  

**1.Build Image:**   
- docker build -t proxmox-dashboard .
  
**2.Start Container:**   
- docker run -d -p 8080:8080 --name proxmox-dashboard proxmox-dashboard  

**3.Verify:**
- docker ps  

**4.Access:**
- http://localhost:8080  

**Author**  
Pranjali Jagtap  
DevOps Engineer  
Skills: Linux | Docker | Kubernetes | Proxmox | Flask | Python | Git | Jenkins | ArgoCD

