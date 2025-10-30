#!/bin/sh
# Remove the symlinks if they exist
rm -f /var/log/nginx/access.log
rm -f /var/log/nginx/error.log
# Start nginx
exec nginx -g "daemon off;"
