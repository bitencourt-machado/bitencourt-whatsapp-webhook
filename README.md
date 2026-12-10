# Webhook WhatsApp — Bitencourt Machado Advocacia
# Pacote pronto para hospedar (Render, Railway, Fly.io, etc.)
# Só Python padrão, sem dependências.

# Arquivos:
# - webhook.py        receptor (copiado de ../bin/webhook.py)
# - Procfile          comando de arranque
# - render.yaml       serviço Render (web, plano free)
# - Dockerfile        alternativa (qualquer host com Docker)
# - README.md         este arquivo

# Variáveis de ambiente na hospedagem (NUNCA commitar valores):
#   VERIFY_TOKEN   token de verificação do Meta (já existe em ../.verify_token)
#   READ_TOKEN     token para o Muse ler /inbox (já existe em ../.read_token)

# Endpoints depois de hospedado (https://SEU-DOMINIO):
#   GET  /health     -> OK
#   GET  /webhook?hub.mode=subscribe&hub.verify_token=...&hub.challenge=...
#   POST /webhook    <- Meta envia as mensagens
#   GET  /inbox?token=<READ_TOKEN>&since=<ISO>  <- Muse lê as mensagens novas

# Registrar no Meta (app "Bitencourt Machado Whats 2" > Conectar no WhatsApp > Etapa 2):
#   URL de retorno:  https://SEU-DOMINIO/webhook
#   Token de verificação: o valor de VERIFY_TOKEN
#   Assinar os campos: messages
#   Depois clicar em "Verificar e salvar".

# Atenção: no plano free do Render/Railway o disco é efêmero — as mensagens
# ficam no arquivo inbox/messages.jsonl até o serviço reiniciar. O Muse lê
# via /inbox a cada 15 min (cron) e guarda cópia no workspace, então nada
# se perde se a leitura estiver ativa. Para produção definitiva, trocar o
# arquivo por um banco (ex.: Postgres free do Render) — mesma API, só muda
# o armazenamento.
