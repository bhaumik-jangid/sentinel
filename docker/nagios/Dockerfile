FROM ubuntu:24.04
ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      nagios4 nagios4-cgi monitoring-plugins-basic monitoring-plugins-standard \
      apache2 openssh-client curl ansible-core \
 && rm -rf /var/lib/apt/lists/* \
 && a2enmod cgi >/dev/null \
 && echo "ServerName localhost" > /etc/apache2/conf-available/servername.conf \
 && a2enconf servername >/dev/null \
 && mkdir -p /opt/sent /var/log/sent /keys

# Use the packaged nagios.cfg but load only Sentinel's objects (no localhost/printer/switch samples).
RUN sed -i -e '/^cfg_file=/d' -e '/^cfg_dir=/d' \
           -e 's/^use_syslog=.*/use_syslog=0/' \
           -e 's/^event_handler_timeout=.*/event_handler_timeout=120/' /etc/nagios4/nagios.cfg \
 && printf 'cfg_file=/etc/nagios4/sent-base.cfg\ncfg_dir=/etc/nagios4/sent.d\n' >> /etc/nagios4/nagios.cfg

COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh
EXPOSE 80
ENTRYPOINT ["/entrypoint.sh"]
