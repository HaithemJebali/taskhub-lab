#!/bin/sh
# Deploys TaskHub into the current Kubernetes context (kind in the book).
# Needs: .env (scripts/env-from-sops.sh), .secrets/tls (scripts/lab-ca.sh), the images loaded into the cluster.
set -eu
KUBECTL=${KUBECTL:-kubectl}
$KUBECTL apply -f k8s/namespace.yaml
$KUBECTL -n taskhub create secret generic taskhub-secrets --from-env-file=.env \
    --dry-run=client -o yaml | $KUBECTL apply -f -
$KUBECTL -n taskhub create secret generic taskhub-tls --from-file=.secrets/tls/server.crt \
    --from-file=.secrets/tls/server.key --from-file=.secrets/tls/ca.crt \
    --dry-run=client -o yaml | $KUBECTL apply -f -
$KUBECTL -n taskhub create configmap db-init --from-file=01-schema.sql=db/schema.sql \
    --from-file=02-seed.sql=db/seed.sql --dry-run=client -o yaml | $KUBECTL apply -f -
$KUBECTL -n taskhub create configmap keycloak-realm --from-file=keycloak/realm-taskhub.json \
    --dry-run=client -o yaml | $KUBECTL apply -f -
$KUBECTL apply -f k8s/networkpolicy.yaml -f k8s/db.yaml -f k8s/keycloak.yaml -f k8s/api.yaml
