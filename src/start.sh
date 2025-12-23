#!/bin/bash
envsubst < /app/settings.json.template > /app/settings.json

printenv | grep -v '^_$' | while IFS='=' read -r key value; do
  printf 'export %s=%q\n' "$key" "$value"
done > /app/env.sh
chmod 600 /app/env.sh

# Create cron job file
cat <<EOF > /etc/cron.d/mycron
*/2 * * * * . /app/env.sh && /usr/local/bin/python /app/os_active.py >> /var/log/panda_os/record_active.txt 2>&1
*/2 * * * * . /app/env.sh && /usr/local/bin/python /app/os_running.py >> /var/log/panda_os/record_running.txt 2>&1
*/10 * * * * . /app/env.sh && /usr/local/bin/python /app/os_completed.py >> /var/log/panda_os/record.txt 2>&1
*/2 * * * * . /app/env.sh && /usr/local/bin/python /app/os_harvester.py >> /var/log/panda_os/record_harvester.txt 2>&1
0 0 * * * /usr/sbin/logrotate -v /app/logrotate.conf >> /var/log/panda_os/logrotate.log 2>&1
EOF

chmod 0644 /etc/cron.d/mycron
crontab /etc/cron.d/mycron
cron -f
