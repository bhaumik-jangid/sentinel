variable "app_name" {
  type = string
  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{1,20}$", var.app_name))
    error_message = "app_name must match ^[a-z][a-z0-9-]{1,20}$."
  }
}

variable "server_count" {
  type    = number
  default = 2
  validation {
    condition     = var.server_count >= 1 && var.server_count <= 5
    error_message = "server_count must be 1 to 5."
  }
}

# Flask passes 2000 + app_id*10; server n gets base + n.
variable "ssh_base_port" {
  type = number
}
