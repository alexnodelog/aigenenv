#!/usr/bin/env bash
# Does a time limit switch the protection on again, and can the person's own account (no sudo) stop or change it?
set -u
ok() { echo "| $1 | $2 |" | tee -a "${GITHUB_STEP_SUMMARY:-/dev/null}"; }
echo -e "\n| timer, $(uname -s) | result |\n|---|---|" >> "${GITHUB_STEP_SUMMARY:-/dev/null}"
D=/opt/onoff; S=/var/db/onoff; [ "$(uname)" = Darwin ] || S=/var/lib/onoff
sudo mkdir -p $D $S
sudo tee $D/on.sh >/dev/null <<'X'
#!/bin/sh
# state file: <time it was turned off> <time to turn on>
S="$1"; [ -f "$S/off" ] || exit 0
read -r from until < "$S/off"; now=$(date +%s)
case "$from$until" in *[!0-9]*|'') from=0; until=0 ;; esac
if [ "$now" -ge "$until" ] || [ "$now" -lt "$from" ]; then echo on > "$S/policy" && rm "$S/off"; fi
X
sudo chmod 755 $D/on.sh
off() { sudo rm -f $S/policy; echo "$1" | sudo tee $S/off >/dev/null; }
waiton() { for i in $(seq "$1"); do [ -f $S/policy ] && return 0; sleep 1; done; return 1; }
now=$(date +%s)
off "$((now-9)) $((now+900))"; sudo $D/on.sh $S; [ ! -f $S/policy ] && ok "time left: stays off" OK || ok "time left: stays off" FAIL
off "$((now-90)) $((now-1))"; sudo $D/on.sh $S; waiton 1 && ok "time over: turns on" OK || ok "time over: turns on" FAIL
off "$((now+86400)) $((now+90000))"; sudo $D/on.sh $S; waiton 1 && ok "clock set back: turns on" OK || ok "clock set back: turns on" FAIL
off "garbage"; sudo $D/on.sh $S; waiton 1 && ok "state file damaged: turns on" OK || ok "state file damaged: turns on" FAIL
if [ "$(uname)" = Darwin ]; then
  P=/Library/LaunchDaemons/aigenenv.onoff.plist
  sudo tee $P >/dev/null <<X
<?xml version="1.0" encoding="UTF-8"?><!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict><key>Label</key><string>aigenenv.onoff</string><key>ProgramArguments</key><array><string>/bin/sh</string><string>$D/on.sh</string><string>$S</string></array>
<key>RunAtLoad</key><true/><key>StartInterval</key><integer>15</integer></dict></plist>
X
  sudo chown root:wheel $P; sudo chmod 644 $P
  start() { sudo launchctl bootstrap system $P; }; stop() { launchctl bootout system/aigenenv.onoff; launchctl disable system/aigenenv.onoff; }
  alive() { sudo launchctl print system/aigenenv.onoff >/dev/null 2>&1; }; end() { sudo launchctl bootout system/aigenenv.onoff; sudo rm -f $P; }
else
  P=/etc/systemd/system/aigenenv-onoff.timer
  printf '[Service]\nType=oneshot\nExecStart=%s/on.sh %s\n' $D $S | sudo tee /etc/systemd/system/aigenenv-onoff.service >/dev/null
  printf '[Timer]\nOnBootSec=15\nOnActiveSec=15\nOnUnitActiveSec=15\nAccuracySec=1\n[Install]\nWantedBy=timers.target\n' | sudo tee $P >/dev/null
  start() { sudo systemctl daemon-reload; sudo systemctl enable --now aigenenv-onoff.timer; }; stop() { systemctl --no-ask-password stop aigenenv-onoff.timer; systemctl --no-ask-password disable aigenenv-onoff.timer; systemctl --no-ask-password mask aigenenv-onoff.timer; }
  alive() { systemctl is-active --quiet aigenenv-onoff.timer && systemctl is-enabled --quiet aigenenv-onoff.timer; }; end() { sudo systemctl disable --now aigenenv-onoff.timer; sudo rm -f $P /etc/systemd/system/aigenenv-onoff.service; }
fi
now=$(date +%s); off "$now $((now+20))"; start; t0=$(date +%s)
waiton 90 && ok "turned on by itself after a 20 s limit" "OK, $(($(date +%s)-t0)) s" || ok "turned on by itself" FAIL
now=$(date +%s); off "$now $((now+900))"
stop 2>&1 | tail -3; alive && ok "without sudo: the timer cannot be stopped" OK || ok "without sudo: the timer cannot be stopped" FAIL
for t in "echo '9 9999999999' > $S/off" "rm -f $S/off" "echo x > $D/on.sh" "rm -f $D/on.sh" "mv $D ${D}2" "rm -f $P" "date -s '2020-01-01' || date 010100002020"; do
  if sh -c "$t" 2>/dev/null; then ok "without sudo: $t" "FAIL, it worked"; else ok "without sudo: $t" "refused"; fi; done
end; sudo rm -rf $D $S
