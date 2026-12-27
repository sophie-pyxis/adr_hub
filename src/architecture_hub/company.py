"""Files for the cloud of a company: any Kubernetes, one closed place for each environment. Text only; nothing is created."""

from __future__ import annotations


def kubernetes(name: str) -> str:
    """One environment: it runs without rights, and the network lets through only what the hub needs."""
    return f"""# The hub in {name}. Read it with your platform team: every line marked CHANGE depends on your company.
apiVersion: v1
kind: Namespace
metadata:
  name: adr-hub-{name}
  labels: {{ pod-security.kubernetes.io/enforce: restricted }}
---
apiVersion: v1
kind: ConfigMap
metadata: {{ name: adr-hub, namespace: adr-hub-{name} }}
data:
  ADR_HUB_HOST: hub-{name}.example.org # CHANGE: the private name of this address
  ADR_HUB_LOGIN_ISSUER: https://login.example.org # CHANGE: who signs the tokens of your company
  ADR_HUB_LOGIN_AUDIENCE: adr-hub-{name} # CHANGE: the identity of this application
  ADR_HUB_LOGIN_KEYS: https://login.example.org/keys # CHANGE: the public keys (JWKS)
  ADR_HUB_LOGIN_HEADER: authorization # CHANGE: where your gateway puts the token
  ADR_HUB_LOGIN_CLAIM: email
---
apiVersion: apps/v1
kind: Deployment
metadata: {{ name: adr-hub, namespace: adr-hub-{name} }}
spec:
  replicas: 2
  selector: {{ matchLabels: {{ app: adr-hub }} }}
  template:
    metadata: {{ labels: {{ app: adr-hub }} }}
    spec:
      automountServiceAccountToken: false
      securityContext: {{ runAsNonRoot: true, runAsUser: 10001, seccompProfile: {{ type: RuntimeDefault }} }}
      containers:
        - name: hub
          image: IMAGE # company.sh writes the image here, always by its digest
          ports: [{{ containerPort: 8080 }}]
          envFrom: [{{ configMapRef: {{ name: adr-hub }} }}]
          env:
            # Your vault creates this secret. The address needs sslmode=verify-full.
            - name: ADR_HUB_DSN
              valueFrom: {{ secretKeyRef: {{ name: adr-hub-database, key: address }} }}
          securityContext: {{ allowPrivilegeEscalation: false, readOnlyRootFilesystem: true, capabilities: {{ drop: [ALL] }} }}
          readinessProbe: {{ httpGet: {{ path: /health, port: 8080 }}, periodSeconds: 10 }}
          livenessProbe: {{ tcpSocket: {{ port: 8080 }}, periodSeconds: 20 }}
          resources: {{ requests: {{ cpu: 100m, memory: 256Mi }}, limits: {{ memory: 512Mi }} }}
          volumeMounts: [{{ name: scratch, mountPath: /tmp }}]
      volumes: [{{ name: scratch, emptyDir: {{ sizeLimit: 64Mi }} }}]
---
apiVersion: v1
kind: Service
metadata: {{ name: adr-hub, namespace: adr-hub-{name} }}
spec:
  selector: {{ app: adr-hub }}
  ports: [{{ port: 80, targetPort: 8080 }}]
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata: {{ name: adr-hub, namespace: adr-hub-{name} }}
spec:
  podSelector: {{}}
  policyTypes: [Ingress, Egress]
  ingress:
    # Only your gateway comes in.
    - from: [{{ namespaceSelector: {{ matchLabels: {{ kubernetes.io/metadata.name: gateway }} }} }}] # CHANGE: its namespace
      ports: [{{ port: 8080 }}]
  egress:
    - to: [{{ namespaceSelector: {{ matchLabels: {{ kubernetes.io/metadata.name: kube-system }} }} }}]
      ports: [{{ port: 53, protocol: UDP }}, {{ port: 53, protocol: TCP }}]
    - to: [{{ ipBlock: {{ cidr: 10.0.0.0/24 }} }}] # CHANGE: the private network of the database
      ports: [{{ port: 5432 }}]
    - to: [{{ ipBlock: {{ cidr: 10.0.1.0/24 }} }}] # CHANGE: where the public keys of the login are read
      ports: [{{ port: 443 }}]
"""


