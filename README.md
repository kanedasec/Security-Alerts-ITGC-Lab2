# Alertas de Segurança + Coleta Automática de Evidências ITGC - Lab 2

Este projeto estende o **Lab 1** – a pequena aplicação Flask com `/healthz`, `/login` e `/metrics` – para adicionar:

- **Regras de alerta do Prometheus** focadas em segurança  
- **Alertmanager** integrado com o Prometheus  
- Um **coletor de evidências** em Python que consulta o Prometheus e salva JSON em `evidence/YYYYMMDD/`
- Um mapeamento claro de **ITGC → métrica → evidência**

> O código da aplicação (do Lab 1) está em `app/` e expõe as métricas:
> - `login_requests_total`
> - `login_failures_total`
> - `login_latency_seconds` (histograma)

---

## Estrutura do Repositório

```text
security-alerts-itgc/
  ├── app/  
  │   ├── app.py
  │   └── Dockerfile
  ├── docker-compose.yml
  ├── alertmanager/
  │   └── alertmanager.yml
  ├── prometheus/
  │   ├── prometheus.yml
  │   └── security-rules.yml
  ├── evidence_collector/
  │   └── collect.py
  ├── evidence/
  ├── Requirements.txt                
  └── README.md
```

---

## Componentes

### App Flask (Revisão do Dia 1)

A aplicação em `previous-project-1/` expõe:

- `/healthz` – healthcheck  
- `/login` – endpoint propositalmente “instável”:
  - incrementa `login_requests_total`
  - ~30% das vezes incrementa `login_failures_total` e retorna HTTP 401  
  - sempre registra o tempo de requisição em `login_latency_seconds`
- `/metrics` – expõe métricas Prometheus usando `prometheus_client`

Métricas principais:

- `login_requests_total` – total de tentativas de login
- `login_failures_total` – total de falhas de login
- `login_latency_seconds_bucket` / `_sum` / `_count` – histograma de latência

Essas métricas formam os **SLIs** de segurança e confiabilidade da autenticação.

---

## Prometheus

Arquivo: `prometheus/prometheus.yml`

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

alerting:
  alertmanagers:
    - static_configs:
        - targets:
            - "alertmanager:9093"

rule_files:
  - "security-rules.yml"

scrape_configs:
  - job_name: "day2-app"
    metrics_path: "/metrics"
    static_configs:
      - targets: ["app:5000"]
```

- Faz scrape da aplicação Flask em `app:5000/metrics`
- Carrega regras de alerta de `security-rules.yml`
- Envia alertas para o Alertmanager em `alertmanager:9093`

---

### Regras de Alerta de Segurança

Arquivo: `prometheus/security-rules.yml`

```yaml
groups:
  - name: security-alerts
    rules:
      - alert: ExcessiveLoginFailures
        expr: increase(login_failures_total[5m]) > 15
        for: 1m
        labels:
          severity: high
        annotations:
          summary: "Número excessivo de falhas de login"
          description: "Mais de 15 falhas de login em 5 minutos."

      - alert: LoginLatencySLOViolation
        expr: histogram_quantile(
                0.95,
                sum(rate(login_latency_seconds_bucket[5m])) by (le)
              ) > 0.5
        for: 2m
        labels:
          severity: medium
        annotations:
          summary: "Violação do SLO de latência de login"
          description: "p95 da latência de login acima de 0,5s nos últimos 5 minutos."

      - alert: LowLoginTraffic
        expr: rate(login_requests_total[5m]) < 0.1
        for: 10m
        labels:
          severity: low
        annotations:
          summary: "Tráfego de login muito baixo"
          description: "Tráfego de login atipicamente baixo nos últimos 10 minutos."
```

---

## Alertmanager

Arquivo: `alertmanager/alertmanager.yml`

```yaml
global:
  resolve_timeout: 5m

route:
  receiver: "default-receiver"
  group_by: ["alertname", "severity"]
  group_wait: 10s
  group_interval: 1m
  repeat_interval: 1h

receivers:
  - name: "default-receiver"
    # Futuro: adicionar integrações de email/Slack/webhook aqui
```

---

## Coletor de Evidências (Pipeline ITGC)

Arquivo: `evidence_collector/collect.py`

O coletor:

- consulta métricas do Prometheus via API HTTP  
- salva evidências em JSON dentro de `evidence/YYYYMMDD/`  
- coleta:
  - falhas de login  
  - solicitações de login  
  - histograma de latência  

---

## Mapeamento ITGC → Métrica → Evidência

| Categoria ITGC        | Controle / Objetivo                                           | Métrica / Sinal                        | Evidência                                             |
|-----------------------|---------------------------------------------------------------|----------------------------------------|--------------------------------------------------------|
| Controle de Acesso    | Detectar excesso de falhas de login                          | `login_failures_total`                 | `evidence/YYYYMMDD/login_failures_total.json`         |
| Logging & Monitoring  | Eventos de autenticação observáveis via `/metrics`           | `login_requests_total`                 | `login_requests_total.json` + status do target        |
| Performance / SLO     | Garantir SLO de latência de login                            | `login_latency_seconds` (p95)          | `login_latency_histogram.json` + histórico de alertas |
| Controles de Monitoramento | Configuração e ativação de alertas                 | `security-rules.yml`                   | Arquivo versionado no Git                             |
| Detecção de Incidentes | Alertas para condições anômalas                              | `ExcessiveLoginFailures`, `LowLoginTraffic`, `LoginLatencySLOViolation` | Status dos alertas no Prometheus/Alertmanager         |

---

## Como Executar

```bash
docker-compose up --build
```

Serviços:

- App: http://localhost:5000  
- Prometheus: http://localhost:9090  
- Alertmanager: http://localhost:9093  

---

### Gerar tráfego para alimentar métricas

```
#!/usr/bin/env bash
for i in {1..50}; do
    curl -s -o /dev/null -w "%{http_code}
" http://localhost:5000/login
done
```

---

## Como Gerar Evidências

```bash
cd evidence_collector
python collect.py
```

Arquivos gerados:

```text
evidence/YYYYMMDD/login_failures_total.json
evidence/YYYYMMDD/login_latency_histogram.json
evidence/YYYYMMDD/login_requests_total.json
```

