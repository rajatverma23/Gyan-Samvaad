#!/bin/sh
# Save the database to /backups once a day and keep the newest ones.
#   sh /backup.sh       keep running (the backup service)
#   sh /backup.sh now   save one at once
set -u
keep=${BACKUP_KEEP:-14}
umask 077 # the files hold accounts and conversations

save() {
    name=/backups/gyan-$(date +%Y%m%d-%H%M%S).dump
    if pg_dump -h db -U gyan -d gyan -Fc -f "$name.part"; then
        chown "$(stat -c %u:%g /backups)" "$name.part" # to the owner of the folder, not root
        mv "$name.part" "$name"
        ls -1t /backups/gyan-*.dump | tail -n "+$((keep + 1))" | xargs -r rm --
        echo "saved ${name#/backups/}"
    else
        rm -f "$name.part"
        echo "BACKUP FAILED" >&2
        return 1
    fi
}

if [ "${1:-}" = now ]; then
    save
    exit
fi
while true; do
    # Restarting the service must not push older days out of the ones kept
    if ! find /backups -name 'gyan-*.dump' -mmin -1380 | grep -q .; then
        save
    fi
    sleep 3600
done
