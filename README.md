# COMP3100 Assignment 2: Design and implementation of a new scheduling algorithm

## Name: Lisan Thomas
## Student ID: 47508493

This repository contains an implementation in Python of a **hybrid Shortest Job First (SJF) and First Available First Capable (FAFC)** job scheduling algorithm for use with the `ds-sim` simulator.

The algorithm aims to minimize average turnaround time while balancing resource utilization and server rental cost. Jobs are categorized by estimated runtime (short, medium, long) and assigned to servers based on availability, capacity, and efficiency.


## Files
- `client.py` – main scheduling client that connects to the `ds-server`, parses jobs, and schedules them accordingly
- `ds_test.py` – contains automate running scripts of multiple configuration files to evaluate and generate results based on evaluation metrics


## How to Run The Client 

### Login using the University Server (via SSH) 
In terminal, run: 
```bash
ssh studentID@ash.science.mq.edu.au
```

### Run `ds_test.py` to evaluate all configuration test files
```bash 
cd ds-test/ 

python3 ./ds_test.py "python3 client.py" -n -p 58493 -c TestConfigs
```

### Run a Single Configuration Test File
In one terminal, run:
```bash 
./ds-server -p 58493 -c TestConfigs/config12-long-med.xml -n -v brief 
```

Then in a new terminal, login to University server, run the client:
```bash
cd ds-sim/src/pre-compiled

python3 client.py
```

## Generate Gantt Chart 
In one terminal, run:
```bash
cd ds-sim/src/pre-compiled 

./ds-server -p 58493 -c ../../configs/stage2/s2-config01.xml -n -v brief > out.log
```

Then in second terminal, login to University server, run the client:
```bash
cd ds-sim/src/pre-compiled

python3 client.py
```






