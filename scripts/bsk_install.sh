#!/usr/bin/env bash
# 在 Windows (Git Bash) 上稳健安装 BrowserSkill CLI (bsk)。
#
# 背景踩坑：
#   1. GitHub Releases 资产下载地址走 HTTP/2 时，代理 TLS 握手失败（schannel / Empty reply）
#      -> 必须加 --http1.1 和 -k
#   2. 直连 objects.githubusercontent.com 仅约 40KB/s，9MB 要几分钟
#      -> 用 https://ghfast.top/ 镜像前缀，速度提升约 7 倍
#   3. manifest 里的 asset.digest 是整个 zip 的 sha256，不是解压出的 exe
#
# 用法：bash bsk_install.sh

set -euo pipefail

REPO="Tencent/BrowserSkill"
WORKDIR="${TMPDIR:-/tmp}/bsk_install_$$"
mkdir -p "$WORKDIR"
cd "$WORKDIR"

echo ">>> 1. 通过 GitHub API 拿最新 release 信息"
curl -k -sS --max-time 30 "https://api.github.com/repos/${REPO}/releases/latest" -o release.json

ASSET_NAME=$(python -c "import json;d=json.load(open('release.json'));print([a['name'] for a in d['assets'] if 'windows' in a['name'].lower()][0])")
ASSET_URL=$(python -c "import json;d=json.load(open('release.json'));print([a['browser_download_url'] for a in d['assets'] if 'windows' in a['name'].lower()][0])")
EXPECTED_SHA=$(python -c "import json;d=json.load(open('release.json'));print([a['digest'] for a in d['assets'] if 'windows' in a['name'].lower()][0].split(':')[-1])")
echo "    asset: $ASSET_NAME"
echo "    expected sha256: $EXPECTED_SHA"

echo ">>> 2. 用 ghfast 镜像 + HTTP/1.1 下载"
MIRROR="https://ghfast.top/"
curl -k -L --http1.1 --retry 3 --retry-delay 2 --max-time 180 \
  "${MIRROR}${ASSET_URL}" -o bsk.zip

echo ">>> 3. 校验 zip 的 sha256"
ACTUAL_SHA=$(sha256sum bsk.zip | awk '{print $1}')
if [ "$ACTUAL_SHA" != "$EXPECTED_SHA" ]; then
  echo "!! SHA 不匹配: 期望 $EXPECTED_SHA, 实际 $ACTUAL_SHA" >&2
  echo "   尝试用官方源 --http1.1 重下后再比对" >&2
  exit 1
fi
echo "    校验通过"

echo ">>> 4. 解压 bsk.exe 到 ~/.local/bin"
mkdir -p "$HOME/.local/bin"
python -c "import zipfile;zipfile.ZipFile('bsk.zip').extract('bsk.exe', '$HOME/.local/bin')"

echo ">>> 5. 验证版本"
"$HOME/.local/bin/bsk.exe" --version

echo ""
echo "完成。接着："
echo "  1) 后台启动 daemon: BSK_AUTO_START=0 ~/.local/bin/bsk.exe daemon start --foreground"
echo "  2) bsk doctor 检查扩展连接；未连接则在 Edge 装 BrowserSkill 扩展"
