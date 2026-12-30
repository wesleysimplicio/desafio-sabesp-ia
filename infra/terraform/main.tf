terraform {
  required_version = ">= 1.5.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = var.aws_region
}

resource "aws_db_instance" "nfse_pg" {
  identifier           = "${var.project}-pg"
  engine               = "postgres"
  engine_version       = "16"
  instance_class       = var.db_instance_class
  allocated_storage    = 50
  username             = var.db_username
  password             = var.db_password
  publicly_accessible  = false
  skip_final_snapshot  = true
  tags                 = { Project = var.project, Component = "rag-pgvector" }
}

resource "aws_secretsmanager_secret" "ai_gateway" {
  name = "${var.project}/ai-gateway"
}

resource "aws_cloudwatch_metric_alarm" "monthly_cost" {
  alarm_name          = "${var.project}-monthly-ai-cost"
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = 1
  metric_name         = "EstimatedCharges"
  namespace           = "AWS/Billing"
  period              = 86400
  statistic           = "Maximum"
  threshold           = var.monthly_cost_cap_brl
  alarm_description   = "Alerta custo mensal NFSe IA"
}