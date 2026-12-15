FROM node:22-bookworm-slim

RUN apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    bash ca-certificates curl git python3 \
  && rm -rf /var/lib/apt/lists/* \
  && npm install -g --no-audit --no-fund @openai/codex @anthropic-ai/claude-code \
  && npm cache clean --force

COPY --from=antigravity-cli:local /usr/local/bin/ttyd /usr/local/bin/ttyd

COPY entrypoint.sh /usr/local/bin/ai-cli-entrypoint.sh
RUN chmod +x /usr/local/bin/ai-cli-entrypoint.sh

WORKDIR /mnt/disk1/Workspace
ENTRYPOINT ["/usr/local/bin/ai-cli-entrypoint.sh"]
