#!/bin/sh
# Starts a pod that passes the restricted Pod Security Standard and tries to reach TaskHub's services.
# With the network policies of Chapter 11, every connection must fail.
set -eu
KUBECTL=${KUBECTL:-kubectl}
$KUBECTL -n taskhub delete pod probe --ignore-not-found --now >/dev/null
$KUBECTL -n taskhub run probe --image=taskhub-api:1.4.0 --image-pull-policy=IfNotPresent --restart=Never \
  --overrides='{"spec":{"securityContext":{"runAsNonRoot":true,"runAsUser":10001,"seccompProfile":{"type":"RuntimeDefault"}},
    "containers":[{"name":"probe","image":"taskhub-api:1.4.0",
      "securityContext":{"allowPrivilegeEscalation":false,"capabilities":{"drop":["ALL"]}},
      "command":["python","-c","import socket,time\ntime.sleep(15)\nfor h,p in [(\"db\",5432),(\"keycloak\",8080),(\"api\",8000)]:\n  s=socket.socket(); s.settimeout(3)\n  try: s.connect((h,p)); print(h,p,\"open\")\n  except Exception as e: print(h,p,type(e).__name__)"]}]}}'
$KUBECTL -n taskhub wait --for=jsonpath='{.status.phase}'=Succeeded pod/probe --timeout=90s >/dev/null
$KUBECTL -n taskhub logs probe
