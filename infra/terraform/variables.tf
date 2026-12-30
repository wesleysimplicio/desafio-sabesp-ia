variable "project" {
  type    = string
  default = "sabesp-nfse-ia"
}

variable "aws_region" {
  type    = string
  default = "sa-east-1"
}

variable "db_instance_class" {
  type    = string
  default = "db.t4g.medium"
}

variable "db_username" {
  type = string
}

variable "db_password" {
  type      = string
  sensitive = true
}

variable "monthly_cost_cap_brl" {
  type    = number
  default = 3000
}