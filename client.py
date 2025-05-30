import socket

BUF_SIZE    = 1024
PORT        = 58493 # Change this if using university servers  
HOST        = "localhost"     
AUTH_NAME   = "Lisan Thomas"         
VERBOSE     = True # Controls printing sent and received messages to the terminal, change to False to disable

def send(sock: socket.socket, message: str):
    if VERBOSE:
        print(f">>> {message}")
    sock.sendall(f"{message}\n".encode("utf-8"))

sock_file = None 

def receive_line():
    line = sock_file.readline()
    if not line:
        raise RuntimeError("Connection closed unexpectedly")
    line = line.strip()
    if VERBOSE:
        print(f"<<< {line}")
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
    largest = max(servers, key=lambda s: int(s[4]))
    return largest[0], int(largest[1])

def find_best_server(job_cores, job_mem, job_disk, servers):
    best_server = None
    min_excess = float('inf')
    
    for s in servers:
        server_cores = int(s[4])
        server_mem = int(s[5])
        server_disk = int(s[6])

        if server_cores >= job_cores and server_mem >= job_mem and server_disk >= job_disk:
            excess = server_cores - job_cores
            if excess < min_excess:
                min_excess = excess
                best_server = (s[0], int(s[1]))

    if best_server:
        return best_server
    else:
        # Return largest server 
        return find_largest(servers)

def schedule_loop(sock, servers):
    send(sock, "REDY") 

    while True:
        message = receive_line()
        if message == "NONE":
            break

        parts = message.split()
        code = parts[0]

        if code == "JOBN":
            job_id = parts[1]
            cores_required = int(parts[2])
            mem_required = int(parts[3])
            disk_required = int(parts[4])

            best_server = find_best_server(cores_required, mem_required, disk_required, servers)
            server_type, server_id = best_server

            send(sock, f"SCHD {job_id} {server_type} {server_id}")
            ack = receive_line()
            if ack != "OK":
                print(f"Error: {ack}")
            
            send(sock, "REDY")

        elif code == "JCPL":
            send(sock, "REDY")

        else:
            print(f"Unknown message: {message}")



def quit_client(sock):
    send(sock, "QUIT")
    response = receive_line()
    if response != "QUIT":
        raise RuntimeError(f"QUIT failed, got '{response}'")
    sock.close()

if __name__ == "__main__":
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(30.0)
    sock.connect((HOST, PORT))
    sock_file = sock.makefile('r')  

    handshake(sock)

    servers = get_all_servers(sock)
    if VERBOSE:
        print(f"Scheduling loop...\n")

    schedule_loop(sock, servers)

    quit_client(sock)

