import socket

BUF_SIZE = 8192
PORT = 58493
HOST = "localhost"     
AUTH_NAME = "Lisan Thomas"         
VERBOSE = True

DEFAULT_SOCKET_TIMEOUT = 10.0
SHORT_JOB_THRESHOLD = 200
MEDIUM_JOB_THRESHOLD = 1000
AVAILABLE_TIME_WINDOW = 100

def send(sock: socket.socket, message: str):
    if VERBOSE:
        print(f" {message}")
    sock.sendall(f"{message}\n".encode("utf-8"))

sock_file = None 

def receive_line():
    line = sock_file.readline()
    if not line:
        raise RuntimeError("Connection closed unexpectedly")
    line = line.strip()
    if VERBOSE:
        print(f" {line}")
    return line

def handshake(sock):
    send(sock, "HELO")
    response = receive_line()
    if response != "OK":
        raise RuntimeError(f"Handshake HELO failed, got '{response}'")
    send(sock, f"AUTH {AUTH_NAME}")
    response = receive_line()
    if response != "OK":
        raise RuntimeError(f"Handshake AUTH failed, got '{response}'")

def get_all_servers(sock):
    send(sock, "GETS All")
    header = receive_line()
    parts = header.split()
    if parts[0] != "DATA":
        raise RuntimeError(f"Expected DATA, got '{header}'")
    
    n = int(parts[1])
    send(sock, "OK")
    servers = []
    for _ in range(n):
        line = receive_line()
        servers.append(line.split())

    send(sock, "OK")
    end = receive_line()
    if end != ".":
        raise RuntimeError(f"Expected '.', got '{end}'")
    return servers

def find_largest(servers):
    largest = max(servers, key=lambda server: int(server[4]))
    return largest[0], int(largest[1])

def get_available_servers(sock, cores, memory, disk):
    """Get first available server"""
    send(sock, f"GETS Avail {cores} {memory} {disk}")
    header = receive_line()
    parts = header.split()
    
    if parts[0] != "DATA":
        return []
    
    n = int(parts[1])
    send(sock, "OK")
    
    available_servers = []
    for _ in range(n):
        line = receive_line()
        parts = line.split()
        
        server_type = parts[0]
        server_id = int(parts[1])
        state = parts[2]
        available_time = int(parts[3])
        server_cores = int(parts[4])
        server_memory = int(parts[5])
        server_disk = int(parts[6])
        
        available_servers.append({
            'type': server_type,
            'id': server_id,
            'state': state,
            'available_time': available_time,
            'cores': server_cores,
            'memory': server_memory,
            'disk': server_disk
        })
    
    if n > 0:
        send(sock, "OK")
    
    end = receive_line()
    if end != ".":
        raise RuntimeError(f"Expected '.', got '{end}'")
    
    return available_servers

def find_first_capable(servers, cores, memory, disk):
    for server in servers:
        server_type = server[0]
        server_id = int(server[1])
        server_cores = int(server[4])
        server_memory = int(server[5])
        server_disk = int(server[6])
        
        if server_cores >= cores and server_memory >= memory and server_disk >= disk:
            return server_type, server_id
 
    return None, None

def find_best_server(sock, cores, memory, disk, servers, runtime):
    # Get available servers for current job
    available = get_available_servers(sock, cores, memory, disk)
    
    if not available:
        # If no servers are available, choose first capable
        server_type, server_id = find_first_capable(servers, cores, memory, disk)
        if server_type is not None:
            return server_type, server_id
        return find_largest(servers)
    
    # Handle short jobs for turnaround time minimization
    if runtime < SHORT_JOB_THRESHOLD:
        # Find immediate available servers
        idle_servers = [s for s in available if s['state'] == 'idle' and 
                       (s['available_time'] <= 0 or s['available_time'] == -1)]
        
        if idle_servers:
            # Use idle server for short jobs to minimize execution time
            idle_servers.sort(key=lambda s: -s['cores'])
            return idle_servers[0]['type'], idle_servers[0]['id']
    
    # Handle medium jobs to optimize resource utilization
    if runtime < MEDIUM_JOB_THRESHOLD:
        # Find idle servers or fastest available server
        immediate = [s for s in available if s['available_time'] <= AVAILABLE_TIME_WINDOW]
        if immediate:
            # Choose the most immediate and smallest server
            immediate.sort(key=lambda s: (s['cores'], s['available_time']))
            return immediate[0]['type'], immediate[0]['id']
    
    # If no immediate servers are available, pick the first available
    return available[0]['type'], available[0]['id']

def schedule_loop(sock, servers):
    send(sock, "REDY")

    while True:
        message = receive_line()
        
        if not message:
            print("Warning: Received empty message")
            break
            
        if message == "NONE":
            break

        parts = message.split()
        if not parts:
            print("Warning: Received message with no parts")
            continue
            
        code = parts[0]

        if code == "JOBN":
            job_id = parts[1]
            submission_time = int(parts[2])
            cores = int(parts[3])
            memory = int(parts[4])
            disk = int(parts[5])
            runtime = int(parts[6])
            
            if VERBOSE:
                print(f"Job {job_id}: cores={cores}, mem={memory}, disk={disk}, runtime={runtime}")

            # Find the best server
            server_type, server_id = find_best_server(
                sock, cores, memory, disk, servers, runtime
            )
            
            if VERBOSE:
                print(f"Scheduling job {job_id} to {server_type} {server_id}")
            
            # Schedule the job
            send(sock, f"SCHD {job_id} {server_type} {server_id}")
            response = receive_line()
            
            if response == ".":
                print(f"Error: Server is unable to schedule job {job_id} to {server_type} {server_id}")
            elif response != "OK":
                print(f"Unexpected response '{response}' for job {job_id}")
            
            send(sock, "REDY")

        elif code == "JCPL":
            send(sock, "REDY")
            
        elif code == "ERR":
            print(f"Received error: {message}")
            send(sock, "REDY")

        else:
            print(f"Unknown message type: {message}")
            send(sock, "REDY")

    quit_client(sock)

def quit_client(sock):
    send(sock, "QUIT")
    response = receive_line()
    if response != "QUIT":
        print(f"Warning: Expected QUIT, got '{response}'")
    sock.close()

if __name__ == "__main__":
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(DEFAULT_SOCKET_TIMEOUT)
    sock.connect((HOST, PORT))
    sock_file = sock.makefile('r')  

    handshake(sock)

    servers = get_all_servers(sock)
    if VERBOSE:
        print(f"\nServer Configuration:")
        for i, s in enumerate(servers):
            print(f"  [{i}] {s[0]} {s[1]}: cores={s[4]}, memory={s[5]}, disk={s[6]}")
        print(f"\nScheduling...\n")

    schedule_loop(sock, servers)