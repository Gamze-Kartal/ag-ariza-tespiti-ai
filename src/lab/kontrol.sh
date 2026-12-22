#!/bin/bash
echo "== 1) Ag gecidi (router 192.168.50.1) =="
ping -c 3 -W 1 192.168.50.1 | tail -2
echo "== 2) Internet (8.8.8.8) =="
ping -c 3 -W 1 8.8.8.8 | tail -2
echo "== 3) DNS (web.lab) =="
dig web.lab +short +time=2 +tries=1
echo "== 4) Web (http://192.168.50.10) =="
curl -s -o /dev/null -m 3 -w "HTTP kodu: %{http_code}  sure: %{time_total}s\n" http://192.168.50.10
echo "curl cikis kodu: $?"
