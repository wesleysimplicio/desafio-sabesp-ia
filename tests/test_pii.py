from app.infrastructure.pii import mask_pii


def test_mask_cpf_email():
    text = "CPF 123.456.789-09 e email joao@empresa.com.br"
    masked = mask_pii(text)
    assert "123.456.789" not in masked
    assert "joao@empresa.com.br" not in masked