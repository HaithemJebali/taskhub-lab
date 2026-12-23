# The attacker's workstation in the lab network
FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends curl jq nmap netcat-openbsd \
 && rm -rf /var/lib/apt/lists/*
RUN pip install sqlmap==1.8.12 httpx==0.28.1
WORKDIR /work
CMD ["sleep", "infinity"]
