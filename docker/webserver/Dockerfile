FROM ubuntu:24.04

# Nginx is installed later by Ansible; the image only needs to be reachable by it.
RUN apt-get update \
 && apt-get install -y --no-install-recommends openssh-server sudo python3 \
 && rm -rf /var/lib/apt/lists/* \
 && mkdir -p /run/sshd \
 && useradd -m -s /bin/bash ansible \
 && echo "ansible ALL=(ALL) NOPASSWD:ALL" > /etc/sudoers.d/ansible \
 && sed -i -e 's/^#\?PasswordAuthentication.*/PasswordAuthentication no/' \
           -e 's/^#\?PermitRootLogin.*/PermitRootLogin no/' /etc/ssh/sshd_config

COPY --chown=ansible:ansible authorized_keys /home/ansible/.ssh/authorized_keys
RUN chmod 700 /home/ansible/.ssh && chmod 600 /home/ansible/.ssh/authorized_keys

EXPOSE 22 80
CMD ["/usr/sbin/sshd", "-D"]
