#!/bin/sh
# 앱을 이 서버에 설치한다. 인터넷이 필요 없다. 관리자 권한으로 실행한다: sudo sh install.sh
# 다시 실행하면 새 버전으로 바꾸고, 설정 파일(/etc/@NAME@/env)은 그대로 둔다.
set -eu
NAME=@NAME@
VERSION=@VERSION@
HERE=$(cd "$(dirname "$0")" && pwd)
PLACE=/opt/$NAME

[ "$(id -u)" = 0 ] || { echo "멈춤: 관리자 권한으로 실행한다"; exit 1; }
[ "$(uname -m)" = x86_64 ] || { echo "멈춤: 이 묶음은 x86_64 서버용이다"; exit 1; }
cd "$HERE"
echo "1. 파일 확인"
sha256sum --quiet -c SHA256SUMS || { echo "멈춤: 파일이 바뀌었다. 다시 받는다"; exit 1; }
echo "2. 앱 설치: $PLACE/$VERSION"
id "$NAME" >/dev/null 2>&1 || useradd --system --home-dir "/var/lib/$NAME" --shell /usr/sbin/nologin "$NAME"
install -d -m 755 "$PLACE"
rm -rf "$PLACE/$VERSION.new"
mkdir "$PLACE/$VERSION.new"
tar -xzf python.tar.gz -C "$PLACE/$VERSION.new"
tar -xzf app.tar.gz -C "$PLACE/$VERSION.new"
"$PLACE/$VERSION.new/python/bin/python3" -c "import sys" || { echo "멈춤: 이 서버에서 Python이 돌지 않는다"; exit 1; }
chown -R root:root "$PLACE/$VERSION.new"
chmod -R go-w "$PLACE/$VERSION.new"
rm -rf "$PLACE/$VERSION"
mv "$PLACE/$VERSION.new" "$PLACE/$VERSION"
echo "3. 설정과 자료 폴더"
install -d -m 750 -o "$NAME" -g "$NAME" "/var/lib/$NAME"
install -d -m 750 -o root -g "$NAME" "/etc/$NAME"
[ -f "/etc/$NAME/env" ] || install -m 640 -o root -g "$NAME" env.example "/etc/$NAME/env"
echo "4. 서비스 등록"
ln -sfn "$PLACE/$VERSION" "$PLACE/current"
install -m 644 app.service "/etc/systemd/system/$NAME.service"
if [ -d /run/systemd/system ]; then
  systemctl daemon-reload
fi
echo "끝. 다음에 할 일:"
echo "  /etc/$NAME/env 의 값을 채운다"
echo "  systemctl enable --now $NAME"
echo "  웹서버에 nginx.conf 의 내용을 넣는다"