def promote(names: list[str]) -> str:
    """The same image goes through every environment, and never jumps one."""
    before = "\n".join(
        f'  {name}) BEFORE="{names[n - 1] if n else ""}"; CONTEXT="${{CONTEXT_{name.upper()}:?the kubectl context of {name}}}" ;;'
        for n, name in enumerate(names)
    )
    contexts = "\n".join(
        f'  {name}) echo "${{CONTEXT_{name.upper()}:?the kubectl context of {name}}}" ;;' for name in names
    )
    return f"""#!/bin/sh
# Puts one image in one environment. Read it before you run it: it acts on your clusters.
# Usage: CONTEXT_{names[0].upper()}=my-cluster ./company.sh {"|".join(names)} registry.example.org/adr-hub@sha256:...
set -eu
ENVIRONMENT="${{1:?say the environment}}"
IMAGE="${{2:?say the image, with its digest}}"
case "$IMAGE" in *@sha256:*) ;; *) echo "use the digest: a tag can be moved to another image" >&2; exit 2 ;; esac
context_of() {{ case "$1" in
{contexts}
esac; }}
case "$ENVIRONMENT" in
{before}
  *) echo "unknown environment" >&2; exit 2 ;;
esac
if [ -n "$BEFORE" ]; then
  THERE="$(context_of "$BEFORE")"
  RUNS="$(kubectl --context "$THERE" --namespace "adr-hub-$BEFORE" get deployment adr-hub --output 'jsonpath={{.spec.template.spec.containers[0].image}}')"
  [ "$RUNS" = "$IMAGE" ] || {{ echo "$BEFORE runs another image; put this one there first" >&2; exit 3; }}
  kubectl --context "$THERE" --namespace "adr-hub-$BEFORE" rollout status deployment/adr-hub --timeout=10s
fi
FILE="$(dirname "$0")/kubernetes-$ENVIRONMENT.yaml"
if grep -v '^ *#' "$FILE" | grep -q 'example\\.org'; then echo "$FILE still has example addresses" >&2; exit 2; fi
sed "s|image: IMAGE.*|image: $IMAGE|" "$FILE" | kubectl --context "$CONTEXT" apply --filename -
kubectl --context "$CONTEXT" --namespace "adr-hub-$ENVIRONMENT" rollout status deployment/adr-hub --timeout=180s
"""


