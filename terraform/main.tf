terraform {
  required_version = ">= 1.4" # workspace select -or-create
  required_providers {
    docker = {
      source  = "kreuzwerker/docker"
      version = "~> 3.0"
    }
  }
}

provider "docker" {}

resource "docker_network" "app" {
  name = "sent-${var.app_name}-network"

  labels {
    label = "sent.app"
    value = var.app_name
  }
}

resource "docker_container" "web" {
  count = var.server_count
  name  = "sent-${var.app_name}-web-${format("%02d", count.index + 1)}"
  image = "sent-webserver:latest" # built by scripts/build-image.sh

  networks_advanced {
    name = docker_network.app.name
  }

  # SSH for Ansible, loopback only. Port = base + server number.
  ports {
    internal = 22
    external = var.ssh_base_port + count.index + 1
    ip       = "127.0.0.1"
  }

  labels {
    label = "sent.app"
    value = var.app_name
  }
}
