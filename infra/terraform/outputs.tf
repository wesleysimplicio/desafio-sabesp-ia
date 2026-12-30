output "postgres_endpoint" {
  value = aws_db_instance.nfse_pg.address
}

output "ai_gateway_secret_arn" {
  value = aws_secretsmanager_secret.ai_gateway.arn
}