SECURITY = (
    """# Answers for a security review

| Question | Answer |
|---|---|
| What is stored? | The text of decisions, their links and history, the names of people, and short passages of code that a report quotes. Whole files of code are not stored. |
| Where? | In one Postgres for each environment. Encryption at rest, its key, the region and the backup belong to your database. |
| What leaves the network? | The hub calls only its database and the address of the public keys of your login. The LLM of each person is another matter: your company decides which one may read decisions. |
| How do people come in? | Through your gateway and your login. The hub checks signature, issuer, audience and expiry of the token at each request. Keys for the screens are off. |
| How do agents come in? | At `/mcp/` with one key for each agent. The database keeps only a hash. A key has no end date: replace it by creating it again with the same name. |
| Can the hub reach our repositories? | No. Git stays on the computers and in the pipeline that have the folders. |
| Who did what? | Every change has person, agent, time and a seal chained to the one before; `adr-hub verify` finds a change made behind its back. |
| What can the program do in the cluster? | It runs without root, without rights in the cluster, on a disk that it cannot write. |

## What it does not have yet

- Roles inside the hub: who comes in reads every decision that is there. Use one hub for each group that must not see the other.
- An end date for agent keys, and a limit of calls: put the limit in your gateway.
- A feed for your security monitoring. The table `event` can be read by a query.
- A test by an outside security firm.
""",
    """# Respostas para a revisão de segurança

| Pergunta | Resposta |
|---|---|
| O que fica guardado? | O texto das decisões, as ligações e o histórico delas, nomes de pessoas e trechos curtos de código citados em relatórios. Arquivos inteiros de código não são guardados. |
| Onde? | Em um Postgres para cada ambiente. A criptografia em repouso, a chave dela, a região e o backup são do seu banco. |
| O que sai da rede? | O hub chama só o banco dele e o endereço das chaves públicas do seu login. O LLM de cada pessoa é outra questão: a empresa decide qual pode ler decisões. |
| Como as pessoas entram? | Pelo portão e pelo login da empresa. O hub confere assinatura, emissor, destinatário e validade do token a cada requisição. As chaves para as telas ficam desligadas. |
| Como os agentes entram? | Em `/mcp/`, com uma chave para cada agente. O banco guarda só um hash. A chave não tem data de fim: troque criando outra com o mesmo nome. |
| O hub alcança nossos repositórios? | Não. O Git continua nos computadores e na esteira que têm as pastas. |
| Quem fez o quê? | Cada mudança tem pessoa, agente, hora e um selo encadeado ao anterior; `adr-hub verify` acha uma mudança feita por fora. |
| O que o programa pode fazer no cluster? | Ele roda sem root, sem permissões no cluster e com um disco em que não grava. |

## O que ainda não tem

- Papéis dentro do hub: quem entra lê todas as decisões que estão ali. Use um hub para cada grupo que não pode ver o outro.
- Data de fim para chaves de agentes, e limite de chamadas: ponha o limite no seu portão.
- Envio para o monitoramento de segurança. A tabela `event` pode ser lida por consulta.
- Teste feito por uma empresa de segurança externa.
""",
)
STEPS = (
    [
        "Take `SECURITY.md` to your security team first. It also says what the hub does not have yet.",
        "Ask for one private Postgres for each environment, version 15 or newer, and keep each address in your vault as the secret `adr-hub-database`.",
        "Register the hub in your login, once for each environment. Your gateway must send the signed token of the person in a header.",
        "In the gateway, `/` passes through the login. `/mcp/` goes straight to the hub, because agents bring their own key. Both stay on the private network.",
        "Change every line marked CHANGE in the `kubernetes-*.yaml` files.",
        "Build the image in your pipeline, scan it, push it to your registry and write down its digest.",
        "Run `company.sh` for the first environment. It refuses to put an image in the next one before the one before runs it.",
        "Someone with access to the database makes the agent keys: `adr-hub --env prod --person ana@example.org key reader --as data`. The name is the same that the login gives.",
        "Repositories are read where the folders are: run `adr-hub --env prod sync` there, or in your pipeline.",
    ],
    [
        "Leve primeiro o `SECURITY.md` ao time de segurança. Ele também diz o que o hub ainda não tem.",
        "Peça um Postgres privado para cada ambiente, versão 15 ou mais nova, e guarde cada endereço no cofre como o segredo `adr-hub-database`.",
        "Registre o hub no login da empresa, uma vez para cada ambiente. O portão precisa enviar o token assinado da pessoa em um cabeçalho.",
        "No portão, `/` passa pelo login. `/mcp/` vai direto ao hub, porque os agentes trazem a própria chave. Os dois ficam na rede privada.",
        "Mude cada linha marcada com CHANGE nos arquivos `kubernetes-*.yaml`.",
        "Monte a imagem na sua esteira, faça a varredura, envie ao seu registro e anote o digest.",
        "Rode `company.sh` para o primeiro ambiente. Ele se recusa a pôr uma imagem no próximo antes que o anterior a use.",
        "Alguém com acesso ao banco cria as chaves dos agentes: `adr-hub --env prod --person ana@example.org key reader --as data`. O nome é o mesmo que o login informa.",
        "Os repositórios são lidos onde estão as pastas: rode `adr-hub --env prod sync` ali, ou na sua esteira.",
    ],
)
