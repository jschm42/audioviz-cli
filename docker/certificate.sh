#!/bin/sh
# Creates a self-signed certificate for the address of the studio, if there is none.
# Your own certificate in the same place is never replaced.
set -eu
umask 077
host=$CLIPWEAVER_HTTPS_HOST
case "$host" in
  '' | *[!A-Za-z0-9.-]*) echo "CLIPWEAVER_HTTPS_HOST has to be a name or an IPv4 address: $host" >&2; exit 1 ;;
  *[!0-9.]*) name="DNS:$host" ;;
  *) name="IP:$host" ;;
esac

mkdir -p /data/https
file="/data/https/$host"
if [ -e "$file.crt" ]; then
  # Renews its own certificate one month before it ends.
  openssl x509 -in "$file.crt" -noout -checkend 2592000 > /dev/null && exit 0
  openssl x509 -in "$file.crt" -noout -issuer | grep -q "ClipWeaver" || exit 0
fi

# Not a CA, so that whoever trusts it does not also trust certificates signed with its key.
cat > /tmp/certificate.cnf <<END
[req]
distinguished_name = subject
x509_extensions = extensions
prompt = no
[subject]
O = ClipWeaver
CN = ClipWeaver Studio
[extensions]
subjectAltName = $name
basicConstraints = critical, CA:FALSE
extendedKeyUsage = serverAuth
END
openssl req -x509 -nodes -days 825 -newkey ec -pkeyopt ec_paramgen_curve:prime256v1 \
  -config /tmp/certificate.cnf -keyout "$file.key.new" -out "$file.crt.new" 2> /dev/null
mv "$file.key.new" "$file.key"
mv "$file.crt.new" "$file.crt"
echo "Created a certificate for $host"
