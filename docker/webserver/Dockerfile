FROM ubuntu:24.04

# Nginx is installed later by Ansible. Its packages are only downloaded here, and the package lists are kept, so a
# deploy installs from the image: fast, and it works without internet access in the containers.
# (docker-clean would delete the downloaded packages and lists again.)
RUN rm -f /etc/apt/apt.conf.d/docker-clean \
 && apt-get update \
 && apt-get install -y --no-install-recommends openssh-server sudo python3 \
 && apt-get install -y --no-install-recommends --download-only nginx \
 && mkdir -p /run/sshd \
 && useradd -m -s /bin/bash ansible \
 && echo "ansible ALL=(ALL) NOPASSWD:ALL" > /etc/sudoers.d/ansible \
 && sed -i -e 's/^#\?PasswordAuthentication.*/PasswordAuthentication no/' \
           -e 's/^#\?PermitRootLogin.*/PermitRootLogin no/' /etc/ssh/sshd_config

COPY --chown=ansible:ansible authorized_keys /home/ansible/.ssh/authorized_keys
RUN chmod 700 /home/ansible/.ssh && chmod 600 /home/ansible/.ssh/authorized_keys

EXPOSE 22 80
CMD ["/usr/sbin/sshd", "-D"]
