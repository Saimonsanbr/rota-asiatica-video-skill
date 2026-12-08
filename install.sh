#!/usr/bin/env bash
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKILL_NAME="produzir-videos-rota-asiatica"
SKILL_DEST="${SKILL_DEST:-$HOME/.gemini/config/skills/$SKILL_NAME}"
VENV_DIR="${VENV_DIR:-$REPO_DIR/.venv}"

echo "==> 1. Instalando a skill em: $SKILL_DEST"
mkdir -p "$(dirname "$SKILL_DEST")"
rm -rf "$SKILL_DEST"
cp -R "$REPO_DIR/skills/$SKILL_NAME" "$SKILL_DEST"

echo "==> 2. Criando ambiente Python dos scripts em: $VENV_DIR"
python3 -m venv "$VENV_DIR"
"$VENV_DIR/bin/pip" install --upgrade pip
"$VENV_DIR/bin/pip" install -r "$REPO_DIR/requirements.txt"

echo "==> 3. Instalando dependências do motor de motion graphics (mauri)"
if command -v uv >/dev/null 2>&1; then
  (cd "$REPO_DIR/tools/mauri" && uv sync)
else
  echo "AVISO: 'uv' não encontrado. Instale via https://docs.astral.sh/uv/ e rode 'uv sync' dentro de tools/mauri."
fi

echo "==> 4. Verificando ferramentas de sistema (ffmpeg, node, npx)"
for bin in ffmpeg ffprobe node npx; do
  if command -v "$bin" >/dev/null 2>&1; then
    echo "  [OK] $bin -> $(command -v "$bin")"
  else
    echo "  [FALTANDO] $bin — instale antes de usar a skill"
  fi
done

echo ""
echo "Instalação base concluída!"
echo "Próximo passo obrigatório para o modo motion_imagem (cf-image-cli):"
echo "  1. cd \"$REPO_DIR/tools/cf-image-cli\""
echo "  2. npx wrangler login"
echo "  3. npx wrangler deploy"
echo "  4. (Recomendado) npx wrangler secret put API_KEY"
echo "  5. cp .env.example .env  # e preencha CF_IMAGE_WORKER_URL e CF_IMAGE_API_KEY"
