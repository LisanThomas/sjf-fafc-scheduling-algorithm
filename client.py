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

def schedule_loop(sock, largest_type, largest_id):
    while True:
        send(sock, "REDY")
        message = receive_line()
        print(f"Loop received: {message}")

        if message == "NONE":
            break

        parts = message.split()
        if parts[0] == "JOBN":
            job_id = parts[1]
            print(f"SCHEDULING job {job_id} to {largest_type} {largest_id}")
            send(sock, f"SCHD {job_id} {largest_type} {largest_id}")
            ack = receive_line()
            print(f"SCHD result: {ack}")
            if ack != "OK":
                raise RuntimeError(f"SCHD failed, got '{ack}'")
        elif parts[0] == "JCPL":
            continue
        else:
            print(f"Got unexpected message: {message}")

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
    largest_type, largest_id = find_largest(servers)
    if VERBOSE:
        print(f"Using largest server: {largest_id} (ID {largest_id})\n")

    schedule_loop(sock, largest_type, largest_id)

    quit_client(sock)

