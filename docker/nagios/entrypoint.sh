#!/bin/bash
set -e
# The mounted key has the host user's ownership; ssh needs a 0600 file owned by the user running it.
if [ -f /keys-src/sent_ansible ]; then
  install -o nagios -g nagios -m 600 /keys-src/sent_ansible /keys/sent_ansible
fi
chmod 0777 /var/log/sent
mkdir -p /run/apache2 /var/lock/apache2
apache2ctl start
# Nagios stays PID 1 so `docker kill -s HUP` reloads its config.
exec setpriv --reuid=nagios --regid=nagios --init-groups /usr/sbin/nagios4 /etc/nagios4/nagios.cfg
