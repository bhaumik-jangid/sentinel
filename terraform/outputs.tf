output "servers" {
  value = [for c in docker_container.web : {
    name     = c.name
    ip       = c.network_data[0].ip_address
    ssh_port = c.ports[0].external
  }]
}
