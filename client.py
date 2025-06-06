import socket

BUF_SIZE = 8192
PORT = 58493 # Change this if using university servers  
HOST = "localhost"     
AUTH_NAME = "Lisan Thomas"         
VERBOSE = True # Controls printing sent and received messages to the terminal, change to False to disable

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
    largest = max(servers, key=lambda s: int(s[4]))
    return largest[0], int(largest[1])

server_costs = {'tiny': 0.5, 'small': 1, 'medium': 2, 'large': 4, 'xlarge': 8}
SHORT_THRESHOLD = 200 # Runtime threshold for classifying short jobs
SMALL_JOB_CORE_LIMIT = 4  # Core limit for small jobs
MEDIUM_JOB_CORE_LIMIT = 8  # Core limit for medium jobs
DEFAULT_SERVER_COST = 10 
EXCESS_CORES_PENALTY = 0.02

# Small jobs: Turnaround time optimization
SMALL_JOB_FINISH_WEIGHT = 0.97
SMALL_JOB_COST_WEIGHT = 0.03

# Medium jobs: More balanced approach 
MEDIUM_JOB_FINISH_WEIGHT = 0.6
MEDIUM_JOB_COST_WEIGHT = 0.4

# Large jobs: Focus on turnaround but maintain cost
LARGE_JOB_FINISH_WEIGHT = 0.75
LARGE_JOB_COST_WEIGHT = 0.25

def find_best_server(submission_time, job_cores, job_memory, job_disk, est_runtime, servers, server_free_time):
    best_server = None
    best_score = float('inf')

    for server in servers:
        server_type = server[0]
        server_id = int(server[1])
        server_cores = int(server[4])
        server_memory = int(server[5])
        server_disk = int(server[6])

        if server_cores >= job_cores and server_memory >= job_memory and server_disk >= job_disk:
            free_time = server_free_time[(server_type, server_id)]
            earliest_start = max(free_time, submission_time)
            finish_time = earliest_start + est_runtime

            # Get cost rate
            cost_rate = server_costs.get(server_type, DEFAULT_SERVER_COST)
            excess_cores = server_cores - job_cores

            # Apply adaptive scoring based on job characteristics
            if job_cores <= SMALL_JOB_CORE_LIMIT and est_runtime <= SHORT_THRESHOLD:
                # Prioritize turnaround time
                score = (SMALL_JOB_FINISH_WEIGHT * finish_time + 
                        SMALL_JOB_COST_WEIGHT * cost_rate * est_runtime)
            elif job_cores <= MEDIUM_JOB_CORE_LIMIT:
                # Maintain balance in all metrics
                score = (MEDIUM_JOB_FINISH_WEIGHT * finish_time + 
                        MEDIUM_JOB_COST_WEIGHT * cost_rate * est_runtime)
            else:
                # Consider cost optimization
                score = (LARGE_JOB_FINISH_WEIGHT * finish_time + 
                        LARGE_JOB_COST_WEIGHT * cost_rate * est_runtime)

            # Penalty for wasted resources
            score += EXCESS_CORES_PENALTY * excess_cores * est_runtime

            if score < best_score:
                best_server = (server_type, server_id)
                best_score = score

    if best_server is not None:
        return best_server[0], best_server[1], best_score

    largest = max(servers, key=lambda x: int(x[4]))
    return largest[0], int(largest[1]), float('inf')


def schedule_loop(sock, servers):
    server_free_time = {
        (s[0], int(s[1])): 0
        for s in servers
    }

    send(sock, "REDY")
    job_queue = [] 

    while True:
        message = receive_line()
        if message == "NONE":
            break

        parts = message.split()
        code = parts[0]

        if code == "JOBN":
            job_id = parts[1]
            sub_t = int(parts[2])
            cores = int(parts[3])
            mem = int(parts[4])
            disk = int(parts[5])
            est_rt = int(parts[6])

            job_queue.append((sub_t, job_id, cores, mem, disk, est_rt))
            job_queue.sort(key=lambda x: x[5]) 

            while job_queue:
                head = job_queue[0]
                (h_sub, h_id, h_cores, h_mem, h_disk, h_rt) = head

                s_type, s_id, finish_time = find_best_server(
                    h_sub, h_cores, h_mem, h_disk, h_rt, servers, server_free_time
                )

                if finish_time < float('inf'):
                    send(sock, f"SCHD {h_id} {s_type} {s_id}")
                    ack = receive_line() 
                    if ack != "OK":
                        print(f"Error scheduling job {h_id}: {ack}")
                        break

                    server_free_time[(s_type, s_id)] = finish_time
                    job_queue.pop(0)
                    send(sock, "REDY")
                    job_queue.sort(key=lambda x: x[5])
                    continue
                else:
                    scheduled = False
                    for idx in range(1, len(job_queue)):
                        (s_sub, s_job_id, s_cores, s_mem, s_disk, s_rt) = job_queue[idx]
                        s_type2, s_id2, finish2 = find_best_server(
                            s_sub, s_cores, s_mem, s_disk, s_rt, servers, server_free_time
                        )
                        if finish2 < float('inf'):
                            send(sock, f"SCHD {s_job_id} {s_type2} {s_id2}")
                            ack2 = receive_line()
                            if ack2 != "OK":
                                print(f"Error scheduling job {s_job_id}: {ack2}")
                                break

                            server_free_time[(s_type2, s_id2)] = finish2
                            job_queue.pop(idx)
                            send(sock, "REDY")
                            job_queue.sort(key=lambda x: x[5])
                            scheduled = True
                            break

                    if not scheduled:
                        break

        elif code == "JCPL":
            job_id = parts[1]
            end_t = int(parts[2])
            srv_t = parts[3]
            srv_i = int(parts[4])

            server_free_time[(srv_t, srv_i)] = end_t

            job_queue.sort(key=lambda x: x[5])
            while job_queue:
                (h_sub, h_id, h_cores, h_mem, h_disk, h_rt) = job_queue[0]
                s_type, s_id, finish_time = find_best_server(
                    h_sub, h_cores, h_mem, h_disk, h_rt, servers, server_free_time
                )
                if finish_time < float('inf'):
                    send(sock, f"SCHD {h_id} {s_type} {s_id}")
                    ack3 = receive_line()
                    if ack3 != "OK":
                        print(f"Error scheduling job {h_id}: {ack3}")
                        break

                    server_free_time[(s_type, s_id)] = finish_time
                    job_queue.pop(0)
                    send(sock, "REDY")
                    job_queue.sort(key=lambda x: x[5])
                    continue
                else:
                    break

            send(sock, "REDY")

        else:
            send(sock, "REDY")

    send(sock, "QUIT")
    response = receive_line()
    if response != "QUIT":
        raise RuntimeError(f"QUIT failed, got '{response}'")
    sock.close()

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
        print(f"Scheduling...\n")

    schedule_loop(sock, servers)