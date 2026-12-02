#!/bin/bash

echo "--- Configurando latencias en Nodo A (172.28.0.2) ---"
docker exec -it nodo_a bash -c "
  tc qdisc del dev eth0 root 2>/dev/null || true
  tc qdisc add dev eth0 root handle 1: prio
  tc qdisc add dev eth0 parent 1:3 handle 30: netem delay 20ms
  tc qdisc add dev eth0 parent 1:2 handle 20: netem delay 40ms
  tc filter add dev eth0 protocol ip parent 1:0 prio 3 u32 match ip dst 172.28.0.3 flowid 1:3
  tc filter add dev eth0 protocol ip parent 1:0 prio 2 u32 match ip dst 172.28.0.4 flowid 1:2
"

echo "--- Configurando latencias en Nodo B (172.28.0.3) ---"
docker exec -it nodo_b bash -c "
  tc qdisc del dev eth0 root 2>/dev/null || true
  tc qdisc add dev eth0 root handle 1: prio
  tc qdisc add dev eth0 parent 1:3 handle 30: netem delay 20ms
  tc qdisc add dev eth0 parent 1:2 handle 20: netem delay 25ms
  tc filter add dev eth0 protocol ip parent 1:0 prio 3 u32 match ip dst 172.28.0.2 flowid 1:3
  tc filter add dev eth0 protocol ip parent 1:0 prio 2 u32 match ip dst 172.28.0.4 flowid 1:2
"

echo "--- Configurando latencias en Nodo C (172.28.0.4) ---"
docker exec -it nodo_c bash -c "
  tc qdisc del dev eth0 root 2>/dev/null || true
  tc qdisc add dev eth0 root handle 1: prio
  tc qdisc add dev eth0 parent 1:3 handle 30: netem delay 40ms
  tc qdisc add dev eth0 parent 1:2 handle 20: netem delay 25ms
  tc filter add dev eth0 protocol ip parent 1:0 prio 3 u32 match ip dst 172.28.0.2 flowid 1:3
  tc filter add dev eth0 protocol ip parent 1:0 prio 2 u32 match ip dst 172.28.0.3 flowid 1:2
"

echo "[OK] Latencias aplicadas correctamente."
